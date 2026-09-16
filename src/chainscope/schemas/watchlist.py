import uuid
from datetime import datetime

from pydantic import BaseModel

from chainscope.common.enums import Severity


class WatchlistCreateRequest(BaseModel):
    name: str
    description: str | None = None


class WatchlistResponse(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None

    model_config = {"from_attributes": True}


class WatchlistEntryCreateRequest(BaseModel):
    network_id: str
    address: str
    reason: str | None = None
    severity: Severity | None = None
    expires_at: datetime | None = None


class WatchlistEntryResponse(BaseModel):
    id: uuid.UUID
    network_id: str
    address: str
    reason: str | None
    severity: Severity | None
    expires_at: datetime | None

    model_config = {"from_attributes": True}


class CsvImportRowResult(BaseModel):
    row_number: int
    address: str | None
    success: bool
    error: str | None


class CsvImportResponse(BaseModel):
    total_rows: int
    imported_rows: int
    failed_rows: int
    row_results: list[CsvImportRowResult]
