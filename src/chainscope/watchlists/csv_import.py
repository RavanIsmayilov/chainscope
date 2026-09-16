import csv
import io
import uuid
from dataclasses import dataclass

from chainscope.common.enums import Severity
from chainscope.common.errors import CsvImportError
from chainscope.common.types import normalize_address
from chainscope.config import Settings
from chainscope.models.watchlist import WatchlistEntry
from chainscope.repositories.watchlist import WatchlistRepository


@dataclass(frozen=True)
class RowResult:
    row_number: int
    address: str | None
    success: bool
    error: str | None


REQUIRED_COLUMNS = {"network_id", "address"}


async def import_watchlist_csv(
    repository: WatchlistRepository,
    settings: Settings,
    watchlist_id: uuid.UUID,
    added_by_user_id: uuid.UUID,
    file_bytes: bytes,
) -> list[RowResult]:
    if len(file_bytes) > settings.csv_import_max_bytes:
        raise CsvImportError("csv file exceeds maximum allowed size")

    text_stream = io.StringIO(file_bytes.decode("utf-8-sig"))
    reader = csv.DictReader(text_stream)
    if reader.fieldnames is None or not REQUIRED_COLUMNS.issubset(set(reader.fieldnames)):
        raise CsvImportError(f"csv must contain columns: {sorted(REQUIRED_COLUMNS)}")

    results: list[RowResult] = []
    seen: set[tuple[str, str]] = set()

    for row_number, row in enumerate(reader, start=2):
        if row_number - 1 > settings.csv_import_max_rows:
            raise CsvImportError(
                f"csv exceeds maximum allowed rows of {settings.csv_import_max_rows}"
            )
        network_id = (row.get("network_id") or "").strip()
        raw_address = (row.get("address") or "").strip()
        reason = (row.get("reason") or "").strip() or None
        severity_raw = (row.get("severity") or "").strip().lower() or None
        try:
            severity = Severity(severity_raw) if severity_raw else None
        except ValueError as exc:
            results.append(RowResult(row_number, raw_address, False, f"invalid severity: {exc}"))
            continue

        if not network_id or not raw_address:
            results.append(RowResult(row_number, raw_address or None, False, "missing required field"))
            continue

        try:
            address = normalize_address(raw_address)
        except ValueError as exc:
            results.append(RowResult(row_number, raw_address, False, str(exc)))
            continue

        dedup_key = (network_id, address)
        if dedup_key in seen:
            results.append(RowResult(row_number, address, False, "duplicate row in file"))
            continue
        seen.add(dedup_key)

        existing = await repository.get_entry(watchlist_id, network_id, address)
        if existing is not None:
            results.append(RowResult(row_number, address, False, "address already on watchlist"))
            continue

        entry = WatchlistEntry(
            watchlist_id=watchlist_id,
            network_id=network_id,
            address=address,
            reason=reason,
            severity=severity,
            added_by_user_id=added_by_user_id,
        )
        await repository.add_entry(entry)
        results.append(RowResult(row_number, address, True, None))

    return results
