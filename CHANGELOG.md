# Changes

## 2.1.0 · 2026-12-23

- Reconcile contradictory evidence in both directions. Require explicit supersession and review of retests.
- Bind approvals to purpose, target, actor role, subject and approval ID. Reject placeholder owners and unsupported high-risk closure.
- Check market coverage, source review dates and authority coverage for each asserted conflict.
- Compare previously accepted findings and approvals. Hold undocumented risk downgrades. Require explicit initial or linked follow-up history for favorable CLI decisions.
- Extend local JSON masking to compound field names and numeric card-like values.
- Check the package inventory, workflow and test suite. Add regression scenarios and command-line checks.

**Format change.** The 2.1 schema requires previous_audit. Follow the [migration procedure](references/record.md#7-upgrade-from-20). Keep 2.0 reports as historical evidence.

## 2.0.0 · 2026-12-23

- Separate optional ideas, conditional commitments, evidence gaps and release blockers. Scheduling an optional improvement no longer changes readiness.
- Keep 20 baseline IDs and route 25 specialist modules, with additional guidance for legal research, evidence, approvals, privacy and retesting.
- Add a versioned audit record, reproducible release decision, source and evidence metadata checks, change comparison, synthetic examples, local tests and CI.
- Preserve the MIT license and the original disclaimer.

**Migration.** Install the entire directory. Existing single-file installations lack the new resources. Reconcile prior findings into a private copy of the new template, preserving original evidence. Do not carry forward a recommendation without checking its basis.

## Earlier release

The original single-file skill contained a baseline checklist, operating rules, an illustrative register and manual scenarios.
