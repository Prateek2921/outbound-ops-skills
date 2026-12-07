---
name: inbound-lead-triage
description: Score and route inbound leads from a form submission or email, then draft the first response. Use when the user wants to know which inbound leads to answer first, where to send each one, and what the first reply should say.
version: 1.0.0
summary: Scores each inbound lead, routes it to the right queue with an SLA, and gives you the context to write the first response in minutes.
tags:
  - sales-lead-gen
  - business-operations
  - workflow-automation
keywords:
  - inbound leads
  - lead triage
  - lead scoring
  - first response
  - lead routing
  - sla
use_cases:
  - Triage a day of inbound form submissions
  - Decide who answers a demo request first
  - Route leads by size and intent
  - Draft a first response that matches the lead's intent
---

# Inbound Lead Triage

Inbound leads go cold in minutes. This scores each one, routes it, sets the response deadline, and hands you the context for the first reply.

## Inputs

- A CSV of form submissions or a single lead as JSON.
- Useful columns: email, name, company, title, employees, country, source, message, budget, timeline, existing_customer.

If the user has an email instead of a CSV, extract the fields into a small CSV first and show them what you captured.

## Process

1. Score and route:

```bash
python triage.py --input inbound.csv --outdir out
```

2. Read `out/triage.csv` sorted by score.
3. For each hot or warm lead, write a first response using only the context in the row. Do not claim facts that are not there.

## Scoring

| Signal | Points |
| --- | --- |
| Executive, founder or owner | 30 |
| VP | 25 |
| Director or head of | 20 |
| Manager | 12 |
| Individual contributor | 5 |
| Company size 50-500 | 25 |
| 500-2,000 | 20 |
| 2,000+ | 15 |
| Under 50 | 10 |
| Demo, pricing, quote or "evaluating" in the message | up to 20 |
| Source: demo request | 20 |
| Source: pricing page | 15 |
| Source: contact form | 10 |
| Source: content download or newsletter | 5 |
| Stated timeline within 30 days | 10 |
| Stated budget | 10 |

Negative flags override the score:
- student, job seeker, recruiter, vendor or agency pitch, competitor, obvious spam, test submission.
- An existing customer is routed to the account owner, not the new-business queue.

Tiers: **hot** 70+, **warm** 45-69, **cold** below 45, **spam** on any negative flag.

## Routing and SLA

| Tier | Queue | First response |
| --- | --- | --- |
| hot | `inbound-hot` | 1 hour |
| warm | `inbound-warm` | 4 hours |
| cold | `inbound-nurture` | 24 hours |
| spam | `inbound-spam` | no reply |
| existing customer | `account-owner` | 2 hours |

Size overrides the queue: 2,000+ employees or 1,000+ with a hot score goes to `inbound-enterprise`.

## Output

1. **Summary** - hot, warm, cold, spam counts and how many are past SLA.
2. **Priority list** - top 10 with score, tier, queue and deadline.
3. **Per-lead brief** - for each hot/warm lead: who they are, what they asked, the likely intent, the one thing to confirm, and a suggested first line.
4. **Files** - `triage.csv` with score, tier, queue, sla_hours, due_by and reasons.

## Writing the first response

- Answer the question they actually asked first.
- Reference their words, not a template greeting.
- One next step with two concrete times, or a calendar link if they asked for a demo.
- Under 120 words. No deck attached on the first reply.
- If the lead is cold, do not pretend urgency; offer a useful resource instead.

## Rules

- Never invent budget, timeline or company size; mark unknowns as unknown and lower confidence.
- A lead with a negative flag does not get a sales reply, even if the score is high.
- Do not route an existing customer to new business.
- If the message contains a security or legal issue, escalate instead of selling.
- Say when the score is based on thin data.

## Limits

Rules only, no enrichment or web research. Cannot verify that an email is real. Scoring weights are general B2B defaults, not tuned to your history. Does not send the reply or push to the CRM.
