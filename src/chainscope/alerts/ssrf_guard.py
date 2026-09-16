import ipaddress
import socket
from urllib.parse import urlsplit

from chainscope.common.errors import WebhookDestinationError

_ALLOWED_SCHEMES = {"http", "https"}


def _is_disallowed_ip(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if ip.is_loopback or ip.is_private or ip.is_link_local or ip.is_reserved or ip.is_multicast:
        return True
    if ip.is_unspecified:
        return True
    if isinstance(ip, ipaddress.IPv4Address) and str(ip).startswith("169.254.169.254"):
        return True
    return False


def validate_webhook_url(url: str) -> str:
    parts = urlsplit(url)
    if parts.scheme not in _ALLOWED_SCHEMES:
        raise WebhookDestinationError("only http and https schemes are allowed")
    if parts.username or parts.password:
        raise WebhookDestinationError("embedded credentials are not allowed")
    if not parts.hostname:
        raise WebhookDestinationError("url must include a hostname")

    try:
        address_infos = socket.getaddrinfo(parts.hostname, parts.port or (443 if parts.scheme == "https" else 80))
    except socket.gaierror as exc:
        raise WebhookDestinationError(f"could not resolve host: {exc}") from exc

    resolved_ip: str | None = None
    for family, _, _, _, sockaddr in address_infos:
        ip = ipaddress.ip_address(sockaddr[0])
        if _is_disallowed_ip(ip):
            raise WebhookDestinationError(f"destination ip not allowed: {ip}")
        if resolved_ip is None:
            resolved_ip = str(ip)

    if resolved_ip is None:
        raise WebhookDestinationError("could not resolve any address for host")
    return resolved_ip
