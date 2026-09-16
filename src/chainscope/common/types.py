from datetime import UTC, datetime


def utc_now() -> datetime:
    return datetime.now(UTC)


def normalize_address(address: str) -> str:
    value = address.strip().lower()
    if not value.startswith("0x"):
        value = "0x" + value
    if len(value) != 42:
        raise ValueError(f"invalid address length: {address!r}")
    int(value, 16)
    return value


def normalize_hash(value: str) -> str:
    result = value.strip().lower()
    if not result.startswith("0x"):
        result = "0x" + result
    if len(result) != 66:
        raise ValueError(f"invalid hash length: {value!r}")
    int(result, 16)
    return result


def hex_to_int(value: str) -> int:
    if value in ("0x", "", None):
        return 0
    return int(value, 16)
