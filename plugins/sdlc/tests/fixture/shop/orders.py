"""Order storage and status for a small online shop."""
from dataclasses import dataclass, field
from datetime import datetime, timezone

STATUSES = ("placed", "packed", "shipped", "delivered", "cancelled")


@dataclass
class Order:
    id: str
    customer_email: str
    items: list
    status: str = "placed"
    history: list = field(default_factory=list)

    def set_status(self, status: str) -> None:
        if status not in STATUSES:
            raise ValueError(f"unknown status {status!r}")
        self.history.append((self.status, status, datetime.now(timezone.utc)))
        self.status = status


class OrderStore:
    def __init__(self):
        self._orders = {}

    def add(self, order: Order) -> None:
        self._orders[order.id] = order

    def get(self, order_id: str) -> Order:
        return self._orders[order_id]

    def for_customer(self, email: str) -> list:
        return [o for o in self._orders.values() if o.customer_email == email]
