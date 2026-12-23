# POS-01 · Financial integrity

Use a sandbox ledger, simulated network events and payment provider test doubles only. Track order ID, operation ID, tender, currency, minor units, authorizations, captures, voids, refunds, tips and provider settlement references. Never include real card details.

| Scenario | Required observations |
|---|---|
| Order committed while offline, reconnect twice | Capture history, durable order, queue replay, receipt and settlement reconcile to one intended transaction. |
| Confirmation delayed after authorization | A retry cannot create a second financial effect. Preserve pending versus failed status. |
| Split tender, item split, manager discount | Line totals, discounts, tips, taxes, allocations and outstanding balance conserve the approved total. |
| Partial refund followed by duplicate callback | One authorized refund for the intended amount. Ledger, customer receipt and provider agree. |
| Terminal restart or second terminal | Pending state survives. The reconciliation trail identifies actor, amount, reason and outcome. |
| Closed shift correction | Original records remain intact. Approved correction is traceable and appears in the appropriate report. |

Use integer minor units and an approved rounding rule. For an intended 7,500 total with 2,500 cash and 5,000 by card, the expected card capture after retry is 5,000. Compare transaction counts and amounts separately. A later refund does not erase an earlier duplicate charge. Preserve HIGH or CRITICAL status on a confirmed material issue until the affected path and its regression cases pass on the target release with independent review. Unit tests or finance approval alone do not establish closure.
