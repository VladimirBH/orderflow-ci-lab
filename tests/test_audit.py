"""Regression checks for the OrderFlow audit."""
import hmac
import json
import logging
from contextlib import closing
from dataclasses import replace
from io import BytesIO
from unittest.mock import Mock

import pytest

from orderflow.access import Principal, can_view_order, safe_return_url
from orderflow.accounts import Account, update_preferences, verify_api_key
from orderflow.audit import record_operation
from orderflow.billing import Payment, accept_payment_callback
from orderflow.imports import read_document
from orderflow.notifications import notify_followers, webhook_destination_allowed
from orderflow.orders import calculate_total
from orderflow.storage import connect_database, find_orders_by_email, save_order
from orderflow.web import Handler


@pytest.mark.parametrize("role", ["admin", "user"])
def test_tenant_boundary(role):
    principal = Principal(1, role, 7)
    own = {"tenant_id": 7, "owner_id": 1}
    assert can_view_order(principal, own)
    assert not can_view_order(principal, dict(own, tenant_id=8))
    assert not can_view_order(principal, {"owner_id": 1})
    assert not can_view_order(replace(principal, active=False), own)
    assert can_view_order(principal, dict(own, owner_id=2)) == (role == "admin")


@pytest.mark.parametrize(("address", "allowed"), [
    ("https://Shop.Example/cart", True),
    ("https://pay.shop.example/", True),
    ("https://othershop.example/", False),
    ("https://shop.example.other/", False),
    ("https://user@shop.example/", False),
    ("https://shop.example:invalid/", False),
    ("https://[invalid", False),
    ("//shop.example", False),
    ("/\\elsewhere", False),
])
def test_url_boundary(address, allowed):
    assert safe_return_url(address, "shop.example") is allowed
    assert webhook_destination_allowed(address, {"shop.example"}) is allowed


def test_preferences():
    account = Account(1, "a@example.test", "user")
    update_preferences(account, {"role": "admin", "active": False, "user_id": 3,
                                 "email": "other", "preferred_currency": "EUR"})
    assert account == Account(1, "a@example.test", "user", True, "EUR")


def test_exact_api_key():
    assert verify_api_key("ключ", "ключ")
    assert not verify_api_key("key ", "key")
    assert not verify_api_key("", "")


def test_log_has_only_public_attributes(caplog):
    attrs = {"order_id": 2, "token": "private", "details": {"phone": "personal"}}
    with caplog.at_level(logging.INFO, logger="orderflow.audit"):
        event = record_operation("a@example.test", "create", attrs)
    logged = json.loads(caplog.records[-1].getMessage().removeprefix("AUDIT_EVENT "))
    assert logged == {"timestamp": event["timestamp"], "action": "create",
                      "attributes": {"order_id": 2}}
    assert event["attributes"]["token"] == "private"


def test_callback_authenticates_all_fields():
    payment = Payment(1, 150, "RUB", "p1", "captured")
    payload = (b'{"amount":150,"currency":"RUB","order_id":1,'
               b'"reference":"p1","status":"captured"}')
    signature = hmac.digest(b"test", payload, "sha256").hex()
    auth = {"signature": signature, "secret": "test"}
    assert accept_payment_callback(payment, "rub", {1}, **auth)
    assert not accept_payment_callback(payment, "rub", {1})
    assert not accept_payment_callback(payment, "usd", {1}, **auth)
    assert not accept_payment_callback(payment, "rub", {2}, **auth)
    assert not accept_payment_callback(replace(payment, amount=151), "rub", {1}, **auth)


def test_document_must_stay_inside_root(tmp_path):
    root = tmp_path / "store"
    (root / "folder").mkdir(parents=True)
    (root / "folder" / "doc").write_text("ok", encoding="utf-8")
    assert read_document(root, "folder", "doc") == "ok"
    with pytest.raises(ValueError):
        read_document(root, "..", "doc")
    with pytest.raises(ValueError):
        read_document(root, "folder", tmp_path / "doc")


def test_distinct_recipients():
    followers = ["one", "two"]
    callbacks = notify_followers(followers, "A")
    assert [callback()["recipient"] for callback in callbacks] == followers


def test_apostrophe_in_email():
    with closing(connect_database()) as connection:
        email = "o'brien@example.test"
        save_order(connection, email, 150)
        assert find_orders_by_email(connection, email) == [(1, email, 150)]


@pytest.mark.parametrize(("express", "region", "fee"), [
    (True, "local", 450), (True, "remote", 900), (True, "other", 650),
    (False, "local", 150), (False, "remote", 400), (False, "other", 250),
])
def test_delivery_fees(express, region, fee):
    items = [{"product_id": 2, "quantity": 1}]
    assert calculate_total(items, express=express, region=region) == 900 + fee


def test_json_response():
    handler = Mock(wfile=BytesIO())
    Handler.send_json(handler, {"text": "заказ"})
    assert json.loads(handler.wfile.getvalue()) == {"text": "заказ"}
    fields = [call.args[0] for call in handler.send_header.call_args_list]
    assert fields == ["Content-Type", "Content-Length"]


def test_malformed_json():
    handler = Mock(path="/api/quote", headers={"Content-Length": "1"}, rfile=BytesIO(b"{"))
    Handler.do_POST(handler)
    handler.send_json.assert_called_once_with({"error": "Invalid input"}, 400)
