---
name: email-deliverability-preflight
description: Score an outbound email before it is sent and catch the things that send it to spam. Use when the user has subject line and body copy plus a sending domain and wants a spam-risk score, link and text balance, trigger-word findings, and an SPF/DKIM/DMARC checklist.
version: 1.0.0
summary: Scores cold email copy for spam risk, flags trigger words and bad link balance, and returns a sending-domain authentication checklist.
tags:
  - marketing-seo
  - sales-lead-gen
  - writing-content
keywords:
  - email deliverability
  - spam score
  - cold email
  - spf dkim dmarc
  - inbox placement
  - email preflight
use_cases:
  - Check a cold email before sending it to a list
  - Find spam trigger words and unbalanced links in a sequence
  - Audit SPF, DKIM and DMARC setup for a sending domain
  - Compare two versions of an email for deliverability risk
---

# Email Deliverability Preflight

Score a single outbound email on the things that decide inbox placement: copy triggers, link balance, formatting and domain authentication. Deterministic, no third-party service.

## Inputs

- Subject line.
- Body: plain text or HTML.
- Sending domain, for example `mail.acme.com`.

If the user gives a whole sequence, run the script once per email and compare. If they give only copy with no domain, still score the copy and mark authentication as "not checked".

## Process

1. Save the body to a temporary file if it is long, then run the bundled script exactly as shipped:

```bash
python deliverability_preflight.py --subject "Quick question about Q3" --body-file body.txt --domain acme.com --outdir out
```

2. Add `--dns` only when the user wants live SPF/DMARC lookups and the environment allows network access.
3. Read `out/report.md` and give the user the verdict, score, and the fixes that matter most.

## What it checks

**Subject line**
- Length (mobile truncation above ~45 characters, hard risk above 70).
- ALL CAPS words, repeated punctuation, excess emoji, fake `Re:`/`Fwd:` prefixes.
- Trigger words and phrases.

**Body copy**
- High-risk phrases ("act now", "guarantee", "risk-free", "limited time", "100% free", "no obligation", "click below", "buy now", "urgent").
- Medium-risk phrases ("free", "deal", "offer", "amazing", "incredible", "opportunity", "solution", "congratulations").
- ALL-CAPS words and exclamation density.
- Link count, anchor text, naked URLs, shorteners, and link-to-text ratio. More than one link per ~120 words is flagged.
- Image-to-text ratio for HTML (image-only emails are a classic spam signal).
- Missing unsubscribe link, missing physical mailing address (CAN-SPAM), missing plain-text alternative.
- Link text that hides an unrelated destination domain.
- Reading ease, so the user knows if the copy reads like a robot or a wall.

**Authentication**
- SPF record present and not overly permissive (`+all`, `?all`).
- DMARC record present, with policy.
- DKIM: needs a selector, so the script asks for `--dkim-selector`; otherwise it returns the exact records to check.
- With `--dns`, the script queries TXT records directly when `dnspython` is installed.

## Output

1. **Verdict** — `SEND`, `FIX FIRST` or `DO NOT SEND`, with the score out of 100.
2. **Score breakdown** — copy, formatting, links, compliance.
3. **Findings** — severity, what was found, and the exact replacement or fix.
4. **Auth checklist** — each record with pass, fail or "check manually", and the expected value.
5. **One rewrite note** — the single change with the biggest expected impact.

## Rules

- Never claim the email will land in the inbox. Say it removes known risk factors.
- Quote the exact offending text so the fix is obvious.
- Do not rewrite the user's whole email unless they ask; this is a preflight, not a ghostwriter.
- If the domain looks like a free mailbox provider (gmail.com, outlook.com), warn that cold outreach from it will be throttled regardless of the score.
- Treat a missing unsubscribe link or mailing address as a compliance failure, not a style issue.

## Limits

No live inbox placement test and no seed-list sending. Spam filter behavior differs by provider, so treat the score as relative risk. Live DNS checks need network access and `dnspython`; without them the auth section is a checklist. Does not read attachments.
