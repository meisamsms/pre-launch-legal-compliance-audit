# Private record guide · schema 2.1

Use Python 3.10+ from the skill directory. Run audit commands on private files. They read local inputs and write to standard output. The separate maintainer command for updating the package manifest is never part of an audit. No supplied tool sends forms, contacts providers, verifies the meaning of a law or authorizes release.

## 1. Establish the target and history

1. Copy [the blank record](../assets/templates/audit.json) outside the repository. Replace sample dates with the actual review day and planned launch day in YYYY-MM-DD format. Identify product, build, environment, configuration, policies, providers and each market. Use stable non-sensitive identifiers.
2. Run `python3 scripts/target-id.py "$A"` with A set to the private record path. Copy the returned context into the record. Current evidence needs that build and context. Never relabel historical observations.
3. Check the private review history. The template begins with `previous_audit` set to UNKNOWN. For a genuine first review set it to FIRST and supply `--first-review` when asking for a decision. Confirm this with the release owner when the history is uncertain. For a follow-up preserve the accepted prior record, run `python3 scripts/audit-id.py "$BEFORE"`, place the returned identifier in the new record's previous_audit field and supply `--previous "$BEFORE"`. Use the prior record for every gate, report and detailed check. The two digests bind data to a target and to a prior record respectively. Neither proves identity or completeness.
4. Leave missing evidence visible. Only set FULL and each attestation after its specific work is complete. Mark material unknowns in gaps. Never invent a first review to clear a missing-history warning.

## 2. Link evidence in both directions

Keep B01 through B20 and all 25 product module IDs. Use separate IDs such as B15@mobile and B15@desktop where outcomes differ. Add a reason, scope and evidence IDs to each row. Use PASS, FAIL or EXCLUDED only with matching evidence. Record unavailable checks as PARTIAL or UNKNOWN. Link each unresolved failure ID to an open non-optional finding for the same check.

Each evidence item names exact scoped check IDs, date, build, context, actor, private locator, result and sanitized observation. Kinds are TEST, RETEST, REVIEW, OBSERVATION, RECORD and OWNER. OWNER alone cannot prove a passed test. Record explicit PASS, FAIL, EXCLUDED, OBSERVED or GRANTED results. A current failure still counts if a row omitted its ID. Keep original failures in the inventory.

Close a finding only after repeating the original journey and applicable regression tests on the target. Use fresh passing RETEST entries linked from both the finding's retest list and its matching PASS rows. To resolve an earlier failure on the same target, the retest must explicitly list its failure IDs in `supersedes`. Retain them under the finding's original evidence. For a new target preserve historical IDs, with no cross-build supersession.

A HIGH or CRITICAL closure also needs a passing REVIEW entry in the finding's retest list. Its `reviews` array names the exact passing retest IDs for the relevant check. The author, tester and independent reviewer must be identified. The reviewer must be distinct from the author and all testers on the finding, including testers on other affected checks. Use separate locators for their actual artifacts. Never use placeholders or multiple identities for one person. Check authority and independence manually.

## 3. Scope legal sources

Each rule records jurisdiction, citation, category, URL, revision, access day (checked), operative date where applicable, review_by, applicability, verification, basis and exact checks. Use HTTPS for public sources. Private contracts can use private citations and null URLs. Separate LAW, CONTRACT, GUIDANCE, STANDARD, PRACTICE and PROPOSAL.

Map a rule to its exact target jurisdiction or add `markets` with the covered target names when one authority spans several markets. Each target market needs a current verified law or guidance disposition, including any supported exclusions. Investigate all relevant authorities. A minimum count cannot establish completeness.

Reopen primary sources for each audit. A null review_by covers only the day checked. For a future launch record a justified next recheck date covering launch, or report the gap. An applicable law needs an effective date no later than launch. Dates are internal evidence policy. Always check amendments and any changes before deployment.

A CONFIRMED_CONFLICT must link each affected check to a current applicable law or contract. Use OBSERVATION for the technical facts and POSSIBLE_CONFLICT for an unconfirmed interpretation. Split a claim when authorities differ. A rule reference does not decide enforceability.

## 4. Record decisions and approvals

Include scenario, causal evidence, impact, likelihood, confidence, effort, recommendation, residual risk and rollback where applicable. Use OPTIONAL for improvements that do not affect release, CONDITION for assigned nonblocking commitments and BLOCKER for confirmed release blockers. HIGH and CRITICAL cannot be OPTIONAL or CONDITION. Unassigned, TBD and similar values cannot satisfy ownership. Track legal_review independently. REQUIRED means a pending material legal decision.

Use EDIT for permission to change the product, RELEASE only for mandatory release approvals and RECLASSIFY for owner-reviewed reductions. A pending or denied RELEASE blocks. Unknown status creates a gap. Each GRANTED receipt needs its own locator and an evidence field named `grant` matching the approval exactly. For example, this is a fragment of a simulated GRANTED evidence item.

