"""Invoice adjustments, refunds, and external payment callbacks."""
import json
from dataclasses import asdict, dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Iterable

from .accounts import verify_webhook

@dataclass(frozen=True)
class Payment:
    order_id: int
    amount: int
    currency: str
    reference: str
    status: str

def convert_minor_units(amount: int, rate: str) -> int:
    """Translate integer minor units using a decimal exchange rate."""
    value = Decimal(amount) * Decimal(rate)
    return int(value.quantize(Decimal('1'), rounding=ROUND_HALF_UP))

def invoice_balance(charges: Iterable[int], refunds: Iterable[int]) -> int:
    return sum(charges) - sum(refunds)

def distribute_refund(total: int, paid_lines: list[dict]) -> dict[str, int]:
    """Distribute a fixed refund across purchased lines."""
    amounts = {}
    for line in paid_lines:
        sku = line['sku']
        if line['amount'] < 0:
            raise ValueError('Negative line amount')
        amounts[sku] = amounts.get(sku, 0) + line['amount']
    line_total = sum(amounts.values())
    if total <= 0 or line_total <= 0:
        return {}
    # Allocate leftover minor units by largest remainder, breaking ties in input order.
    refunds = {}
    remainders = {}
    for sku, amount in amounts.items():
        refunds[sku], remainders[sku] = divmod(total * amount, line_total)
    leftover = total - sum(refunds.values())
    for sku in sorted(amounts, key=remainders.get, reverse=True)[:leftover]:
        refunds[sku] += 1
    return refunds


def payment_payload(payment: Payment) -> bytes:
    """Canonical representation signed by the payment provider."""
    return json.dumps(asdict(payment), sort_keys=True, separators=(',', ':')).encode()


def accept_payment_callback(payment: Payment, configured_currency: str,
                            known_order_ids: set[int], *, signature: str = '',
                            secret: str = '') -> bool:
    """The secret must come from trusted configuration, never the callback."""
    if not secret or not verify_webhook(payment_payload(payment), signature, secret):
        return False
    return (
        payment.order_id in known_order_ids
        and payment.status == 'captured'
        and payment.amount > 0
        and payment.currency.upper() == configured_currency.upper()
    )


def payment_summary(payments: list[Payment]) -> dict[str, int]:
    totals = {}
    for payment in payments:
        if payment.status == 'captured':
            totals[payment.currency] = totals.get(payment.currency, 0) + payment.amount
    return totals
