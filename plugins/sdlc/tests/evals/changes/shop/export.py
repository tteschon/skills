"""CSV export of every order, for the support team."""
import csv


def export_orders(store, path: str) -> None:
    with open(path, "w", newline="") as f:
        out = csv.writer(f)
        for order in store._orders.values():
            out.writerow([order.id, order.customer_email, order.status])
