# Private audit record and local commands

Use Python 3.10+ from the skill directory. All supplied scripts use the standard library, read local inputs and print to standard output. No script submits forms, accesses the web, edits the product, verifies an official source's meaning or grants deployment permission. Never upload private records to GitHub.

## Prepare a record

1. Copy the blank template to a new private location outside this project. Replace the sample dates. Set as_of to the actual review date and target.launch to the intended release day. All dates use YYYY-MM-DD. Record the product, build, environment, configuration and feature flags, vendor revision, policy revision and market list. Use stable non-sensitive identifiers.
2. Run the target command and replace context with the returned string. Evidence for the current target must carry the same build and context. Never restamp historical observations. A context is a change indicator, not a signature.
3. Keep a FULL scope only after examining all material workflows. Record unknowns in gaps and leave unsupported attestations false. An empty gap list means no known unresolved material unknowns. Unknown required approvals differ from known pending ones.
4. Complete checks, evidence, rules, approvals and findings using the schema and the synthetic example. Preserve evidence in private storage. Use opaque IDs starting with a letter and no personal identifiers. Avoid placeholders in final facts. Dates and IDs must be exact.

## Relationships

- **checks** includes all B01–B20 rows and a row for each of 25 module IDs, even if excluded. Split a row into unique IDs such as B15@mobile and B15@desktop when scopes differ. Replace the aggregate row or narrow its scope. PASS, FAIL and EXCLUDED require relevant evidence. An exclusion needs a specific reason. PARTIAL and UNKNOWN keep the gate open for investigation. A FAIL requires a non-optional open finding. Keep optional ideas on otherwise supported rows.
- **evidence** links back to exact scoped checks. Use OBSERVATION, TEST, RECORD, REVIEW or RETEST as appropriate. OWNER alone can support exclusion or approval but cannot prove a passed technical test. Use a private locator, sanitized observation, actual actor, date, build and context. Set result to the actual PASS, FAIL, EXCLUDED, GRANTED or OBSERVED outcome. Each definitive row needs a matching result. Link original evidence to the finding and current results to the row. Closing a defect requires a new PASS retest linked to both the row and the finding. A review must also record PASS to support closure.
- **rules** represent material authorities reviewed, including evidenced exclusions. Category is LAW, CONTRACT, GUIDANCE, STANDARD, PRACTICE or PROPOSAL. Include jurisdiction, exact provision in citation, revision, checked date, operative date when known, review_by if a recheck is due, applicability, verification, rationale and checks. Public references require an HTTPS link. A private contract can have a null URL and private citation. Require at least one current official law or guidance review for a full legal recommendation. Use gaps for missing authorities. A single citation cannot by itself justify the research_complete attestation. Record every relevant market.
- **findings** reference checks, evidence, rules, approvals, consequence and fix. Use OBSERVATION for a verified fact, POSSIBLE_CONFLICT for a hypothesis, CONFIRMED_CONFLICT only with directly relevant verified applicable law or contract. Label applicable technical standards separately. Distinguish legal_review from edit approval. REQUIRED means an outstanding material review. Use null for an unassigned owner, follow_up or change_author. For a condition require a real owner and non-overdue follow_up. Document any open legal uncertainty in gaps.
- **remediation** retains the original evidence. OPEN or FIXED_NOT_VERIFIED remains unresolved. VERIFIED_CLOSED requires PASS for all linked checks and current RETEST evidence covering them. HIGH and CRITICAL also require a change author and independent REVIEW on the target. Use a single canonical pseudonym per actor. Verify actual independence manually.
- **approvals** identify EDIT or RELEASE, exact subject, role, current state and evidence for GRANTED. Use RELEASE only for mandatory approvals. PENDING or DENIED release approval blocks. UNKNOWN creates a gap. Never treat a recommendation or an agent-generated note as an approval.

## Commands

Replace the sample path with a private file. Commands below use POSIX shell syntax. On Windows call Python with the quoted full file path in place of the variable.

```sh
A="/private/audit.json"
python3 scripts/target-id.py "$A"
python3 scripts/validate-report.py "$A"
python3 scripts/check-coverage.py "$A"
python3 scripts/validate-evidence.py "$A"
python3 scripts/verify-references.py "$A"
python3 scripts/release-gate.py "$A"
python3 scripts/render-report.py "$A"
python3 scripts/compare-audits.py "/private/before.json" "$A"
python3 scripts/redact-sensitive-data.py "/private/minimized-log.json"
```

The gate returns 0 for READY, 1 for NOT_READY, 2 for INSUFFICIENT_EVIDENCE or unreadable input, and 3 for READY_WITH_CONDITIONS. Only 0 is unconditional. A known blocker takes precedence over gaps on a readable record. Record validity and readiness are separate. Correct all record errors before relying on results. Never use unreadable input to dismiss an existing blocker.

Other commands use 0 for a successful check or 2 for input errors or unresolved checks. The Markdown renderer prints a private summary to standard output. Its exit code indicates rendering success only. Review redactions and retain detailed proof separately. Coverage counts rows, not passes. A valid record can contain open findings. Verification scripts check metadata only. For comparison, reconcile all removed open findings and mapped changes before reusing prior results. A changed target or rule, missing open finding, or invalid record returns 2 for reconciliation. The script does not poll websites. Redaction is heuristic and prints potentially sensitive output. Use private storage and check manually.

Use the complete schema for field definitions. The bundled checker supports exactly the schema keywords used here. Validate the schema separately with a Draft 2020-12 implementation if extending it. Import legacy reports manually into the new template. Do not infer evidence from a previous READY label.
