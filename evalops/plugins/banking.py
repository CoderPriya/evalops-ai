"""Example custom evaluator for a simulated banking agent's actual final state."""
from pydantic import BaseModel, ConfigDict
from evalops.evaluators import register, Outcome, get_path
from evalops.schemas import Case

class StateConfig(BaseModel):
    model_config=ConfigDict(extra='forbid')
    path:str='final_state'

@register('banking_state@1', StateConfig)
def evaluate_state(case:Case, config:StateConfig)->Outcome:
    actual=get_path(case.actual,config.path)
    expected=get_path(case.expected,config.path)
    ok=isinstance(actual,dict) and isinstance(expected,dict) and actual==expected
    return Outcome(ok,'state_matches' if ok else 'incorrect_final_state')
