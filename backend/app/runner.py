"""Runs every (variant, model, case) combination and summarizes the results."""

import json
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean

from .checks import run_checks
from .models import Case, CaseResult, Run, RunRequest, Suite, Summary, Variant

# API calls are I/O bound, so a few threads make a run several times faster.
# Kept low to stay under free-tier rate limits.
MAX_WORKERS = 4


def render_prompt(variant: Variant, case: Case, context: str) -> str:
    # replace() instead of str.format() so prompts can contain literal { } (e.g. JSON examples)
    return variant.template.replace("{input}", case.input).replace("{context}", context)


def run_one(llm, suite: Suite, variant: Variant, model: str, index: int, case: Case, use_judge: bool) -> CaseResult:
    prompt = render_prompt(variant, case, suite.context)
    try:
        completion = llm.complete(model, variant.system, prompt)
    except Exception as e:  # one failed call shouldn't kill the whole run
        return CaseResult(case_index=index, variant=variant.name, model=model, output="", error=str(e)[:300],
                          latency_ms=0, input_tokens=0, output_tokens=0, checks=[], passed=False)

    checks = run_checks(case.checks, completion.text)
    result = CaseResult(
        case_index=index,
        variant=variant.name,
        model=model,
        output=completion.text,
        latency_ms=completion.latency_ms,
        input_tokens=completion.input_tokens,
        output_tokens=completion.output_tokens,
        checks=checks,
        passed=all(c.passed for c in checks),
    )

    if use_judge:
        try:
            result.judge_score, result.judge_reason = llm.judge(prompt, case.expected, completion.text)
        except Exception as e:
            result.judge_reason = f"judge failed: {str(e)[:120]}"
    return result


def summarize(results: list[CaseResult], prices: dict) -> list[Summary]:
    groups: dict[tuple[str, str], list[CaseResult]] = {}
    for r in results:
        groups.setdefault((r.variant, r.model), []).append(r)

    summary = []
    for (variant, model), rows in groups.items():
        ok = [r for r in rows if not r.error]
        judged = [r.judge_score for r in ok if r.judge_score is not None]
        tokens_in = sum(r.input_tokens for r in rows)
        tokens_out = sum(r.output_tokens for r in rows)
        price = prices.get(model, {})
        cost = (tokens_in * price.get("input", 0) + tokens_out * price.get("output", 0)) / 1_000_000
        summary.append(Summary(
            variant=variant,
            model=model,
            pass_rate=round(sum(r.passed for r in rows) / len(rows), 3),
            avg_judge=round(mean(judged), 2) if judged else None,
            avg_latency_ms=int(mean(r.latency_ms for r in ok)) if ok else 0,
            total_tokens=tokens_in + tokens_out,
            est_cost_usd=round(cost, 6),
        ))
    # best first: pass rate, then judge score
    summary.sort(key=lambda s: (s.pass_rate, s.avg_judge or 0), reverse=True)
    return summary


def execute_run(llm, suite: Suite, req: RunRequest, prices: dict) -> Run:
    jobs = [
        (variant, model, i, case)
        for variant in req.variants
        for model in req.models
        for i, case in enumerate(suite.cases)
    ]
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        results = list(pool.map(lambda job: run_one(llm, suite, *job, req.use_judge), jobs))

    return Run(
        id=uuid.uuid4().hex[:10],
        suite_id=suite.id,
        suite_name=suite.name,
        created_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        use_judge=req.use_judge,
        variants=req.variants,
        models=req.models,
        cases=suite.cases,
        results=results,
        summary=summarize(results, prices),
    )


# ---- storage ----

def load_suites(folder: Path) -> dict[str, Suite]:
    suites = {}
    for path in sorted(folder.glob("*.json")):
        suite = Suite.model_validate_json(path.read_text())
        suites[suite.id] = suite
    return suites


def load_prices(path: Path) -> dict:
    if not path.exists():
        return {}
    return {k: v for k, v in json.loads(path.read_text()).items() if not k.startswith("_")}


def save_run(run: Run, folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{run.id}.json").write_text(run.model_dump_json(indent=2))


def list_runs(folder: Path) -> list[dict]:
    if not folder.exists():
        return []
    runs = []
    for path in folder.glob("*.json"):
        run = Run.model_validate_json(path.read_text())
        best = run.summary[0] if run.summary else None
        runs.append({
            "id": run.id,
            "suite_name": run.suite_name,
            "created_at": run.created_at,
            "combinations": len(run.summary),
            "best": f"{best.variant} · {best.model}" if best else "",
        })
    return sorted(runs, key=lambda r: r["created_at"], reverse=True)


def load_run(run_id: str, folder: Path) -> Run | None:
    if not run_id.isalnum():  # also blocks path tricks like ../
        return None
    path = folder / f"{run_id}.json"
    if not path.exists():
        return None
    return Run.model_validate_json(path.read_text())
