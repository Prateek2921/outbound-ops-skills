# Writing a Skill

A skill is two things: instructions an AI agent can follow, and a script that does the deterministic work. This document describes the format used in this repo.

## Folder layout

```
skills/<skill-name>/
├── SKILL.md              # required
├── scripts/
│   └── <script>.py       # required for this repo
└── examples/
    └── <input>.*         # required for this repo
```

The folder name is lowercase, hyphenated, and matches the `name` in frontmatter.

## Frontmatter

```yaml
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
use_cases:
  - Clean a purchased or scraped lead list before importing it
---
```

| Key | Rule |
|---|---|
| `name` | lowercase, hyphenated, matches the folder |
| `description` | **when to use it**, in the user's words. This is what the agent matches on. |
| `version` | semver-ish, e.g. `1.0.0` |
| `summary` | one sentence, buyer-facing, no jargon |
| `tags` | 2–3 marketplace category slugs |
| `keywords` | search terms a buyer would type |
| `use_cases` | 3–5 concrete situations |

The `description` is the most important line in the file. A description that lists features ("validates emails") will not match a user who says "my list keeps bouncing". Write the trigger.

## Body sections

Every `SKILL.md` in this repo has these sections:

| Section | Purpose |
|---|---|
| Title | Human name, one line |
| Intro | Two sentences: what it does and what it refuses to do |
| `## Inputs` | Exactly what the user must provide |
| `## Process` | The command to run, verbatim |
| `## What the script does` | Behaviour the script guarantees |
| `## Output` | The report structure, numbered |
| `## Rules` | Judgement calls the agent must make consistently |
| `## Limits` | What it cannot do. No exceptions |

### Writing the Process section

Give one command, in a fenced block, with real flags:

```bash
python lead_preflight.py --input leads.csv --outdir out --country US
```

Then say what to do with the result. Do not give ten variations; the agent will pick one and get it wrong.

### Writing the Rules section

Rules are for judgement, not mechanics. Mechanics belong in the script.

Good: "If more than 20% of emails are invalid, say the list is likely scraped and recommend re-sourcing."

Bad: "Emails are lowercased." (the script already does that)

### Writing the Limits section

State:

- what the script does not check
- what input it cannot parse
- where the result is an estimate rather than a fact

A skill that claims too much gets rejected in review and loses buyer trust when it fails.

## The script

### Contract

| Requirement | Detail |
|---|---|
| Python | 3.9+, standard library only |
| Arguments | `argparse`, `--input`, `--outdir` where sensible |
| Success | write at least one file, print the report, exit 0 |
| Bad input | one `ERROR:` line on stderr, exit 2 |
| Data loss | never silent; every excluded row goes to an issues file |
| Paths | `os.path.join`, never hard-coded separators |
| Encoding | read with `utf-8-sig`, write CSV with `utf-8-sig` |

### Skeleton

```python
#!/usr/bin/env python3
"""One line on what this computes. Stdlib only."""
import argparse
import os
import sys


def main():
    parser = argparse.ArgumentParser(description="...")
    parser.add_argument("--input", required=True)
    parser.add_argument("--outdir", default="out")
    args = parser.parse_args()

    if not os.path.isfile(args.input):
        print(f"ERROR: file not found: {args.input}", file=sys.stderr)
        return 2

    os.makedirs(args.outdir, exist_ok=True)
    path = os.path.join(args.outdir, "report.md")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("# Report\n")
    print("# Report")
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

### Output style

- Start with `# Title`
- Then a single bold `**Verdict:**` line
- Then tables or numbered sections, most important first
- End with the output file paths and one next step

Keep the printed text and the written file identical where possible.

## Adding a case to the smoke test

Add a tuple to `CASES` in `tests/smoke_test.py`:

```python
(
    "my-skill",
    "skills/my-skill",
    "scripts/my_skill.py",
    ["--input", "skills/my-skill/examples/input.csv", "--outdir", "{out}"],
    ["report.md"],
    "Verdict",
),
```

The last item is a string that must appear in stdout, so a script that exits 0 but produces nothing fails.

## Checklist before opening a PR

- [ ] `python tests/smoke_test.py` passes
- [ ] `python -m compileall -q skills` is clean
- [ ] Frontmatter has all seven keys and a trigger-style description
- [ ] `## Limits` is honest and specific
- [ ] Example data is fictional (`acme.com`, `example.com`)
- [ ] No new dependencies
- [ ] README table and `docs/USAGE.md` updated
- [ ] `CHANGELOG.md` has an entry under Unreleased
