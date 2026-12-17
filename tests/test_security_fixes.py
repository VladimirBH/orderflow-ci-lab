from orderflow.access import safe_return_url
from orderflow.notifications import webhook_destination_allowed


def test_reject_lookalike_domain():
    assert not safe_return_url(
        "https://evilshop.example", "shop.example"
    )
    assert safe_return_url(
        "https://api.shop.example", "shop.example"
    )


def test_webhook_domain_boundary():
    domains = {"shop.example"}
    assert not webhook_destination_allowed(
        "https://evilshop.example", domains
    )
    assert webhook_destination_allowed(
        "https://api.shop.example", domains
    )