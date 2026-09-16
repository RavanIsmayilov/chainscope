from pydantic import TypeAdapter

from chainscope.common.errors import RuleConfigurationError
from chainscope.risk.context import AddressEvaluationContext
from chainscope.risk.evaluators import EVALUATORS
from chainscope.risk.rule_configs import RuleConditionConfig

_condition_adapter: TypeAdapter = TypeAdapter(RuleConditionConfig)


def parse_rule_condition(raw_config: dict) -> object:
    try:
        return _condition_adapter.validate_python(raw_config)
    except Exception as exc:
        raise RuleConfigurationError(str(exc)) from exc


def evaluate_condition(context: AddressEvaluationContext, condition: object) -> tuple[bool, dict]:
    category = getattr(condition, "category")
    evaluator = EVALUATORS.get(category)
    if evaluator is None:
        raise RuleConfigurationError(f"no evaluator registered for category {category}")
    return evaluator(context, condition)
