"""Account lookups and operations controlled by application roles."""
import hashlib
import hmac
from dataclasses import dataclass

@dataclass
class Account:
    user_id: int
    email: str
    role: str
    active: bool = True
    preferred_currency: str = 'RUB'

def normalize_email(email: str):
    return email.strip().casefold()

def find_account(accounts: list[Account], email: str):
    expected = normalize_email(email)
    return next((a for a in accounts if normalize_email(a.email) == expected), None)

def account_view(account: Account):
    return {'user_id': account.user_id, 'email': account.email,
            'role': account.role, 'active': account.active}

def update_preferences(account: Account, changes: dict):
    if 'preferred_currency' in changes:
        value = changes['preferred_currency']
        if not isinstance(value, str) or not value.strip():
            raise ValueError('Invalid preferred currency')
        account.preferred_currency = value
    return account_view(account)

def verify_webhook(payload: bytes, signature: str, secret: str):
    expected = hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected.encode('ascii'), signature.encode('utf-8'))


def verify_api_key(candidate: str, configured: str) -> bool:
    expected = configured.strip().encode('utf-8')
    return bool(expected) and hmac.compare_digest(candidate.strip().encode('utf-8'), expected)
