# Plan: customers see where their order is (from intent.md and spec.md)
Risk: higher - returns customer order data. Approver: shop backend technical lead.

## Files that change
shop/orders.py, tests/test_orders.py

## Order of work
1. Add `status_for(store, order_id, email)` to shop/orders.py, with tests for the owner, another customer and a missing order (R1, R2).
2. Add `change_status(store, order_id, status)` to shop/orders.py, which sets the status and then emails the customer, with a test that patches `notify.send_email` (R3).

## Risks
`OrderStore.get` raises KeyError for a missing order, so step 1 must catch it or R2 fails. `notify.send_email` raises NotImplementedError until the provider is configured, so step 2 is only proven with it patched (spec concern 2). Guest orders stay out (spec concern 1).

## Proof
`uvx pytest -q tests/test_orders.py`: test_status_for_owner shows R1; test_status_for_hides_other_orders gets None for another customer's order and for a missing one (R2); test_change_status_emails_customer checks the recipient and the new status passed to `send_email` (R3).
