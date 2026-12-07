---
name: personalization-pack
description: Turn a lead CSV and an offer into segment-level first lines and a three-email sequence. Use when the user wants personalized cold email at scale without writing to each lead, or wants a sequence built around segments instead of one generic template.
version: 1.0.0
summary: Groups your lead list into segments, then writes a researched first line per segment and a full three-email sequence that still reads personal.
tags:
  - sales-lead-gen
  - writing-content
  - marketing-seo
keywords:
  - cold email
  - personalization
  - email sequence
  - first line
  - outbound copy
  - segment
use_cases:
  - Write a 3-email cold sequence for a segmented list
  - Create first lines at segment level instead of per lead
  - Turn an offer into outreach that does not sound templated
  - Give an SDR team copy they can run without rewriting
---

# Personalization Pack

Segment first, write second. One good first line per segment beats a fake "I noticed your company..." per lead.

## Inputs

- A lead CSV. Useful columns: company, title, industry, employees, city, technologies, and any custom notes. The script groups on whatever is present.
- The offer: what is sold, to whom, the outcome, the proof, and the ask.

If the offer is vague ("we help companies grow"), stop and ask for: the problem it solves, who feels it, and one concrete result.

## Process

1. Group the list:

```bash
python segment_leads.py --input leads.csv --max-segments 8 --outdir out
```

2. Read `out/segments.csv`. If a segment has fewer than 5 leads, merge it into the nearest larger segment and say so.
3. Write one personalization line per segment, following the rules below.
4. Write a three-email sequence per segment: Email 1 (problem), Email 2 (proof), Email 3 (close the loop).

## Writing rules

**First lines**
- One sentence, under 25 words, tied to something true about the segment, not the individual.
- Use only facts present in the data: industry, size, region, tech stack, role. Never invent news, funding or a hire.
- No "I hope this finds you well", "I noticed", "I came across", or compliments.
- Lead with the problem the segment likely has, not with your company.
- If the data has nothing specific for a segment, say so and write a role-based line instead of faking research.

**Sequence**
- Email 1: problem + one proof point + a small ask. Under 90 words.
- Email 2: a different angle, one concrete example or number, and the same ask. Under 70 words.
- Email 3: short close-the-loop note, no guilt, clear opt-out. Under 50 words.
- One CTA per email. Never two links.
- No fake urgency, no "bumping this to the top", no "just following up".
- Subject lines under 45 characters, sentence case, no emoji.

## Output

1. **Segments** - each segment, its size, and the shared facts that justify the line.
2. **First lines** - one per segment, with the data point it rests on.
3. **Sequence** - three emails per segment, ready to paste into a sequencer.
4. **Merge fields** - the exact variables to use (`{{first_name}}`, `{{company}}`), and which are safe to leave blank.
5. **Quality check** - flag any line that would still make sense for a different segment; that is the test for real personalization.

## Rules

- Never write a line that claims research you did not do.
- Segment-level personalization must be visibly different across segments, not the same sentence with a swapped industry word.
- Keep claims to what the user told you; do not invent customer names or numbers.
- If the list has fewer than 3 usable data points per lead, say the pack will be closer to generic outreach and set expectations.

## Limits

No enrichment and no web research; it works only from the CSV and the offer the user provides. Writes copy, not send infrastructure. Sequence performance depends on list quality and offer, not on the copy alone.
