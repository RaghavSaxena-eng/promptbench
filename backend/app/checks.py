"""Rule-based checks. Cheap, fast and deterministic, so they run on every output."""

import json
import re

from .models import Check, CheckResult


def strip_code_fence(text: str) -> str:
    """Models often wrap JSON in ```json ... ``` even when told not to."""
    match = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    return match.group(1).strip() if match else text.strip()


def _parse_json(text: str):
    return json.loads(strip_code_fence(text))


def run_check(check: Check, output: str) -> CheckResult:
    t, v = check.type, check.value
    low = output.lower()

    if t == "contains":
        ok = str(v).lower() in low
        return CheckResult(type=t, passed=ok, detail=f'contains "{v}"')

    if t == "not_contains":
        ok = str(v).lower() not in low
        return CheckResult(type=t, passed=ok, detail=f'does not contain "{v}"')

    if t == "regex":
        ok = re.search(str(v), output, re.I) is not None
        return CheckResult(type=t, passed=ok, detail=f"matches /{v}/")

    if t == "max_words":
        count = len(output.split())
        return CheckResult(type=t, passed=count <= int(v), detail=f"{count} words (max {v})")

    if t == "json_valid":
        try:
            _parse_json(output)
            return CheckResult(type=t, passed=True, detail="valid JSON")
        except (json.JSONDecodeError, ValueError):
            fenced = output.strip().startswith("```")
            return CheckResult(type=t, passed=False, detail="not valid JSON" + (" (wrapped in a code fence)" if fenced else ""))

    if t == "json_keys":
        try:
            data = _parse_json(output)
        except (json.JSONDecodeError, ValueError):
            return CheckResult(type=t, passed=False, detail="not valid JSON")
        if not isinstance(data, dict):
            return CheckResult(type=t, passed=False, detail="JSON is not an object")
        missing = [k for k in v if k not in data]
        extra = [k for k in data if k not in v]
        ok = not missing and not extra
        detail = "has exactly the expected keys"
        if missing:
            detail = f"missing: {', '.join(missing)}"
        elif extra:
            detail = f"extra keys: {', '.join(extra)}"
        return CheckResult(type=t, passed=ok, detail=detail)

    return CheckResult(type=t, passed=False, detail="unknown check")


def run_checks(checks: list[Check], output: str) -> list[CheckResult]:
    return [run_check(c, output) for c in checks]
