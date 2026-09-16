import hashlib
import hmac
import json
from datetime import UTC, datetime
from urllib.parse import urlsplit, urlunsplit

import httpx

from chainscope.alerts.ssrf_guard import validate_webhook_url
from chainscope.common.errors import WebhookDestinationError


def _pin_url_to_ip(url: str, resolved_ip: str) -> tuple[str, str]:
    parts = urlsplit(url)
    host_header = parts.hostname or ""
    if parts.port:
        host_header = f"{host_header}:{parts.port}"
    netloc = resolved_ip if not parts.port else f"{resolved_ip}:{parts.port}"
    pinned = urlunsplit((parts.scheme, netloc, parts.path or "/", parts.query, parts.fragment))
    return pinned, host_header


def sign_payload(secret: str, body: bytes) -> str:
    return hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()


async def dispatch_webhook(
    url: str,
    secret: str,
    event_id: str,
    event_type: str,
    payload: dict,
    idempotency_key: str,
    timeout_seconds: float,
    max_redirects: int,
    max_response_bytes: int,
) -> tuple[int, str]:
    body_obj = {
        "event_id": event_id,
        "event_type": event_type,
        "timestamp": datetime.now(UTC).isoformat(),
        "data": payload,
    }
    body = json.dumps(body_obj).encode("utf-8")
    signature = sign_payload(secret, body)

    current_url = url
    redirects_followed = 0
    async with httpx.AsyncClient(timeout=timeout_seconds) as client:
        while True:
            resolved_ip = validate_webhook_url(current_url)
            parts = urlsplit(current_url)
            pinned_url, host_header = _pin_url_to_ip(current_url, resolved_ip)
            headers = {
                "Content-Type": "application/json",
                "Host": host_header,
                "X-ChainScope-Signature": signature,
                "X-ChainScope-Event-Id": event_id,
                "Idempotency-Key": idempotency_key,
            }
            response = await client.post(
                pinned_url,
                content=body,
                headers=headers,
                extensions={"sni_hostname": parts.hostname},
                follow_redirects=False,
            )
            if response.status_code in (301, 302, 303, 307, 308):
                redirects_followed += 1
                if redirects_followed > max_redirects:
                    raise WebhookDestinationError("too many redirects")
                location = response.headers.get("location")
                if not location:
                    raise WebhookDestinationError("redirect missing location header")
                current_url = location
                continue
            content = response.content[:max_response_bytes]
            return response.status_code, content.decode("utf-8", errors="replace")
