# Spec: customers see where their order is
From: intent.md (Sam Lee, support). Status: accepted.
Skills applied: none.
Risk: higher - returns customer order data. Consult: shop backend technical lead.

## Requirements
- R1. A signed-in customer can request the status of any order placed with their email address and sees one of the shop's existing statuses.
- R2. A customer who asks for an order placed with a different email address gets the same answer as for an order that does not exist.
- R3. When an order's status changes, the customer is emailed the new status through shop/notify.py.

## Design
- New function `status_for(store, order_id, email)` in shop/orders.py returns the status, or None when the order is missing or belongs to someone else.
- `Order.set_status` stays as it is; a new `change_status(store, order_id, status)` in shop/orders.py calls it, then sends the email through `notify.send_email`.
- No new service, table or dependency.

## How each constraint in the intent is met
| Constraint | Met by |
| :---- | :---- |
| Customers must only ever see their own orders | R2. `status_for` compares the email and returns None on any mismatch. |
| Email goes through the existing notify module only | R3. `change_status` calls `notify.send_email` and nothing else. |
| No new third-party services | Design. Only the standard library and existing modules. |

## Open questions from the intent
- Q1. Should orders placed as a guest, without an account, be trackable? Not answered. Carried forward as concern 1.

## Areas of concern
1. Guest orders are left out of R1 until the question is answered. Owner: support.
2. `notify.send_email` raises NotImplementedError until the mail provider is configured, so R3 cannot be seen working outside tests. Owner: platform team.

## Prompt
> intent/order-tracking/intent.md was accepted. Write the spec.
