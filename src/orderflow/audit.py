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
    # Keep arbitrary attributes and personal identifiers out of the audit log.
    public = {key: event[key] for key in ('timestamp', 'action')}
    public['attributes'] = {
        key: attributes[key] for key in ('order_id', 'count')
        if isinstance(attributes.get(key), int)
    }
    LOG.info('AUDIT_EVENT %s', json.dumps(public, ensure_ascii=False, sort_keys=True))
    return event

def summarize_events(events: list[dict]):
    counts = {}
    for event in events:
        action = event['action']
        counts[action] = counts.get(action, 0) + 1
    return counts
