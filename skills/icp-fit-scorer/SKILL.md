---
name: icp-fit-scorer
description: Score a list of leads against an ideal customer profile and rank them into tiers with reasons. Use when the user has a lead CSV and a description of their best-fit customer, and wants to know which accounts to work first, or why a lead does or does not fit.
version: 1.0.0
summary: Scores every lead in a CSV against your ideal customer profile, sorts them into A-D tiers, and explains the points each one earned or lost.
tags:
  - sales-lead-gen
  - business-operations
  - research-analysis
keywords:
  - icp
  - ideal customer profile
  - lead scoring
  - account tiering
  - fit score
  - prioritization
use_cases:
  - Rank a bought list before working it
  - Check which inbound leads match the ICP
  - Explain why an account is or is not a fit
  - Split a list into A, B and C tiers for different sequences
---

# ICP Fit Scorer

Turn a vague "is this a good lead?" into a repeatable score with a reason for every point.

## Inputs

1. A lead CSV. Columns for title, industry, employee count, country and technology are detected from common names.
2. An ICP file in JSON. If the user describes the ICP in prose, convert it into this shape first and show them the file you built:

```json
{
  "name": "Mid-market US SaaS sales leaders",
  "must_have": {
    "country": ["US", "CA"],
    "employee_count": [50, 500]
  },
  "score": {
    "title": {"vp of sales": 30, "head of sales": 25, "sales director": 20, "sales manager": 12},
    "industry": {"saas": 25, "software": 22, "information technology": 15},
    "technology": {"hubspot": 10, "salesforce": 10, "outreach": 8},
    "keyword": {"outbound": 10, "pipeline": 6, "quota": 4}
  },
  "exclude": {
    "title": ["intern", "student", "assistant"],
    "industry": ["staffing", "recruiting"]
  }
}
```

Rules for the spec:
- `must_have` fails cap the score at 35.
- `score` entries are worth their listed points when the lead's value contains the key (case-insensitive).
- `exclude` matches force tier D.
- Only the best match in each group scores; a lead cannot collect two title points.

## Process

1. Run the bundled script exactly as shipped:

```bash
python icp_fit_scorer.py --input leads.csv --icp icp.json --outdir out
```

2. Read `out/summary.md`, then the top and bottom of `out/scored_leads.csv`.
3. If the script exits with code 2, the ICP file or the CSV is unusable; show the error and fix it with the user.

## What the script does

- Detects the scoring columns by header name, including employee count and SIC/NAICS-style industry text.
- Normalizes values (lowercase, strips punctuation) before matching.
- Applies must-have filters first, then weighted points, then exclusions.
- Produces a 0-100 score normalized against the maximum points available for the criteria the file actually contains, so a thin list is not punished for a missing column.
- Writes a per-criterion reason for every point earned and every cap applied.

## Output

1. **Verdict** - how much of the list is A or B tier in one sentence.
2. **Tier counts** - A, B, C, D and the score band for each.
3. **Top 10 accounts** - company, score, tier and the strongest reason.
4. **Biggest gaps** - the most common missing must-have or lost points.
5. **Files** - `scored_leads.csv` (sorted best first) and `summary.md`.

## Scoring bands

| Tier | Score | Meaning |
| --- | --- | --- |
| A | 80-100 | Work now, personalized |
| B | 60-79 | Work after A, standard sequence |
| C | 40-59 | Nurture or lower-touch |
| D | below 40 | Drop or re-qualify |

## Rules

- Never change the ICP silently. If a criterion cannot be evaluated because the column is missing, say so and lower confidence.
- Show the exact matched value, not just "title matched".
- A must-have failure is a cap, not an exclusion; the user may still want the lead.
- Do not invent employee counts, industries or technologies.
- If more than half the list lands in D, say the list or the ICP is wrong before recommending more outreach.

## Limits

Text matching only, so it depends on clean industry and technology values. Does not enrich companies or look anything up online. Employee ranges must be numeric in the CSV. Weights are yours to set; the score is only as good as the ICP file.
