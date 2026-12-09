import pytest
from shop.orders import Order, OrderStore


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
