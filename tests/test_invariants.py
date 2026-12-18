import pytest

from orderflow.billing import distribute_refund
from orderflow.fulfillment import Basket, Line, reserve_items
from orderflow.imports import parse_supplier_catalog
from orderflow.inventory import Warehouse, allocate_order
from orderflow.promotions import apply_promotions
from orderflow.settlement import reconcile


def test_reservation_is_atomic():
    stock = {"A": 3}
    basket = Basket(1, [Line("A", 2, 10, "home"), Line("A", 2, 10, "home")])
    assert not reserve_items(basket, stock)
    assert stock == {"A": 3}
    basket.lines[1].quantity = 0
    with pytest.raises(ValueError):
        reserve_items(basket, stock)
    assert stock == {"A": 3}


def test_warehouse_totals_and_duplicate_reference():
    warehouse = Warehouse({"A": 3})
    item = {"sku": "A", "quantity": 2}
    assert not allocate_order(warehouse, "ref", [item, item])
    assert warehouse == Warehouse({"A": 3})
    assert allocate_order(warehouse, "ref", [item])
    assert not allocate_order(warehouse, "ref", [dict(item, quantity=1)])
    assert warehouse.available == {"A": 1}


def test_single_use_promotion():
    assert apply_promotions(4000, ["fall10", "FALL10"], []) == (3600, ["FALL10"])


def test_refund_conserves_minor_units():
    lines = [{"sku": sku, "amount": 100} for sku in "ABC"]
    assert distribute_refund(100, lines) == {"A": 34, "B": 33, "C": 33}
    assert distribute_refund(100, lines + [lines[0]]) == {"A": 50, "B": 25, "C": 25}


@pytest.mark.parametrize("text", [
    "sku,stock\nA,2", "sku,price,stock\nA,2", "sku,price,stock\nA,2,3,4",
    "sku,price,price,stock\nA,1,2,3",
])
def test_bad_supplier_csv(text):
    with pytest.raises(ValueError):
        parse_supplier_catalog(text)


def test_repeated_payments_are_matched_once():
    first = {"reference": "p", "amount": 10}
    second = {"reference": "p", "amount": 20}
    assert reconcile([first, second], [second, first]) == []
    assert reconcile([first, second], [second]) == [
        {"reference": "p", "expected": 10, "actual": None}
    ]
    assert reconcile([first], [first, second]) == [
        {"reference": "p", "expected": None, "actual": 20}
    ]
