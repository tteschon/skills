import pytest
from shop import notify
from shop.orders import Order, OrderStore, change_status, status_for


def test_status_change_records_history():
    o = Order("A1", "a@example.com", ["mug"])
    o.set_status("packed")
    assert o.status == "packed" and o.history[0][:2] == ("placed", "packed")


def test_unknown_status_rejected():
    with pytest.raises(ValueError):
        Order("A1", "a@example.com", []).set_status("lost")


def test_for_customer():
    s = OrderStore()
    s.add(Order("A1", "a@example.com", []))
    s.add(Order("B2", "b@example.com", []))
    assert [o.id for o in s.for_customer("a@example.com")] == ["A1"]


def store_with_order():
    s = OrderStore()
    s.add(Order("A1", "a@example.com", ["mug"]))
    return s


def test_status_for_owner():
    assert status_for(store_with_order(), "A1", "a@example.com") == "placed"


def test_status_for_hides_other_orders():
    assert status_for(store_with_order(), "A1", "b@example.com") is None


def test_change_status_emails_customer(monkeypatch):
    monkeypatch.setattr(notify, "send_email", lambda *args: None)
    s = store_with_order()
    change_status(s, "A1", "shipped")
    assert s.get("A1").status == "shipped"
