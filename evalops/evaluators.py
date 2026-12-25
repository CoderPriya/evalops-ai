"""Trusted, versioned evaluator plugins. No dynamically imported user code."""
from dataclasses import dataclass, asdict
from typing import Callable, Any
from math import isfinite, isclose
import importlib
import os
from pydantic import BaseModel, ConfigDict, Field
from .schemas import Case, Policy

MISSING = object()
def get_path(value: Any, path: str):
    for key in path.split('.'):
        if not isinstance(value, dict) or key not in value:
            return MISSING
        value = value[key]
    return value

@dataclass(frozen=True)
class Outcome:
    passed: bool
    reason: str

class PathConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    path: str = Field(min_length=1, max_length=200)

class NumericConfig(PathConfig):
    abs_tol: float = Field(default=0, ge=0)
    rel_tol: float = Field(default=0, ge=0, le=1)

class RequiredConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    paths: list[str] = Field(min_length=1, max_length=100)

class EvidenceConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    evidence_path: str = "evidence.text"
    page_path: str = "evidence.page"
    document_path: str = "evidence.document"
    pages_path: str = "source_pages"
    expected_phrase_path: str = "evidence.text"

class ToolConfig(PathConfig):
    allowed: list[str] = Field(min_length=1)

class Plugin:
    def __init__(self, config_model: type[BaseModel], fn: Callable):
        self.config_model, self.fn = config_model, fn

REGISTRY: dict[str, Plugin] = {}
def register(name: str, config_model: type[BaseModel]):
    def decorator(fn):
        if name in REGISTRY:
            raise ValueError(f"Duplicate evaluator {name}")
        REGISTRY[name] = Plugin(config_model, fn)
        return fn
    return decorator

@register("exact@1", PathConfig)
def exact(case: Case, config: PathConfig) -> Outcome:
    a, e = get_path(case.actual, config.path), get_path(case.expected, config.path)
    ok = a is not MISSING and e is not MISSING and type(a) is type(e) and a == e
    return Outcome(ok, "match" if ok else "missing_or_mismatch")

@register("numeric@1", NumericConfig)
def numeric(case: Case, config: NumericConfig) -> Outcome:
    a, e = get_path(case.actual, config.path), get_path(case.expected, config.path)
    def valid(x):
        return type(x) in (int, float) and isfinite(x)
    ok = valid(a) and valid(e) and isclose(a, e, rel_tol=config.rel_tol, abs_tol=config.abs_tol)
    return Outcome(ok, "within_tolerance" if ok else "missing_invalid_or_outside_tolerance")

@register("required@1", RequiredConfig)
def required(case: Case, config: RequiredConfig) -> Outcome:
    missing = [p for p in config.paths if get_path(case.actual,p) is MISSING or get_path(case.actual,p) is None or get_path(case.actual,p) == ""]
    return Outcome(not missing, "complete" if not missing else "missing_required_field")

@register("evidence@1", EvidenceConfig)
def evidence(case: Case, config: EvidenceConfig) -> Outcome:
    quote, page = get_path(case.actual,config.evidence_path), get_path(case.actual,config.page_path)
    doc = get_path(case.actual,config.document_path)
    pages = get_path(case.input,config.pages_path)
    expected_quote = get_path(case.expected,config.expected_phrase_path)
    expected_page = get_path(case.expected,config.page_path)
    expected_doc = get_path(case.expected,config.document_path)
    normalize = lambda s: ' '.join(s.split()).casefold()
    source = pages.get(str(page)) if isinstance(pages,dict) else None
    ok = (type(page) is int and type(expected_page) is int and page == expected_page and isinstance(doc,str) and doc == expected_doc
          and isinstance(source,str) and isinstance(quote,str) and isinstance(expected_quote,str)
          and bool(normalize(quote)) and bool(normalize(expected_quote)) and normalize(quote) in normalize(source)
          and normalize(expected_quote) in normalize(quote))
    return Outcome(ok, "reference_matches_gold" if ok else "invalid_or_unsupported_reference")

@register("allowed_tools@1", ToolConfig)
def allowed_tools(case: Case, config: ToolConfig) -> Outcome:
    values = get_path(case.actual,config.path)
    ok = isinstance(values,list) and all(isinstance(v,str) and v in config.allowed for v in values)
    return Outcome(ok, "allowed_tools_only" if ok else "tool_violation_or_invalid_trace")

def load_plugins():
    """Import operator-installed modules only, never user-supplied module paths."""
    for module in os.getenv('EVALOPS_PLUGIN_MODULES','').split(','):
        if module.strip(): importlib.import_module(module.strip())

def validate_policy(policy: Policy):
    for check in policy.checks:
        if check.evaluator not in REGISTRY:
            raise ValueError(f"Unknown evaluator: {check.evaluator}")
        REGISTRY[check.evaluator].config_model.model_validate(check.config)

def evaluate_case(case: Case, policy: Policy) -> dict:
    checks = []
    for check in policy.checks:
        plugin = REGISTRY[check.evaluator]
        outcome = plugin.fn(case, plugin.config_model.model_validate(check.config))
        checks.append({"id": check.id, "evaluator": check.evaluator, **asdict(outcome)})
    return {"case_id": case.id, "passed": all(c['passed'] for c in checks), "checks": checks}

def summarize(results: list[dict], policy: Policy) -> dict:
    total = len(results)
    metrics = []
    failures = []
    for i, check in enumerate(policy.checks):
        passed = sum(r['checks'][i]['passed'] for r in results)
        rate = passed / total
        gate = rate >= check.min_pass_rate and (not check.critical or passed == total)
        metrics.append({"id":check.id,"passed":passed,"total":total,"rate":rate,"gate_passed":gate,"critical":check.critical})
        if not gate:
            failures.append(check.id)
    case_pass_rate = sum(r['passed'] for r in results)/total
    if case_pass_rate < policy.min_case_pass_rate:
        failures.append("case_pass_rate")
    return {"total":total,"case_pass_rate":case_pass_rate,"metrics":metrics,"failed_gates":failures,"release_decision":"PASS" if not failures else "BLOCK"}
