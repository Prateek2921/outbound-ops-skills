---
name: crm-import-preflight
description: Prepare any contact CSV for HubSpot, Salesforce or Pipedrive. Use when the user wants to import leads or contacts and needs a field map, missing required fields found, duplicates flagged, and dates and phone numbers fixed before the upload.
version: 1.0.0
summary: Maps any CSV to HubSpot, Salesforce or Pipedrive fields, flags duplicates and missing required values, and fixes dates, phones and emails before import.
tags:
  - business-operations
  - sales-lead-gen
  - data-databases
keywords:
  - crm import
  - hubspot import
  - salesforce import
  - pipedrive import
  - field mapping
  - csv cleanup
  - data migration
use_cases:
  - Map a messy CSV to HubSpot contact properties
  - Check a Salesforce lead import for missing LastName or Company
  - Find duplicates before importing into Pipedrive
  - Normalize dates and phone numbers for a CRM upload
---

# CRM Import Preflight

Turn an arbitrary contact CSV into a CRM-ready file for HubSpot, Salesforce or Pipedrive, with a field map and an exception list.

## Inputs

- A CSV file.
- The target CRM: `hubspot`, `salesforce` or `pipedrive`.
- Optional: whether the Salesforce import is Contacts or Leads (default Leads).

If the CRM is unknown, ask before running; the required fields differ.

## Process

1. Run the bundled script exactly as shipped, from a temporary file:

```bash
python crm_preflight.py --input leads.csv --crm hubspot --outdir out
```

2. Read `out/summary.md` first, then `out/field_map.csv` and `out/issues.csv`.
3. Report the blocked rows first, then the warnings, then the ready count.

## What the script does

- **Field mapping**: matches each source column to a target CRM field using exact synonyms plus fuzzy similarity. Every mapping carries a confidence score and a note when it is a guess.
- **Required fields**: per CRM, checks the fields the import will reject the row for.
  - HubSpot: email (phone accepted as the alternate key), and warns when both are missing.
  - Salesforce Leads: LastName and Company.
  - Salesforce Contacts: LastName.
  - Pipedrive: name (built from first + last if needed).
- **Dates**: parses common formats (ISO, US, EU, `12 Jan 2026`, Excel serial numbers) and emits `YYYY-MM-DD`. Ambiguous dates such as `03/04/2026` are flagged rather than guessed.
- **Phones**: normalizes to E.164 with the same checks as the lead preflight.
- **Emails**: trims, lowercases and flags invalid or role addresses.
- **Duplicates**: exact email, then phone, then name + company within the file. Also detects duplicates that already differ only by case or whitespace.
- **Output columns**: renamed to the CRM's API field names so the file can be imported directly or fed to an API.

## Output

1. **Verdict** — how many rows are ready, blocked or warn-only.
2. **Field map** — source column → CRM field, with confidence.
3. **Blocked rows** — missing required fields, with the exact column that must be filled.
4. **Warnings** — duplicates, ambiguous dates, invalid phones, invalid emails.
5. **Files** — `import_ready.csv`, `issues.csv`, `field_map.csv`, `summary.md`.

## Rules

- Never invent a required value. A missing LastName stays missing and the row is blocked.
- A low-confidence mapping is shown as a guess with the reason; do not present it as certain.
- Salesforce requires LastName even when a full name exists; split it and say you did.
- Keep the original row number in every output so the user can find the source row.
- Warn that HubSpot, Salesforce and Pipedrive enforce their own validation on import; this catches the common causes, not every one.

## Limits

Does not connect to the CRM or upload anything. Does not run the CRM's own validation rules, workflows or required custom properties. Ambiguous day/month dates are flagged, not resolved. No XLSX parsing; convert to CSV first.
