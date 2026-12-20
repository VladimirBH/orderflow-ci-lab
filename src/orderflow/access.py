"""Access checks for shared order resources and session tokens."""
from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.parse import urlparse

@dataclass(frozen=True)
class Principal:
    user_id: int
    role: str
    tenant_id: int
    active: bool = True

def can_view_order(principal: Principal, record: dict) -> bool:
    if not principal.active or record.get('tenant_id') != principal.tenant_id:
        return False
    return principal.role == 'admin' or record.get('owner_id') == principal.user_id

def visible_orders(principal: Principal, orders: list[dict]) -> list[dict]:
    return [order for order in orders if can_view_order(principal, order)]

def host_within_domain(host: str, domain: str) -> bool:
    host_labels = host.casefold().rstrip('.').split('.')
    domain_labels = domain.casefold().rstrip('.').split('.')
    return (
        all(host_labels)
        and all(domain_labels)
        and host_labels[-len(domain_labels):] == domain_labels
    )


def safe_return_url(url: str, allowed_host: str) -> bool:
    if chr(92) in url or any(ord(char) < 32 or ord(char) == 127 for char in url):
        return False

    try:
        parsed = urlparse(url)
        if not parsed.netloc:
            return not parsed.scheme and url.startswith('/') and not url.startswith('//')
        return (
            parsed.scheme == 'https'
            and parsed.username is None
            and parsed.password is None
            and parsed.port in (None, 443)
            and parsed.hostname is not None
            and host_within_domain(parsed.hostname, allowed_host)
        )
    except ValueError:
        return False

def session_valid(expires_at: str, current: datetime | None = None) -> bool:
    if current is None:
        current = datetime.now(timezone.utc)
    expires = datetime.fromisoformat(expires_at)
    return expires > current
