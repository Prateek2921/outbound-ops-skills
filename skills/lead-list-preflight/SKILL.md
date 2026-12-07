---
name: lead-list-preflight
description: Clean, normalize and de-duplicate a lead list before it reaches your CRM or sequencer. Use when the user has a CSV of leads, contacts or prospects and wants bad emails and phones flagged, duplicates removed, names and companies tidied, and a plain summary of what is safe to upload.
version: 1.0.0
summary: Turns a messy lead CSV into a clean, de-duplicated file with invalid emails and phones flagged and a summary of what is safe to upload.
tags:
  - sales-lead-gen
  - business-operations
  - data-databases
keywords:
  - lead list
  - clean csv
  - dedupe leads
  - email validation
  - phone normalization
  - crm import
  - list hygiene
use_cases:
  - Clean a purchased or scraped lead list before importing it
  - Find duplicates and invalid emails in a CSV of contacts
  - Normalize phone numbers to one international format
  - Produce an upload-ready file plus an exceptions list
---

# Lead List Preflight

Take a raw lead CSV and return three things: an upload-ready file, a list of exceptions with reasons, and a short summary. Everything is deterministic and runs locally.

## Inputs

A CSV file of leads. Column names do not need to match anything — the script detects common variants of email, phone, first name, last name, company, domain, job title and LinkedIn URL. If the user pastes rows instead of a file, save them to a temporary CSV first.

Ask for the default country only if phone numbers have no country code and the list mixes countries. Otherwise infer it from any leading `+`.

## Process

1. Run the bundled script exactly as shipped, from a temporary file:

```bash
python lead_preflight.py --input leads.csv --outdir out --country US
```

2. Read `out/summary.md` and `out/issues.csv`.
3. If the script exits with code 2, the file is not usable as a lead list: show the error and stop.

## What the script does

- **Email**: trims, lowercases, extracts the address from `Name <addr>` wrappers, removes `mailto:`, validates syntax, flags role accounts (info@, sales@), disposable domains, common typo domains (gmial.com, gmail.con) and addresses with no valid TLD.
- **Phone**: strips formatting, removes extensions, converts `00` prefixes, applies the default country, and produces E.164 (`+14155550123`). Flags lengths that cannot be real and numbers that are all one digit or sequential.
- **Names and companies**: trims, collapses whitespace, title-cases names that are ALL CAPS or all lower, removes stray emoji and bracketed notes.
- **Domain**: derives the company domain from the email when no domain column exists, and strips `www.` and protocol.
- **Duplicates**: exact email first, then exact phone, then same normalized name + company. The first row wins; later rows are reported as duplicates.
- **Combine-and-split names** when a single `name` column is present.

## Output

1. **Verdict** — the share of rows that are safe to upload, in one sentence.
2. **Counts** — total rows, unique leads, invalid emails, invalid phones, duplicates, missing required fields.
3. **Top issues** — the most common problems with example values.
4. **Files** — paths to the clean CSV, the issues CSV and the summary.
5. **Next step** — what to fix before importing, in priority order.

## Rules

- Never silently drop a row. Every excluded row appears in `issues.csv` with a reason.
- An email that fails syntax is still kept in the issues file with its original value so the user can fix it.
- Role accounts are flagged, not deleted; some businesses legitimately want them.
- Do not invent missing phone numbers or domains.
- If more than 20% of emails are invalid, say the list is likely scraped or stale and recommend re-sourcing before upload.

## Limits

No SMTP or DNS lookups, so it cannot prove a mailbox exists — it checks syntax, domains and known-bad patterns only. Does not parse XLSX; convert to CSV first. Deduplication is exact after normalization, not fuzzy matching on names.
