"""Outbound notification preparation and retry bookkeeping."""
from .access import allowed_https_url

def webhook_destination_allowed(destination: str, approved_domains: set[str]) -> bool:
    return allowed_https_url(destination, approved_domains)


def prepare_email(recipient: str, subject: str, parameters: dict) -> dict:
    if '@' not in recipient:
        raise ValueError('Invalid recipient')
    return {'to': recipient.strip(), 'subject': subject.strip(), 'variables': parameters}

def retry_delays(attempts: int, base_seconds: int = 2) -> list[int]:
    if attempts < 0:
        raise ValueError('attempts')
    return [base_seconds * 2 ** attempt for attempt in range(attempts)]

def notify_followers(followers: list[str], reference: str):
    callbacks = []
    for follower in followers:
        callbacks.append(lambda recipient=follower: {'recipient': recipient, 'reference': reference})
    return callbacks
