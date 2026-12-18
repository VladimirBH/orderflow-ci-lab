import pytest

from orderflow.fulfillment import Basket, Line, reserve_items


def test_reservation_rejects_zero_quantity():
    stock = {"A": 5}
    basket = Basket(1, [Line("A", 0, 100, "office")])

    with pytest.raises(ValueError):
        reserve_items(basket, stock)

    assert stock == {"A": 5}


def test_reservation_is_atomic():
    stock = {"A": 5, "B": 1}

    basket = Basket(
        1,
        [
            Line("A", 2, 100, "office"),
            Line("B", 3, 200, "office"),
        ],
    )

    assert reserve_items(basket, stock) is False
    assert stock == {"A": 5, "B": 1}