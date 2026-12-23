# Pre-launch Legal Compliance Audit

**Version 2.1.0** · [MIT](LICENSE) · English instructions · Local validation with Python 3.10+

Use this agent skill to compare what a website or application promises with what a customer actually experiences before release. It supports websites, SaaS, APIs, mobile and desktop apps, restaurants, POS, bookings and electronic contracts. It can help an authorized team investigate, document and retest an issue. Release decisions remain with people.

**Example.** A receipt shows two card captures for one offline order. A patch passes unit tests, but nobody has re-run the original checkout. The [example record](examples/pos.json) keeps the HIGH issue open and returns **NOT_READY**, even with other evidence missing.

## What's new in 2.1

The reviewer now reconciles failures even when a passing row omits them. Independent review records identify the actual retests. Approval receipts bind to an ID, purpose, role, subject and target. Source coverage is checked per market. A follow-up compares the prior record and flags unapproved risk reductions. The package validator also checks the workflow, tests and release inventory.

**Migration required for 2.0 records.** Start with the [2.1 record guide](references/record.md). Preserve original evidence privately. For first-time clearance use FIRST and the explicit --first-review option. A follow-up needs the prior identifier and --previous pointing to the actual prior record. Missing history prevents unconditional clearance. Keep archived decisions under owner control.

## Install

Install the **whole folder** named `pre-launch-legal-compliance-audit`. Version 2 uses relative references. Copying only SKILL.md loses the guides, templates and tools. A project that supports the .agents/skills convention can use this command from its root, after reviewing the source. Use an unused destination.

```sh
git clone --branch release/v2.1.0 --single-branch https://github.com/meisamsms/pre-launch-legal-compliance-audit.git .agents/skills/pre-launch-legal-compliance-audit
```

This command selects the 2.1 branch. For archive installation, unpack it once, rename the contained folder to `pre-launch-legal-compliance-audit` if it has a branch suffix, and copy the folder under your host's skill directory. Check that the skill directory contains [SKILL.md](SKILL.md) directly. For another agent, use its supported skill location or give it the folder and ask it to follow SKILL.md. Discovery, browsing, file access and testing vary by host. No automatic scheduling or background monitoring is installed.

## Try it

**Read-only**

> Use $pre-launch-legal-compliance-audit to review the release candidate and authorized staging flows before launch. Keep the product unchanged. Verify current official sources, identify actual blockers and give me the evidence, uncertainty and next decision for each one.

**Controlled changes**

> Use $pre-launch-legal-compliance-audit. In the local branch, fix only unambiguous low-risk accessibility issues. Preserve existing work, rerun the affected journeys and leave billing, data collection and legal commitments unchanged. Prepare private draft text for review.

**Rerun after a change**

> Compare the previous private audit to this candidate. Recheck changed vendors, markets, policies and source versions. Explain which evidence remains usable and what must be tested again. Do not publish anything.

## Check the package offline

Run these commands from the extracted directory. No Python package installation is needed.

```sh
python3 -B scripts/validate-skill.py
python3 -B -m unittest discover -s tests -v
python3 -B scripts/validate-report.py examples/pos.json --first-review
python3 -B scripts/render-report.py examples/pos.json --first-review
python3 -B scripts/release-gate.py examples/pos.json --first-review
```

The final example intentionally exits with **1**. The record is structurally valid and the synthetic product has a release blocker. Replace python3 with a suitable Python 3.10+ launcher on Windows. For audit work copy the [blank record](assets/templates/audit.json) to a private location outside the repository, then follow the [record guide](references/record.md). The example, fixtures and template are never real evidence.

| Result | Exit | Meaning |
|---|---|---|
| READY | 0 | Material checks and required approvals are supported. Optional suggestions may remain. |
| NOT_READY | 1 | An established blocker or required approval is unresolved. |
| INSUFFICIENT_EVIDENCE | 2 | A material gap, incomplete condition or invalid input prevents clearance. Unreadable inputs also return 2. |
| READY_WITH_CONDITIONS | 3 | Nonblocking commitments remain with owners and dates. |

The decision is relative to the record's review date and target. Repeat the review before relying on older output. Never automate deployment from this result.

## What ships

- [Workflow](SKILL.md) and [20 baseline controls](references/baseline.md). The 45 capabilities include five investigation steps, one decision policy, 25 routed product checks and 14 quality controls. The 20 baseline checks are a separate coverage dimension.
- [Product routing](references/modules.json), [jurisdiction research](references/jurisdictions/research.md), [verification and approvals](references/quality.md), [JSON Schema](schemas/audit.schema.json) and [report format](assets/templates/report.md).
- Local tools for private Markdown summaries, record validation, coverage, evidence metadata, reference metadata, change comparison, decision logic, target identity, package checks and heuristic JSON redaction.
- [Behavioral prompts](evals/evals.json), [manual evaluation instructions](evals/README.md), automated tests and a repository workflow for the skill itself. No private audits should run in this public project.

## Maintainer checks

Run the validator and the full test suite from a clean checkout. The [release manifest](schemas/package-manifest.json) lists the distributed files, their SHA-256 digests with normalized line endings and the expected test method count. Review new files before adding their relative paths to the inventory. After inspecting intentional changes, run `python3 -B scripts/package_integrity.py --write` locally, then rerun the tests. CI only verifies the inventory. An inventory stored with the code detects missing or changed files but cannot authenticate authorship.

## Limits and privacy

The scripts check supplied data offline. The agent and reviewer must inspect the real product, confirm underlying facts, open official sources, assess applicability and obtain actual approvals. No script authenticates a person, validates legal meaning, discovers all laws or guarantees complete redaction. Keep private records, prompts, credentials and client evidence out of GitHub and external services. For full audit behavior, the host needs authorized source and test access plus live legal research. Missing material evidence limits the recommendation.

## Legal disclaimer

This skill is provided for informational, educational,
and software engineering purposes only.

It does not constitute legal advice, establish an
attorney-client relationship, or replace professional
legal counsel.

AI-generated assessments may contain errors, omissions,
or outdated information.

No guarantee is made regarding legal compliance,
regulatory approval, accuracy, completeness, or
protection against lawsuits, penalties, or damages.

Users are responsible for independently verifying all
findings and obtaining qualified legal advice before
making legal, regulatory, or business decisions.

Use this skill at your own risk.
