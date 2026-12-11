# Intent: customers see where their order is
Author: Sam Lee (support). Status: draft.

## Problem
Customers phone support to ask where their order is. Support answers about 40 calls a week with the same lookup, and each call takes a person away from refunds and damaged-goods cases.

## Proposed outcome
A customer who has placed an order can see its current status without contacting anyone, and gets an email when the status changes.

## Affected users and systems
Customers, the support team, and the shop backend's orders and notification code.

## Constraints
- Customers must only ever see their own orders.
- Email goes through the existing notify module only.
- No new third-party services.

## Open questions
- Q1. Should orders placed as a guest, without an account, be trackable?
