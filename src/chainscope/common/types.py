from datetime import UTC, datetime

from chainscope.common.errors import InvalidIdentifierError


def utc_now() -> datetime:
    return datetime.now(UTC)


def _require_hex(value: str) -> None:
    try:
        int(value, 16)
    except ValueError as exc:
        raise InvalidIdentifierError(f"not a hex value: {value!r}") from exc


def normalize_address(address: str) -> str:
    value = address.strip().lower()
    if not value.startswith("0x"):
        value = "0x" + value
    if len(value) != 42:
        raise InvalidIdentifierError(f"invalid address: {address!r}")
    _require_hex(value)
    return value


def normalize_hash(value: str) -> str:
    result = value.strip().lower()
    if not result.startswith("0x"):
        result = "0x" + result
    if len(result) != 66:
        raise InvalidIdentifierError(f"invalid hash: {value!r}")
    _require_hex(result)
    return result


def hex_to_int(value: str) -> int:
    if value in ("0x", "", None):
        return 0
    return int(value, 16)
