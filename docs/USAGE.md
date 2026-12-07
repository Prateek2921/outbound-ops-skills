# Command Reference

Every skill is a Python script with a small, stable CLI. All of them take `--outdir` (default `out`) and write their report there.

```text
python skills/<skill>/scripts/<script>.py [flags]
```

- [1. Lead List Preflight](#1-lead-list-preflight)
- [2. Email Deliverability Preflight](#2-email-deliverability-preflight)
- [3. CRM Import Preflight](#3-crm-import-preflight)
- [4. ICP Fit Scorer](#4-icp-fit-scorer)
- [5. Personalization Pack](#5-personalization-pack)
- [6. Inbound Lead Triage](#6-inbound-lead-triage)
- [7. Consent and Compliance Preflight](#7-consent-and-compliance-preflight)
- [8. Lead Routing Rules Builder](#8-lead-routing-rules-builder)
- [9. Discovery Call Prep Brief](#9-discovery-call-prep-brief)
- [10. Outbound Performance Diagnoser](#10-outbound-performance-diagnoser)

---

## 1. Lead List Preflight

Normalize, validate and de-duplicate a lead CSV.

```bash
python skills/lead-list-preflight/scripts/lead_preflight.py \
  --input leads.csv --outdir out/lead-list --country US
```

| Flag | Required | Default | Meaning |
|---|---|---|---|
| `--input` | yes | — | Path to the lead CSV |
| `--outdir` | no | `out` | Folder for the three outputs |
| `--country` | no | `US` | ISO country used for phones without a country code |

**Outputs:** `leads_clean.csv`, `issues.csv`, `summary.md`

**Behaviour**

- Detects columns by name, including `E-Mail Address`, `Organization`, `Cell Phone`.
- Email checks: syntax, role accounts, disposable domains, known typo domains, reserved test domains.
- Phone: strips extensions, converts `00` prefixes, applies the default country, emits E.164, flags implausible lengths and placeholder numbers.
- Duplicates: exact email, then exact phone, then normalized name + company. First row wins.
- Excluded rows are never lost; they appear in `issues.csv` with the source row number.

**Common mistakes**

- Passing XLSX. Convert to CSV first.
- A list of mixed countries with no country codes. Pass `--country` or expect wrong prefixes.

---

## 2. Email Deliverability Preflight

Score one email before it is sent.

```bash
python skills/email-deliverability-preflight/scripts/deliverability_preflight.py \
  --subject "Stock counts after the Leeds opening" \
  --body-file body.txt --domain acme.com --outdir out/email
```

| Flag | Required | Default | Meaning |
|---|---|---|---|
| `--subject` | no | empty | Subject line |
| `--body` | one of | empty | Inline body |
| `--body-file` | one of | empty | Path to a TXT or HTML body |
| `--domain` | yes | — | Sending domain |
| `--dkim-selector` | no | empty | Selector for a live DKIM lookup |
| `--dns` | no | off | Perform live SPF/DMARC/DKIM lookups |
| `--outdir` | no | `out` | Output folder |

**Outputs:** `report.md`, `findings.json`

**Verdicts:** `SEND` at 85+, `FIX FIRST` at 60–84, `DO NOT SEND` below 60.

**What changes the score**

- Trigger words, ALL CAPS, exclamation density, fake `Re:` prefixes
- Link count, link-to-text ratio, shorteners, anchor text hiding a domain
- Image-only email, missing unsubscribe or postal address
- Free-mail sending domain, permissive SPF, missing DMARC

**Live DNS** needs `pip install dnspython`. Without it the auth section is a checklist.

---

## 3. CRM Import Preflight

Map any contact CSV to a supported CRM before you import it.

```bash
python skills/crm-import-preflight/scripts/crm_preflight.py \
  --input contacts.csv --crm hubspot --outdir out/crm
```

| Flag | Required | Default | Meaning |
|---|---|---|---|
| `--input` | yes | — | Contact CSV |
| `--crm` | yes | — | `hubspot`, `salesforce` or `pipedrive` |
| `--outdir` | no | `out` | Output folder |
| `--country` | no | `US` | Default country for phones |
| `--date-order` | no | `mdy` | How to read ambiguous dates: `mdy` or `dmy` |

**Outputs:** `import_ready.csv`, `issues.csv`, `field_map.csv`, `summary.md`

**Required fields by CRM**

| CRM | Required | Alternate key |
|---|---|---|
| HubSpot | Email | Phone |
| Salesforce | LastName, Company | — |
| Pipedrive | Name | Email |

Rows are marked `ready`, `review`, `blocked` or `duplicate` in `_preflight_status`. Blocked rows stay in the file so nothing is silently lost; filter them out before uploading.

---

## 4. ICP Fit Scorer

Rank a list against an ideal customer profile.

```bash
python skills/icp-fit-scorer/scripts/icp_fit_scorer.py \
  --input leads.csv --icp icp.json --outdir out/icp
```

| Flag | Required | Default | Meaning |
|---|---|---|---|
| `--input` | yes | — | Lead CSV |
| `--icp` | yes | — | ICP definition in JSON |
| `--outdir` | no | `out` | Output folder |

**Outputs:** `scored_leads.csv`, `summary.md`

**ICP file**

```json
{
  "name": "Mid-market US SaaS sales leaders",
  "must_have": { "country": ["US", "CA"], "employee_count": [50, 500] },
  "score": {
    "title": { "vp of sales": 30, "head of sales": 25, "sales director": 20 },
    "industry": { "saas": 25, "software": 22 },
    "technology": { "hubspot": 10, "salesforce": 10 },
    "keyword": { "outbound": 10, "pipeline": 6 }
  },
  "exclude": { "title": ["intern", "student"], "industry": ["staffing"] }
}
```

- `must_have` failure caps the score at 35.
- The best match in each group scores; a lead cannot earn two title points.
- `exclude` forces tier D.
- The score is normalized over the criteria present, so a thin list is not punished for a missing column.

---

## 5. Personalization Pack

Group a list into segments before writing copy.

```bash
python skills/personalization-pack/scripts/segment_leads.py \
  --input leads.csv --max-segments 8 --outdir out/personalization
```

| Flag | Required | Default | Meaning |
|---|---|---|---|
| `--input` | yes | — | Lead CSV |
| `--max-segments` | no | `8` | Cap on the number of segments |
| `--outdir` | no | `out` | Output folder |

**Outputs:** `segments.csv`

The script does the segmentation and the data-quality warning. The agent writes the copy, following the rules in `SKILL.md`:

- One first line per segment, under 25 words, grounded in a fact from the CSV.
- Three emails: problem, proof, close-the-loop.
- No invented research, no fake urgency, one CTA.

---

## 6. Inbound Lead Triage

Score, route and brief inbound leads.

```bash
python skills/inbound-lead-triage/scripts/triage.py \
  --input inbound.csv --outdir out/triage
```

| Flag | Required | Default | Meaning |
|---|---|---|---|
| `--input` | yes | — | Inbound CSV or a single-lead JSON file |
| `--outdir` | no | `out` | Output folder |

**Outputs:** `triage.csv`, `priority.md`

**Tiers and SLAs**

| Tier | Queue | Reply within |
|---|---|---|
| hot | `inbound-hot` | 1 hour |
| customer | `account-owner` | 2 hours |
| warm | `inbound-warm` | 4 hours |
| cold | `inbound-nurture` | 24 hours |
| spam | `inbound-spam` | no reply |

Large companies route to `inbound-enterprise` even when the score is not hot. Existing customers are detected from the column or from phrases like "our plan" and "add seats".

---

## 7. Consent and Compliance Preflight

Check a list and campaign against GDPR, CAN-SPAM and CCPA.

```bash
python skills/consent-and-compliance-preflight/scripts/compliance_preflight.py \
  --intake intake.json --outdir out/compliance
```

| Flag | Required | Default | Meaning |
|---|---|---|---|
| `--intake` | yes | — | Intake JSON |
| `--outdir` | no | `out` | Output folder |

**Outputs:** `checklist.md`

**Intake JSON**

```json
{
  "list_source": "purchased",
  "consent_basis": "none",
  "countries": ["US", "DE"],
  "b2b": true,
  "email_type": "cold_outreach",
  "data_collected": ["email", "company", "title"],
  "existing_relationship": false,
  "has_unsubscribe": false,
  "has_postal_address": false,
  "honours_opt_outs": false,
  "retention_months": 24,
  "transfers_outside_eu": true,
  "third_party_vendor": true,
  "sells_data": false,
  "targets_minors": false,
  "special_category_data": false
}
```

Frameworks are applied from the country list: GDPR for the EEA, UK and Switzerland; CAN-SPAM for US recipients; CCPA for California. Output separates blocking gaps, items to confirm and checks already covered.

> Not legal advice. Use it to find gaps before a lawyer has to.

---

## 8. Lead Routing Rules Builder

Turn a roster into routing rules.

```bash
python skills/lead-routing-rules-builder/scripts/routing_builder.py \
  --roster roster.csv --territories "US-East,US-West,EMEA,APAC,LATAM" \
  --outdir out/routing
```

| Flag | Required | Default | Meaning |
|---|---|---|---|
| `--roster` | yes | — | Rep roster CSV |
| `--territories` | no | from roster | Full territory list to check for gaps |
| `--outdir` | no | `out` | Output folder |

**Outputs:** `routing_rules.csv`, `routing_rules.yaml`, `edge_cases.md`, `summary.md`

**Roster columns:** `name`, `email`, `territories`, `segments`, `capacity`, `timezone`, `backup`.

Territories and segments accept `;`, `,`, `/` or `|` as separators. Missing backups are inferred by capacity and marked as inferred.

---

## 9. Discovery Call Prep Brief

Structure a call brief from facts you already have.

```bash
python skills/discovery-call-prep-brief/scripts/prep_brief.py \
  --input call.json --outdir out/discovery
```

| Flag | Required | Default | Meaning |
|---|---|---|---|
| `--input` | yes | — | Call context JSON |
| `--outdir` | no | `out` | Output folder |

**Outputs:** `brief.md`

**Call JSON**

```json
{
  "company": {
    "name": "Acme", "domain": "acme.com", "industry": "Logistics",
    "employees": 220, "description": "Workflow tool for logistics teams",
    "recent_news": ["Opened a Leeds warehouse"]
  },
  "contact": { "name": "Sam Rivera", "title": "VP Sales" },
  "offer": {
    "problem": "stock counts drift between systems",
    "outcome": "fewer stock-outs without more headcount",
    "proof": "a logistics customer cut stock-outs 20% in 90 days"
  },
  "call": { "purpose": "first discovery", "date": "2026-01-14" }
}
```

Unknown fields are printed as `UNKNOWN`, never filled in. Pain hypotheses are labeled as hypotheses.

---

## 10. Outbound Performance Diagnoser

Find the broken stage in a sequence.

```bash
python skills/outbound-performance-diagnoser/scripts/outbound_diagnoser.py \
  --input metrics.csv --outdir out/diagnosis
```

| Flag | Required | Default | Meaning |
|---|---|---|---|
| `--input` | yes | — | Metrics CSV |
| `--outdir` | no | `out` | Output folder |

**Outputs:** `report.md`

**Metrics CSV** — one row per step, or one row for the whole sequence:

```csv
Step,Sent,Delivered,Opened,Replied,Positive Replies,Meetings
Step 1,1200,1140,410,28,11,4
```

Rates are computed from counts. The script walks `delivery → reply → positive → meeting` and reports the first stage below benchmark, because an upstream break caps everything below it. Open rate is only blamed when nothing else fails.

---

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Report written |
| 1 | Unexpected runtime error |
| 2 | Unusable input (missing file, missing columns, bad JSON) |

Exit 2 always prints an `ERROR:` line on stderr naming what to fix.
