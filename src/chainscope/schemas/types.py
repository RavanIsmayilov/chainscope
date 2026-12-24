from decimal import Decimal
from typing import Annotated, Any

from pydantic import BeforeValidator


def _decimal_to_str(value: Any) -> Any:
    return format(value, "f") if isinstance(value, Decimal) else value


# Amounts go up to 2**256, which a JSON number cannot hold exactly.
AmountStr = Annotated[str, BeforeValidator(_decimal_to_str)]
