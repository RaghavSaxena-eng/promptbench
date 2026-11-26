from fastapi.testclient import TestClient

from app.llm import Completion
from app.main import Settings, app, get_llm, get_settings
from app.models import Case, Check, RunRequest, Suite, Variant
from app.runner import execute_run, render_prompt


class FakeLLM:
    """Variant "Good" always mentions 30 days, "Bad" never does."""

    def __init__(self, fail_model=None):
        self.fail_model = fail_model

    def complete(self, model, system, prompt):
        if model == self.fail_model:
            raise TimeoutError("model timed out")
        text = "Returns are accepted within 30 days." if "be precise" in system else "Sure, you can return it."
        return Completion(text=text, latency_ms=120 if model == "fast" else 400, input_tokens=50, output_tokens=10)

    def judge(self, prompt, expected, output):
        return (5, "correct") if "30 days" in output else (2, "missing the time limit")


SUITE = Suite(
    id="t",
    name="Test suite",
    context="Returns within 30 days.",
    variants=[],
    cases=[
        Case(input="Can I return it?", checks=[Check(type="contains", value="30 days")]),
        Case(input="Return window?", checks=[Check(type="contains", value="30 days")]),
    ],
)
GOOD = Variant(name="Good", system="be precise", template="{context}\n{input}")
BAD = Variant(name="Bad", system="", template="{input}")


def test_render_prompt_fills_placeholders_and_keeps_braces():
    v = Variant(name="x", template='Context: {context}\nQ: {input}\nFormat: {"a": 1}')
    out = render_prompt(v, Case(input="hello"), "ctx")
    assert out == 'Context: ctx\nQ: hello\nFormat: {"a": 1}'


def test_run_covers_every_combination_and_ranks_best_first():
    req = RunRequest(suite_id="t", variants=[BAD, GOOD], models=["fast", "slow"], use_judge=True)
    run = execute_run(FakeLLM(), SUITE, req, prices={"fast": {"input": 1.0, "output": 2.0}})

    assert len(run.results) == 2 * 2 * 2
    best = run.summary[0]
    assert best.variant == "Good"
    assert best.pass_rate == 1.0
    assert best.avg_judge == 5

    fast_good = next(s for s in run.summary if s.variant == "Good" and s.model == "fast")
    assert fast_good.avg_latency_ms == 120
    # 2 cases x (50 in + 10 out); cost = (100 * 1.0 + 20 * 2.0) / 1M
    assert fast_good.total_tokens == 120
    assert fast_good.est_cost_usd == round(140 / 1_000_000, 6)


def test_failed_calls_are_recorded_not_raised():
    req = RunRequest(suite_id="t", variants=[GOOD], models=["fast", "broken"], use_judge=False)
    run = execute_run(FakeLLM(fail_model="broken"), SUITE, req, prices={})

    broken = [r for r in run.results if r.model == "broken"]
    assert all(r.error and not r.passed for r in broken)
    assert next(s for s in run.summary if s.model == "broken").pass_rate == 0


def test_api_run_and_fetch(tmp_path):
    settings = Settings(models=["fast", "slow"], runs_dir=tmp_path / "runs")
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_llm] = lambda: FakeLLM()
    try:
        client = TestClient(app)
        suites = client.get("/api/suites").json()
        assert {s["id"] for s in suites} >= {"support-replies", "extract-json"}

        body = {
            "suite_id": "support-replies",
            "variants": [GOOD.model_dump(), BAD.model_dump()],
            "models": ["fast"],
            "use_judge": False,
        }
        res = client.post("/api/runs", json=body)
        assert res.status_code == 200
        run_id = res.json()["id"]

        assert client.get(f"/api/runs/{run_id}").status_code == 200
        assert client.get("/api/runs").json()[0]["id"] == run_id

        bad_model = client.post("/api/runs", json={**body, "models": ["gpt-99"]})
        assert bad_model.status_code == 400

        dup = client.post("/api/runs", json={**body, "variants": [GOOD.model_dump(), GOOD.model_dump()]})
        assert dup.status_code == 400
    finally:
        app.dependency_overrides.clear()