```json
{
  "grant": {
    "id": "A-025",
    "kind": "EDIT",
    "role": "Finance",
    "subject": "Retry correction in the sandbox"
  }
}
```

Check the actual receipt and signer. This example is included in [the POS scenario](../examples/pos.json). Do not use edit receipts for release or recycle one receipt across subjects.

## 5. Reconcile changes

Preserve open IDs and original evidence. Compare before and after using stable control IDs. A missing prior blocker, removed mandatory approval or silent downgrade prevents clearance. Do not lower severity to close a defect. For verified closure retain the original classification and supply fresh proof.

For a genuine documented risk reassessment, preserve the controls, describe the reason in `reclassification_reason`, and link a newly granted RECLASSIFY decision in approval_ids. The owner receipt must be new, current, dated no earlier than the prior review and cover all affected checks. New retests, reviews for closure and owner receipts for a downgrade need fresh IDs and private locators. Use a distinct versioned locator for each new artifact. Use the exact transition as subject, for example `F-1 HIGH/BLOCKER -> LOW/OPTIONAL`. Verify that the owner actually approved the reclassification. A persisting failed control cannot be waived into a pass.

Use the last trusted accepted record for comparison. Never treat a rejected or incomplete candidate as the next baseline. Archive the full private history. The tools compare two supplied records and cannot discover a missing file, a falsely asserted initial review or an omitted earlier decision.

## 6. Commands

Set A and BEFORE to private paths. The example uses a follow-up. For a genuine initial run replace each `--previous "$BEFORE"` with `--first-review` and omit the comparison. On Windows use your Python launcher and quoted full paths.

```sh
A="/private/current.json"
BEFORE="/private/accepted.json"
python3 scripts/audit-id.py "$BEFORE"
python3 scripts/target-id.py "$A"
python3 scripts/validate-report.py "$A" --previous "$BEFORE"
python3 scripts/check-coverage.py "$A" --previous "$BEFORE"
python3 scripts/validate-evidence.py "$A" --previous "$BEFORE"
python3 scripts/verify-references.py "$A" --previous "$BEFORE"
python3 scripts/compare-audits.py "$BEFORE" "$A"
python3 scripts/release-gate.py "$A" --previous "$BEFORE"
python3 scripts/render-report.py "$A" --previous "$BEFORE"
python3 scripts/redact-sensitive-data.py "/private/minimized-log.json"
```

The gate uses 0 for READY, 1 for NOT_READY, 2 for INSUFFICIENT_EVIDENCE or unreadable input, and 3 for READY_WITH_CONDITIONS. Inspect the JSON and check record_valid. No exit code grants permission to deploy. Correct invalid records before relying on them. Keep confirmed blockers visible if a record cannot be read.

Other tools use 0 for completion of the requested check and 2 for errors or required reconciliation. In particular, a change comparison can request review even when the new record passes its own checks. The Markdown renderer reports rendering success only. Check the redacted output manually. External verification of authority and scope remains necessary.

### Decision reasons

Read blockers first, then gaps and errors. A code suffix points to the exact record ID or the one-based position in the market list. For a manual scenario without identifiers, give the reason in words. These are common cases.

| Code | Follow-up |
|---|---|
| `OPEN` | Keep the material defect open until its resolution is verified. |
| `CONFLICTING_PROOF` | Reconcile the contradictory entries. If a repeatable defect is established, correct the check and record the blocker before running the gate again. |
| `UNTRACKED_FAILURE` | Link every outstanding failure to the finding that explains it. |
| `CLOSURE_PROOF` or `REUSED_CLOSURE_PROOF` | Obtain fresh retests and, where required, independent review of those retests. |
| `MANDATORY_APPROVAL` | Obtain the required release decision. A permission to edit has a different scope. |
| `UNAPPROVED_DOWNGRADE` | Preserve the prior classification until a documented reassessment or verified closure. |
| `PREVIOUS_AUDIT_REQUIRED` or `PREVIOUS_AUDIT_MISMATCH` | Locate the correct accepted baseline and check its identifier. |
| `UNREVIEWED_MARKET` or `RECHECK_RULE` | Check the affected market and source against the planned launch. |

For example, two conflicting observations that cannot be reconciled leave a gap. A verified second charge on a single order establishes a blocker. Preserve both observations and document the verified outcome. Offline checks cannot infer the severity of an observation from its wording.

## 7. Upgrade from 2.0

Keep originals read-only. Version 2.0 records cannot receive direct clearance from the 2.1 gate. For each ongoing audit reconstruct the last trusted baseline with the new template using the actual records, leaving unavailable facts unknown. Preserve original findings and evidence IDs. Add independently verified grant details, review links and source coverage only when available. Record the migration and any uncertainty. Use that reconciled baseline as BEFORE for a fresh assessment. Do not infer a pass, backdate a review or manufacture a signature.
