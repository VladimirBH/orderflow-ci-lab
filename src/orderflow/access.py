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

def _invalid_url_chars(url: str) -> bool:
    return '\\' in url or any(c.isspace() or not c.isprintable() for c in url)


def _matches_domain(host: str, domain: str) -> bool:
    domain = domain.lower().rstrip('.')
    labels = domain.split('.')
    host_labels = host.split('.')
    return all(labels) and all(host_labels) and host_labels[-len(labels):] == labels


def allowed_https_url(url: str, domains: set[str]) -> bool:
    if _invalid_url_chars(url):
        return False
    try:
        parsed = urlparse(url)
        host = (parsed.hostname or '').rstrip('.')
        if parsed.scheme != 'https' or parsed.username is not None or parsed.port == 0:
            return False
    except ValueError:
        return False
    return bool(host) and any(_matches_domain(host, domain) for domain in domains)


def safe_return_url(url: str, allowed_host: str) -> bool:
    if url.startswith('/'):
        return not url.startswith('//') and not _invalid_url_chars(url)
    return allowed_https_url(url, {allowed_host})


def session_valid(expires_at: str, current: datetime | None = None) -> bool:
    if current is None:
        current = datetime.now(timezone.utc)
    expires = datetime.fromisoformat(expires_at)
    return expires > current
