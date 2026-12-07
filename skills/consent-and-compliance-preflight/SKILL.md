---
name: consent-and-compliance-preflight
description: Check an outbound list and email against GDPR, CAN-SPAM and CCPA before you send. Use when the user asks whether their lead list or cold email is compliant, or wants a gap checklist for consent, opt-out, disclosure and data handling.
version: 1.0.0
summary: Turns your list source, consent basis and email setup into a GDPR, CAN-SPAM and CCPA gap checklist with a fix for every failing item.
tags:
  - legal-compliance
  - sales-lead-gen
  - business-operations
keywords:
  - gdpr
  - can-spam
  - ccpa
  - cold email compliance
  - consent
  - opt out
  - lead list compliance
use_cases:
  - Check a purchased list before sending to it
  - Review a cold email footer for CAN-SPAM
  - Find GDPR gaps before emailing EU contacts
  - Document a compliance checklist for a client
---

# Consent and Compliance Preflight

A structured gap checklist for outbound email under GDPR, CAN-SPAM and CCPA. It is a checklist, not legal advice, and says so in the output.

## Inputs

An intake file in JSON. If the user describes their setup in prose, build this file and show it to them before running:

```json
{
  "list_source": "purchased",
  "consent_basis": "none",
  "countries": ["US", "DE"],
  "b2b": true,
  "email_type": "cold_outreach",
  "data_collected": ["email", "company", "title"],
  "existing_relationship": false,
  "has_unsubscribe": true,
  "has_postal_address": false,
  "honours_opt_outs": true,
  "retention_months": 24,
  "transfers_outside_eu": true,
  "third_party_vendor": true,
  "sells_data": false,
  "targets_minors": false,
  "special_category_data": false
}
```

Allowed values:
- `list_source`: `purchased`, `scraped`, `inbound`, `referral`, `event`, `partner`, `public_directory`.
- `consent_basis`: `opt_in`, `opt_out`, `legitimate_interest`, `contract`, `none`, `unknown`.
- `email_type`: `cold_outreach`, `newsletter`, `transactional`, `marketing`.

## Process

1. Run the bundled script exactly as shipped:

```bash
python compliance_preflight.py --intake intake.json --outdir out
```

2. Read `out/checklist.md`.
3. Present the failures first, then the warnings, then what is already fine.

## What the script checks

**GDPR / UK GDPR** (applies when any country is in the EEA, UK or Switzerland)
- Lawful basis recorded; cold B2B outreach needs legitimate interest with a documented assessment.
- Source and date of the data are known and recordable.
- Opt-out is present in every message and honoured without conditions.
- Data minimisation: only fields needed for the purpose.
- Retention period defined and short.
- Transfers outside the EEA covered by a safeguard.
- Special-category and minors' data are not used for outreach.
- Processor agreements exist with vendors.

**CAN-SPAM** (applies to US recipients)
- No false or misleading subject line.
- Physical postal address in every message.
- Clear opt-out mechanism.
- Opt-outs honoured within 10 business days.
- No purchased lists from known harvesters or automated address generation.

**CCPA / CPRA** (applies to California residents)
- Notice at collection, or a documented exemption for B2B contact data.
- Opt-out of sale or sharing available where applicable.
- Source and purpose disclosed on request.
- Vendor contracts include the required terms.

## Output

1. **Verdict** - `CLEAR TO SEND`, `FIX BEFORE SENDING` or `DO NOT SEND`, and which framework drives it.
2. **Blocking gaps** - each with the framework, the rule, and the exact fix.
3. **Warnings** - items that depend on facts the user must confirm.
4. **Passing checks** - so the user knows what is already covered.
5. **Record-keeping** - what to save as evidence of the check.

## Rules

- Never call the result "compliant". Say "no blocking gaps found in the items checked" or "gaps remain".
- State clearly at the top and bottom that this is an operational checklist, not legal advice, and that a lawyer should review high-risk sends.
- Do not assume a country: if the list is global, apply all three frameworks and say so.
- Treat a purchased list with no recorded source as a blocking gap.
- Treat a missing postal address for US recipients as blocking.

## Limits

Does not read contracts, privacy policies or DPAs. Does not know local interpretations, regulator guidance changes, or member-state variations. Cannot verify where data actually came from. A clean checklist is not a legal opinion.
