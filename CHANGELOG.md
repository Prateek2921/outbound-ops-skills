# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Repository scaffolding: README, MIT license, contributing guide, code of conduct, security policy, CI workflow, issue and PR templates.
- `tests/smoke_test.py` covering every skill against its bundled example.
- `docs/USAGE.md` full command reference and `docs/SKILL-FORMAT.md` authoring guide.

## [1.0.0] — 2026-12-07

Initial release of the ten outbound-ops preflight skills.

### Added
- **Lead List Preflight** — email and phone normalization, typo and disposable domain detection, duplicate removal, issues CSV and summary.
- **Email Deliverability Preflight** — 0–100 spam-risk score, trigger-word detection, link and image balance, CAN-SPAM checks, SPF/DKIM/DMARC checklist with optional live DNS.
- **CRM Import Preflight** — HubSpot, Salesforce and Pipedrive field mapping with confidence scores, required-field blocking, duplicate detection, date and phone normalization.
- **ICP Fit Scorer** — weighted scoring against a JSON ICP, must-have caps, exclusions, A–D tiering with per-lead reasons.
- **Personalization Pack** — segment discovery from a lead CSV, data-quality warnings, and the rules for segment-level first lines and a three-email sequence.
- **Inbound Lead Triage** — rule-based scoring, queue routing, SLA calculation, existing-customer detection and first-response briefs.
- **Consent & Compliance Preflight** — GDPR, CAN-SPAM and CCPA gap checklist driven by an intake JSON, with blocking/confirm/pass separation.
- **Lead Routing Rules Builder** — capacity-weighted round-robin, backups, overlap and gap detection, YAML output and edge-case catalogue.
- **Discovery Call Prep Brief** — snapshot with explicit unknowns, labeled pain hypotheses, five questions, objection frames and a 30-minute agenda.
- **Outbound Performance Diagnoser** — funnel rates from raw counts, ordered bottleneck detection, likely causes and one next test.

### Known limitations
- CSV only; no XLSX parsing.
- Deliverability scoring is relative risk, not an inbox placement test.
- Compliance output is an operational checklist, not legal advice.
