import json
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from threading import Thread

import pytest

from orderflow.audit import summarize_events
from orderflow.billing import distribute_refund, invoice_balance
from orderflow.notifications import prepare_email
from orderflow.orders import calculate_total
from orderflow.web import Handler, main


@pytest.fixture
def api():
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        worker = Thread(target=server.serve_forever, args=(0.05,))
        worker.start()
        connection = HTTPConnection(*server.server_address, timeout=5)
        try:
            yield connection
        finally:
            connection.close()
            server.shutdown()
            worker.join()


def test_quote_matches_local_price(api):
    payload = {"items": [{"product_id": 2, "quantity": 2}], "coupon": "SAVE5"}
    api.request("POST", "/api/quote", json.dumps(payload))
    response = api.getresponse()
    assert response.status == 200
    assert json.load(response) == {"total": 1860}


def test_quote_rejects_empty_order_object(api):
    api.request("POST", "/api/quote", "{}")
    response = api.getresponse()
    assert response.status == 400
    assert json.load(response) == {"error": "Invalid input"}


def test_empty_order_history(api):
    api.request("GET", "/api/orders/search?email=client%40example.test")
    response = api.getresponse()
    assert response.status == 200
    assert json.load(response) == {"orders": []}


@pytest.mark.parametrize(
    "express, region, fee",
    [(False, "remote", 400), (False, "other", 250),
     (True, "local", 450), (True, "remote", 900), (True, "other", 650)],
)
def test_delivery_fees(express, region, fee):
    items = [{"product_id": 2, "quantity": 1}]
    assert calculate_total(items, express=express, region=region) == 900 + fee


def test_email_preparation_strips_spaces():
    message = prepare_email(" client@example.test ", " Order ", {"count": 2})
    assert message == {"to": "client@example.test", "subject": "Order", "variables": {"count": 2}}


@pytest.mark.parametrize(
    "path, key",
    [("/health", "status"), ("/api/inventory", "office"), ("/api/export", "csv")],
)
def test_read_endpoints(api, path, key):
    api.request("GET", path)
    response = api.getresponse()
    assert response.status == 200
    assert key in json.load(response)


def test_product_filter(api):
    api.request("GET", "/api/products?category=office&sort=stock")
    response = api.getresponse()
    assert response.status == 200
    assert [product["title"] for product in json.load(response)] == ["Pen", "Notebook"]


def test_loyalty_discount_before_delivery():
    items = [{"product_id": 1, "quantity": 6}]
    assert calculate_total(items, loyalty=True) == 15876


def test_invalid_quantity():
    with pytest.raises(ValueError, match="Incorrect quantity"):
        calculate_total([{"product_id": 1, "quantity": 0}])


def test_refund_by_line_amount():
    lines = [{"sku": "A", "amount": 300}, {"sku": "B", "amount": 100}]
    refunds = distribute_refund(120, lines)
    assert refunds == {"A": 90, "B": 30}
    assert invoice_balance([300, 100], refunds.values()) == 280
    assert distribute_refund(0, lines) == {}


def test_group_audit_events():
    events = [{"action": name} for name in ("order", "refund", "order")]
    assert summarize_events(events) == {"order": 2, "refund": 1}


@pytest.mark.parametrize("quantity, expected", [(4, 14990), (5, 14950)])
def test_discount_threshold_after_shipping(quantity, expected):
    items = [{"product_id": 1, "quantity": 5}, {"product_id": 2, "quantity": 1},
             {"product_id": 4, "quantity": quantity}]
    assert calculate_total(items) == expected


def test_server_requires_certificate(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(FileNotFoundError):
        main()
