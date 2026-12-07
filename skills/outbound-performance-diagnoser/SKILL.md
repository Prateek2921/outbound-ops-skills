---
name: outbound-performance-diagnoser
description: Diagnose an outbound sequence from its metrics. Use when the user has a CSV of sent, delivered, opened, replied and meeting numbers and wants to know which stage is broken, the likely cause, and the next test to run.
version: 1.0.0
summary: Reads sequence metrics, finds the stage that is actually broken, explains the likely cause, and prescribes the next test with a target number.
tags:
  - sales-lead-gen
  - marketing-seo
  - research-analysis
keywords:
  - outbound metrics
  - cold email analytics
  - reply rate
  - open rate
  - funnel diagnosis
  - sequence performance
use_cases:
  - Work out why a cold sequence is not booking meetings
  - Compare steps in a sequence to find the drop-off
  - Turn a monthly outbound report into a next action
  - Set realistic targets for reply and meeting rates
---

# Outbound Performance Diagnoser

Most outbound reports show rates. This one finds the one stage that is actually costing meetings, says why, and gives the next test.

## Inputs

A metrics CSV, one row per sequence step or one row for the whole sequence. Recognised columns (names are matched loosely):

`sent`, `delivered`, `opened`, `clicked`, `replied`, `positive_replies`, `meetings`, plus an optional `step` or `name`.

If the user pastes numbers instead, build a small CSV first with one row per step.

## Process

1. Run the bundled script exactly as shipped:

```bash
python outbound_diagnoser.py --input metrics.csv --outdir out
```

2. Read `out/report.md`.
3. If the script exits with code 2, required columns are missing; say which and ask for them.

## What the script does

- Computes every rate from raw counts, never trusts a rate column.
- Compares each stage with cold-outbound benchmarks:
  - delivery: 95%+
  - open: 40-60% (treated as a weak signal, not proof)
  - reply: 3-8% of delivered
  - positive reply: at least 40% of replies
  - meeting: 1-2% of delivered
- Scores each stage by how far it falls below the bottom of its benchmark, weighted by how much it constrains meetings.
- Picks the single bottleneck and names the constraint chain: a low open rate cannot be fixed by rewriting the offer if delivery is also failing.
- Matches the bottleneck to likely causes and the next test.

## Output

1. **Verdict** - the bottleneck stage and what it is costing, in meetings per 1,000 sends.
2. **Funnel table** - stage, count, rate, benchmark, gap.
3. **Bottleneck** - the stage, the likely causes ranked, and the evidence for each.
4. **Next test** - one change, the metric it should move, and the target.
5. **Do not test yet** - changes that would be wasted until the bottleneck is fixed.
6. **Files** - `report.md`.

## Rules

- Never diagnose from open rate alone; Apple and privacy proxies inflate opens. Treat opens as directional.
- If delivery is below 95%, that is the bottleneck no matter what the reply rate says.
- If replies are healthy but meetings are low, the problem is the CTA or calendar, not the copy.
- Give one next test, not a list of ten.
- Quote the actual numbers in the diagnosis.
- If the data has fewer than 200 sends, say the sample is too small to diagnose and what to collect.

## Limits

No access to the sending tool, so it works only on the numbers provided. Benchmarks are general cold-outbound ranges, not industry-specific. Cannot attribute results to individual copy changes without a split-test column.
