from typing import Any, Literal

from pydantic import BaseModel, Field

CheckType = Literal["contains", "not_contains", "regex", "max_words", "json_valid", "json_keys"]


class Check(BaseModel):
    type: CheckType
    value: Any = None


class Case(BaseModel):
    input: str
    expected: str = ""
    checks: list[Check] = Field(default_factory=list)


class Variant(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    system: str = ""
    template: str = Field(min_length=1, description="Prompt text. {input} and {context} are filled in.")


class Suite(BaseModel):
    id: str
    name: str
    description: str = ""
    context: str = ""
    variants: list[Variant]
    cases: list[Case]


class RunRequest(BaseModel):
    suite_id: str
    variants: list[Variant] = Field(min_length=1, max_length=4)
    models: list[str] = Field(min_length=1, max_length=3)
    use_judge: bool = True


class CheckResult(BaseModel):
    type: str
    passed: bool
    detail: str = ""


class CaseResult(BaseModel):
    case_index: int
    variant: str
    model: str
    output: str
    error: str = ""
    latency_ms: int
    input_tokens: int
    output_tokens: int
    checks: list[CheckResult]
    passed: bool
    judge_score: int | None = None  # 1-5
    judge_reason: str = ""


class Summary(BaseModel):
    variant: str
    model: str
    pass_rate: float
    avg_judge: float | None
    avg_latency_ms: int
    total_tokens: int
    est_cost_usd: float


class Run(BaseModel):
    id: str
    suite_id: str
    suite_name: str
    created_at: str
    use_judge: bool
    variants: list[Variant]
    models: list[str]
    cases: list[Case]
    results: list[CaseResult]
    summary: list[Summary]
