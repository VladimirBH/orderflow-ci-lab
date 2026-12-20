import hashlib
import hmac
import json
import logging
from contextlib import closing

from orderflow.access import Principal, can_view_order, safe_return_url
from orderflow.accounts import Account, update_preferences, verify_api_key
from orderflow.audit import record_operation
from orderflow.billing import Payment, accept_payment_callback, payment_callback_payload
from orderflow.imports import read_document
from orderflow.notifications import notify_followers, webhook_destination_allowed
from orderflow.storage import connect_database, find_orders_by_email, save_order


def test_distinct_callbacks_preserve_each_recipient():
    callbacks = notify_followers(["anna@example.test", "ivan@example.test"], "ORDER-12")
    assert [action() for action in callbacks] == [
        {"recipient": "anna@example.test", "reference": "ORDER-12"},
        {"recipient": "ivan@example.test", "reference": "ORDER-12"},
    ]


def test_allowed_paths_and_document_reader(tmp_path):
    folder = tmp_path / "invoices"
    folder.mkdir()
    (folder / "example.txt").write_text("OrderFlow", encoding="utf-8")
    assert read_document(str(tmp_path), "invoices", "example.txt") == "OrderFlow"
    assert safe_return_url("/account/orders", "shop.example.test")
    assert webhook_destination_allowed(
        "https://notifications.shop.example.test/events", {"shop.example.test"}
    )


def test_parameter_binding_handles_a_normal_email_with_apostrophe():
    email = "o'connor@example.test"
    with closing(connect_database()) as connection:
        save_order(connection, email, 500)
        save_order(connection, "other@example.test", 700)
        assert find_orders_by_email(connection, email) == [(1, email, 500)]


def test_admin_view_and_editable_preference():
    owner = Principal(1, "admin", 3)
    assert can_view_order(owner, {"owner_id": 2, "tenant_id": 3})
    assert not can_view_order(Principal(1, "admin", 3, False), {"owner_id": 2, "tenant_id": 3})
    account = Account(1, "customer@example.test", "user")
    view = update_preferences(account, {"preferred_currency": "EUR"})
    assert account.preferred_currency == "EUR"
    assert view["role"] == "user"


def test_audit_serialization_keeps_only_allowed_log_fields(caplog):
    with caplog.at_level(logging.INFO, logger="orderflow.audit"):
        result = record_operation("student@example.test", "export", {"count": 2, "note": "draft"})
    event = json.loads(caplog.records[-1].getMessage().removeprefix("AUDIT_EVENT "))
    assert event["actor"] == "[redacted]"
    assert event["attributes"] == {"count": 2}
    assert result["attributes"]["note"] == "draft"


def test_existing_api_key_normalization_and_blank_configuration():
    assert verify_api_key(" учебный-ключ ", "учебный-ключ")
    assert not verify_api_key("", "")


def test_authenticated_payment_contract():
    payment = Payment(12, 700, "RUB", "test-reference", "captured")
    secret = "local-unit-test-key"
    signature = hmac.new(
        secret.encode("utf-8"), payment_callback_payload(payment), hashlib.sha256
    ).hexdigest()
    assert accept_payment_callback(payment, "rub", {12}, signature=signature, shared_secret=secret)
    assert not accept_payment_callback(payment, "rub", {12})
