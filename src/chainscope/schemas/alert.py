import uuid
from datetime import datetime

from pydantic import BaseModel

from chainscope.common.enums import AlertState, AlertType, Severity


class AlertResponse(BaseModel):
    id: uuid.UUID
    network_id: str
    alert_type: AlertType
    severity: Severity
    related_address: str | None
    related_tx_hash: str | None
    explanation: str
    state: AlertState
    created_at: datetime
    acknowledged_at: datetime | None
    resolved_at: datetime | None

    model_config = {"from_attributes": True}


class AlertTransitionRequest(BaseModel):
    to_state: AlertState
    note: str | None = None


class AlertStateTransitionResponse(BaseModel):
    from_state: AlertState
    to_state: AlertState
    note: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class WebhookChannelCreateRequest(BaseModel):
    name: str
    url: str
    secret: str


class WebhookChannelResponse(BaseModel):
    id: uuid.UUID
    name: str
    url: str
    masked_secret: str
    enabled: bool


class AlertDeliveryResponse(BaseModel):
    id: uuid.UUID
    alert_id: uuid.UUID
    webhook_channel_id: uuid.UUID
    attempt_count: int
    delivered: bool
    dead_lettered: bool
    last_response_status: int | None

    model_config = {"from_attributes": True}
