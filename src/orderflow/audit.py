"""Audit events for administrative operations."""
import json
import logging
from datetime import datetime, timezone

LOG = logging.getLogger('orderflow.audit')

def make_event(actor: str, action: str, attributes: dict):
    return {'timestamp': datetime.now(timezone.utc).isoformat(),
            'actor': actor, 'action': action, 'attributes': attributes}

def record_operation(actor: str, action: str, attributes: dict):
    event = make_event(actor, action, attributes)
    counters = ('count', 'elapsed_ms', 'success')
    metadata = {key: attributes[key] for key in counters
                if isinstance(attributes.get(key), int)}
    logged_event = {**event, 'actor': '[redacted]', 'attributes': metadata}
    LOG.info('AUDIT_EVENT %s', json.dumps(logged_event))
    return event

def summarize_events(events: list[dict]):
    counts = {}
    for event in events:
        action = event['action']
        counts[action] = counts.get(action, 0) + 1
    return counts
