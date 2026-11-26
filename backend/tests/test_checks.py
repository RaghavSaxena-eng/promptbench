import pytest

from app.checks import run_check, strip_code_fence
from app.models import Check


@pytest.mark.parametrize("check,output,expected", [
    (Check(type="contains", value="30 days"), "Returns accepted within 30 Days.", True),
    (Check(type="contains", value="30 days"), "Returns accepted within a month.", False),
    (Check(type="not_contains", value="guarantee"), "We can't promise that.", True),
    (Check(type="regex", value=r"5\s*(-|to)\s*7"), "It takes 5 to 7 business days", True),
    (Check(type="max_words", value=5), "one two three four five", True),
    (Check(type="max_words", value=5), "one two three four five six", False),
    (Check(type="json_valid"), '{"a": 1}', True),
    (Check(type="json_valid"), "```json\n{\"a\": 1}\n```", True),
    (Check(type="json_valid"), "Sure! Here it is: {a: 1}", False),
])
def test_checks(check, output, expected):
    assert run_check(check, output).passed is expected


def test_json_keys_reports_missing_and_extra():
    check = Check(type="json_keys", value=["order_id", "issue"])
    assert run_check(check, '{"order_id": "A1", "issue": "x"}').passed
    assert "missing: issue" in run_check(check, '{"order_id": "A1"}').detail
    assert "extra keys: note" in run_check(check, '{"order_id": "A1", "issue": "x", "note": 1}').detail


def test_strip_code_fence():
    assert strip_code_fence("```json\n[1, 2]\n```") == "[1, 2]"
    assert strip_code_fence("plain") == "plain"
