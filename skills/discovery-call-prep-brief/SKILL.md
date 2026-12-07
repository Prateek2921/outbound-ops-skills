---
name: discovery-call-prep-brief
description: Build a one-page discovery call brief for a company and contact. Use when the user has a call coming up and wants an account snapshot, pain hypotheses, five sharp questions and the objections they are likely to hear.
version: 1.0.0
summary: Turns a company and a contact into a one-page call brief with an account snapshot, labeled pain hypotheses, five questions and an objection plan.
tags:
  - sales-lead-gen
  - research-analysis
  - business-operations
keywords:
  - discovery call
  - sales prep
  - call brief
  - account research
  - sales questions
  - objection handling
use_cases:
  - Prepare for a first discovery call
  - Build a brief from a LinkedIn profile and company site
  - Give an SDR team a consistent call-prep format
  - Turn scattered research into five questions worth asking
---

# Discovery Call Prep Brief

A one-page brief you can actually read in the two minutes before the call. Facts are separated from hypotheses so you never pitch a guess as research.

## Inputs

A JSON file. Missing keys are fine; the script reports them as unknowns instead of inventing them.

```json
{
  "company": {
    "name": "Acme",
    "domain": "acme.com",
    "industry": "SaaS",
    "employees": 220,
    "description": "Workflow tool for logistics teams",
    "recent_news": ["Opened a Leeds warehouse", "Hired a new VP Ops"]
  },
  "contact": {
    "name": "Sam Rivera",
    "title": "VP Sales",
    "linkedin": "linkedin.com/in/samrivera"
  },
  "offer": {
    "problem": "stock counts drift between systems",
    "outcome": "fewer stock-outs without more headcount",
    "proof": "a logistics customer cut stock-outs 20% in 90 days"
  },
  "call": {"purpose": "first discovery", "date": "2026-01-14"}
}
```

## Process

1. Run the bundled script exactly as shipped:

```bash
python prep_brief.py --input call.json --outdir out
```

2. Read `out/brief.md`.
3. Fill the hypothesis section yourself from the facts, labelling each one. Never present a hypothesis as a fact.
4. If the user gave only a company name and a contact, list what is missing and ask for the few items that change the brief most: industry, size and the reason for the call.

## What the script does

- Builds the account snapshot table, marking every unknown field rather than leaving it blank.
- Infers the contact's likely role in the deal from their title: economic buyer, champion, user, or unknown.
- Picks pain hypotheses relevant to the industry and size band.
- Generates five questions ordered from context to commitment, tailored to seniority.
- Selects the most likely objections for the offer type and drafts the response frame.
- Produces a 30-minute agenda and a pre-call checklist.

## Output

1. **Snapshot** - company, size, industry, contact, role, source of each fact.
2. **Three hypotheses** - what is probably hurting, why now, and what would prove it wrong.
3. **Five questions** - one per slot: context, problem, impact, priority, next step.
4. **Objections** - the three most likely, each with a response frame, not a script.
5. **Agenda** - minute-by-minute for a 30-minute call.
6. **Unknowns** - what to confirm on the call, in priority order.

## Rules

- Separate "Known" from "Hypothesis" visually; never let a guess read as a fact.
- Five questions, not fifteen. Each must earn its place.
- Questions should make the buyer think, not let them answer yes or no.
- Do not write a pitch. The brief is for listening.
- If the contact is a user rather than a buyer, adjust: fewer business-impact questions, more workflow questions, and ask who owns the budget.
- Include one question that could disqualify the deal.

## Limits

No live web research; it only structures what the user provides. Persona and pain inference are heuristics, not facts. Does not record or transcribe calls. Objection frames are starting points, not tested scripts.
