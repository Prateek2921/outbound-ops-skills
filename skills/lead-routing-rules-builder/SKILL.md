---
name: lead-routing-rules-builder
description: Turn a team roster and territory list into a working lead routing table with owners, backups, round-robin order and edge cases. Use when the user needs to assign inbound leads to reps by region, segment or size, or wants to fix overlapping territories.
version: 1.0.0
summary: Builds a lead routing table from your roster and territories, assigns owners and backups, and lists the edge cases that break routing.
tags:
  - business-operations
  - sales-lead-gen
  - workflow-automation
keywords:
  - lead routing
  - territory assignment
  - round robin
  - sales ops
  - lead distribution
  - ownership rules
use_cases:
  - Assign inbound leads to the right rep
  - Split territories between two sales teams
  - Document routing rules before automating them in a CRM
  - Find gaps and overlaps in a territory plan
---

# Lead Routing Rules Builder

Turn a roster and a territory list into a routing table you can implement in HubSpot, Salesforce, Pipedrive or a workflow tool.

## Inputs

1. A roster CSV with columns (names matched loosely): `name`, `email`, `territories` (semicolon or comma separated), `segments` (optional), `capacity` (optional, leads per week), `timezone` (optional), `backup` (optional).
2. Optionally, the full territory list as `--territories "US-East,US-West,EMEA,APAC"`. Without it, the script uses the territories found in the roster.

Example roster:

```csv
name,email,territories,segments,capacity,timezone
Ana Silva,ana@acme.com,US-East;US-West,Enterprise,40,America/New_York
Ben Okafor,ben@acme.com,EMEA,Enterprise;Mid-Market,35,Europe/London
Chen Wu,chen@acme.com,APAC,Mid-Market,30,Asia/Singapore
```

## Process

1. Run the bundled script exactly as shipped:

```bash
python routing_builder.py --roster roster.csv --territories "US-East,US-West,EMEA,APAC" --outdir out
```

2. Read `out/summary.md`, then `out/routing_rules.csv` and `out/edge_cases.md`.
3. Present conflicts and gaps before the assignment table.

## What the script does

- Builds one rule per territory (and per segment when segments are given), with a primary owner, a backup and a priority number.
- Splits shared territories into capacity-weighted round-robin pools and records the rotation order.
- Detects **overlaps** where two reps claim the same territory and segment, and assigns the lower-capacity rep as backup.
- Detects **gaps** where a territory in the list has no owner.
- Detects **overload** where a rep's total territories exceed their stated capacity share.
- Checks timezone coverage for each territory.
- Writes the edge cases that routing tools get wrong, with the rule to use for each.

## Output

1. **Verdict** - whether the routing plan is complete, has gaps, or has conflicts.
2. **Ownership table** - territory, segment, primary, backup, rotation.
3. **Conflicts** - overlaps and the suggested resolution.
4. **Gaps** - territories with no owner and the fallback to use.
5. **Edge cases** - unknown territory, lead with no company, rep at capacity, rep on leave, duplicate lead, reassignment.
6. **Files** - `routing_rules.csv`, `routing_rules.yaml`, `edge_cases.md`, `summary.md`.

## Rules

- Never invent a rep or a territory. Anything missing is reported as a gap.
- A backup is mandatory for every rule; if the roster has none, use the next rep by capacity and say it was inferred.
- Round-robin must be deterministic: sort by name so the same input always gives the same order.
- Capacity is leads per week; if it is missing, treat all reps as equal and say so.
- Do not silently drop a rep with no territory; list them as unassigned capacity.
- Timezone is advisory: warn, do not block.

## Limits

Produces rules, not a live integration. Does not connect to a CRM or push assignments. Territory matching is exact text, not geographic lookup, so "US-East" and "East US" are different unless the roster uses the same string. No load balancing over time.
