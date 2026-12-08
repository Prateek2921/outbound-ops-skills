# Outbound Ops Skills

[![CI](https://github.com/Prateek2921/outbound-ops-skills/actions/workflows/ci.yml/badge.svg)](https://github.com/Prateek2921/outbound-ops-skills/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)](pyproject.toml)
[![No dependencies](https://img.shields.io/badge/dependencies-none-brightgreen.svg)](#requirements)
[![Built by Prateek](https://img.shields.io/badge/built%20by-Prateek-6f42c1.svg)](https://github.com/Prateek2921)

A preflight toolkit for outbound teams. Ten small, deterministic skills that check work **before** it reaches a list, an inbox, a CRM or a call — so the expensive mistake happens on your machine, not in front of a buyer.

Every skill is plain `SKILL.md` instructions plus a stdlib-only Python script. No API keys, no SaaS subscription, no telemetry. Load a skill into your AI agent (Claude Code, Codex, Cursor, OpenCode, or anything that reads `SKILL.md`) and it runs locally.

![Outbound Ops Skills architecture: a user or agent runs each of the ten preflight skills — grouped into preflight checks, lead prioritization, sales execution and performance analysis — and every run produces a concrete artifact](docs/images/outbound-ops-skills-architecture.png)

*One user or agent, ten skills, a concrete artifact from every run. Diagram generated with [GitDiagram](https://gitdiagram.com/Prateek2921/outbound-ops-skills).*

## Why these exist

Outbound tooling is usually split between dashboards that only report and scripts that only transform. The failure modes live in between:

- a list that looks fine until 18% of it bounces
- an email that reads well and trips three spam filters
- a CRM import rejected for a missing `LastName`
- a good list worked in list order instead of fit order

These skills turn each of those into a check with a verdict, a reason, and an artifact you can hand to someone else.

## Who it's for

Solo founders, small RevOps teams and agencies running outbound without a platform budget. If you can run `python` and keep your data in CSV, you can run every skill here. If you'd rather work through an agent, point Claude Code, Codex, Cursor or OpenCode at the skill folder and it will do the running and the explaining.

## The ten skills

| # | Skill | Input → output | Price on Agensi |
|---|---|---|---|
| 1 | [Lead List Preflight](skills/lead-list-preflight) | Lead CSV → clean CSV, issues CSV, summary | $9 |
| 2 | [Email Deliverability Preflight](skills/email-deliverability-preflight) | Subject + body + domain → 0–100 score, findings, SPF/DKIM/DMARC checklist | $12 |
| 3 | [CRM Import Preflight](skills/crm-import-preflight) | Any CSV → field map, blocked rows, ready-to-import file | $9 |
| 4 | [ICP Fit Scorer](skills/icp-fit-scorer) | Leads + ICP JSON → A–D tiers with reasons | Free |
| 5 | [Personalization Pack](skills/personalization-pack) | Leads + offer → segments, first lines, 3-email sequence | Free |
| 6 | [Inbound Lead Triage](skills/inbound-lead-triage) | Form submissions → score, queue, SLA, reply brief | Free |
| 7 | [Consent & Compliance Preflight](skills/consent-and-compliance-preflight) | List source + setup → GDPR/CAN-SPAM/CCPA gap checklist | Free |
| 8 | [Lead Routing Rules Builder](skills/lead-routing-rules-builder) | Roster + territories → routing table, backups, edge cases | Free |
| 9 | [Discovery Call Prep Brief](skills/discovery-call-prep-brief) | Company + contact + offer → one-page call brief | Free |
| 10 | [Outbound Performance Diagnoser](skills/outbound-performance-diagnoser) | Metrics CSV → bottleneck, cause, next test | Free |

Free skills are open source here and free on Agensi. The three paid listings fund maintenance; the code in this repo is the same code and is MIT licensed, so you can also just run it.

## Requirements

- Python **3.9+**
- Nothing else. No `pip install`, no network access.

Two optional extras:

- `dnspython` — enables live SPF/DMARC/DKIM lookups in the deliverability skill (`--dns`)
- `xlsx` files — convert to CSV first; these skills read CSV only

## Quick start

```bash
git clone https://github.com/Prateek2921/outbound-ops-skills.git
cd outbound-ops-skills
```

Clean a lead list:

```bash
python skills/lead-list-preflight/scripts/lead_preflight.py \
  --input skills/lead-list-preflight/examples/sample_leads.csv \
  --outdir out/lead-list
```

```
# Lead List Preflight Summary

**Verdict:** Weak list. A large share of rows will bounce or fail to import.

## Counts
- Rows read: 8
- Unique leads kept: 7
- Duplicates removed: 1
- Valid emails: 3 (42.9% of kept rows)
...
```

Score an email:

```bash
python skills/email-deliverability-preflight/scripts/deliverability_preflight.py \
  --subject "Stock counts after the Leeds opening" \
  --body-file skills/email-deliverability-preflight/examples/body2.txt \
  --domain acme.com --outdir out/email
```

Map a CRM import:

```bash
python skills/crm-import-preflight/scripts/crm_preflight.py \
  --input skills/crm-import-preflight/examples/sample_crm.csv \
  --crm salesforce --outdir out/crm
```

## Using the skills with an AI agent

Each folder contains a `SKILL.md` with frontmatter and instructions. Point your agent at the folder, or copy the folder into your agent's skills directory.

```text
skills/lead-list-preflight/
├── SKILL.md              # instructions, inputs, rules, limits
├── scripts/
│   └── lead_preflight.py # the deterministic part
└── examples/
    └── sample_leads.csv  # runnable sample
```

The agent reads `SKILL.md`, runs the script, and reports the verdict. The script does the arithmetic; the agent does the explaining.

### Claude Code / OpenCode

```bash
mkdir -p ~/.config/opencode/skills
cp -r skills/lead-list-preflight ~/.config/opencode/skills/
```

### Other agents

Any agent that can read files and run a shell command works. If it only accepts a system prompt, paste the body of `SKILL.md` and give it access to `scripts/`.

## Design principles

1. **Deterministic core.** Scoring, parsing and validation live in Python, not in the model. The same input gives the same output.
2. **No silent drops.** Every excluded row appears in an issues file with a reason and its source row number.
3. **Separation of fact and hypothesis.** Where a skill cannot know something (ICP fit, call prep), it labels the guess instead of dressing it up.
4. **One verdict, then the reasons.** Every report opens with `SEND` / `FIX FIRST` / `DO NOT SEND` or an equivalent, then the evidence.
5. **Stdlib only.** No dependency drift, no supply-chain surface, runs on an air-gapped laptop.
6. **CSV in, CSV out.** Boring formats survive contact with real ops teams.

## Repository layout

```
outbound-ops-skills/
├── README.md
├── LICENSE
├── CONTRIBUTING.md
├── CODE_OF_CONDUCT.md
├── SECURITY.md
├── CHANGELOG.md
├── .github/
│   ├── workflows/ci.yml
│   ├── ISSUE_TEMPLATE/
│   └── PULL_REQUEST_TEMPLATE.md
├── docs/
│   ├── USAGE.md          # full command reference
│   └── SKILL-FORMAT.md   # how to write a new skill
├── tests/
│   └── smoke_test.py     # runs every skill against its example
└── skills/
    └── <skill-name>/
        ├── SKILL.md
        ├── scripts/*.py
        └── examples/*
```

## Testing

```bash
python tests/smoke_test.py
```

This runs each skill against its bundled example and asserts the expected output file exists and is non-empty. CI runs it on Python 3.9 through 3.12.

## Docs

- [Full command reference](docs/USAGE.md) — every flag for every skill
- [Writing a new skill](docs/SKILL-FORMAT.md) — frontmatter, structure, review checklist
- [Changelog](CHANGELOG.md)

## Compatibility

| Environment | Status |
|---|---|
| Linux / macOS | Supported |
| Windows (PowerShell, cmd) | Supported |
| Python 3.9 – 3.12 | Tested in CI |
| Python 3.13+ | Should work; not in the CI matrix yet |

## Contributing

Bug reports and new skill ideas are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) first. A skill is accepted when it has a deterministic script, a runnable example, a smoke test, and an honest "Limits" section.

## About

Built and maintained by [Prateek](https://github.com/Prateek2921). I wrote these checks for my own outbound work and open-sourced them so small teams can catch the expensive mistake on their own machine, before a list, inbox or CRM does.

- GitHub: [@Prateek2921](https://github.com/Prateek2921)
- Found a bug or have a skill idea? [Open an issue](https://github.com/Prateek2921/outbound-ops-skills/issues)

## License

[MIT](LICENSE). Use it, fork it, sell services built on it.
