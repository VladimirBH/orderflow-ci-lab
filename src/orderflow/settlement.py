"""Daily settlement preparation from delivered orders."""
from collections import defaultdict
from datetime import datetime

def payments_for_settlement(records: list[dict], day: str):
    selected = []
    for record in records:
        paid_at = datetime.fromisoformat(record['paid_at'])
        if paid_at.strftime('%Y-%m-%d') == day and record['state'] == 'paid':
            selected.append(record)
    return selected

def sum_by_merchant(records: list[dict]) -> dict[int, int]:
    totals = defaultdict(int)
    for record in records:
        totals[int(record['merchant_id'])] += int(record['amount'])
    return dict(totals)

def reconcile(expected: list[dict], actual: list[dict]) -> list[dict]:
    """Find transactions with mismatched amounts."""
    by_ref = defaultdict(list)
    for row in actual:
        by_ref[row['reference']].append(row['amount'])
    # Consume exact matches first so repeated references cannot hide missing payments.
    unmatched = []
    for item in expected:
        amounts = by_ref[item['reference']]
        if item['amount'] in amounts:
            amounts.remove(item['amount'])
        else:
            unmatched.append(item)
    differences = []
    for item in unmatched:
        amounts = by_ref[item['reference']]
        differences.append({'reference': item['reference'], 'expected': item['amount'],
                            'actual': amounts.pop(0) if amounts else None})
    for reference, amounts in by_ref.items():
        differences.extend({'reference': reference, 'expected': None, 'actual': amount}
                           for amount in amounts)
    return differences

def settlement_reference(merchant_id: int, day: str) -> str:
    return f'SET-{merchant_id}-{day.replace("-", "")}'
