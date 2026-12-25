from typing import Any, Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

Name = Annotated[str, Field(min_length=1, max_length=120)]
class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

class Check(StrictModel):
    id: Name
    evaluator: Name
    config: dict[str, Any] = Field(default_factory=dict)
    min_pass_rate: float = Field(default=1, ge=0, le=1)
    critical: bool = False

class Policy(StrictModel):
    name: Name
    version: Name
    checks: list[Check] = Field(min_length=1, max_length=30)
    min_case_pass_rate: float = Field(default=0.9, ge=0, le=1)
    @model_validator(mode="after")
    def unique_checks(self):
        if len({c.id for c in self.checks}) != len(self.checks):
            raise ValueError("Duplicate check ids")
        return self

class Case(StrictModel):
    id: Name
    input: dict[str, Any]
    expected: dict[str, Any]
    actual: dict[str, Any]
    metadata: dict[str, Any] = Field(default_factory=dict)

class RunRequest(StrictModel):
    name: Name
    dataset: Name
    dataset_version: Name
    candidate: Name
    policy: Policy
    cases: list[Case] = Field(min_length=1, max_length=1000)
    @model_validator(mode="after")
    def unique_cases(self):
        if len({c.id for c in self.cases}) != len(self.cases):
            raise ValueError("Duplicate case ids")
        return self

class CompareRequest(StrictModel):
    baseline_id: Name
    candidate_id: Name
