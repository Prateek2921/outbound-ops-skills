#!/usr/bin/env python3
"""Smoke test: run every skill against its bundled example.

Stdlib only, Python 3.9+.

    python tests/smoke_test.py            # run everything
    python tests/smoke_test.py --verbose  # print each command

Exit code 0 when all checks pass, 1 otherwise.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# name, skill dir, script, args (relative to repo root; {out} is the temp dir),
# expected output files, a string the report must contain
CASES = [
    (
        "lead-list-preflight",
        "skills/lead-list-preflight",
        "scripts/lead_preflight.py",
        ["--input", "skills/lead-list-preflight/examples/sample_leads.csv", "--outdir", "{out}"],
        ["leads_clean.csv", "issues.csv", "summary.md"],
        "Verdict",
    ),
    (
        "email-deliverability-preflight",
        "skills/email-deliverability-preflight",
        "scripts/deliverability_preflight.py",
        [
            "--subject", "Stock counts after the Leeds opening",
            "--body-file", "skills/email-deliverability-preflight/examples/body2.txt",
            "--domain", "acme.com",
            "--outdir", "{out}",
        ],
        ["report.md", "findings.json"],
        "Verdict",
    ),
    (
        "email-deliverability-preflight (spam sample)",
        "skills/email-deliverability-preflight",
        "scripts/deliverability_preflight.py",
        [
            "--subject", "URGENT!! Limited time offer",
            "--body-file", "skills/email-deliverability-preflight/examples/body.txt",
            "--domain", "acme.com",
            "--outdir", "{out}",
        ],
        ["report.md"],
        "DO NOT SEND",
    ),
    (
        "crm-import-preflight",
        "skills/crm-import-preflight",
        "scripts/crm_preflight.py",
        [
            "--input", "skills/crm-import-preflight/examples/sample_crm.csv",
            "--crm", "salesforce",
            "--outdir", "{out}",
        ],
        ["import_ready.csv", "issues.csv", "field_map.csv", "summary.md"],
        "Verdict",
    ),
    (
        "icp-fit-scorer",
        "skills/icp-fit-scorer",
        "scripts/icp_fit_scorer.py",
        [
            "--input", "skills/icp-fit-scorer/examples/sample_leads.csv",
            "--icp", "skills/icp-fit-scorer/examples/sample_icp.json",
            "--outdir", "{out}",
        ],
        ["scored_leads.csv", "summary.md"],
        "Tier",
    ),
    (
        "personalization-pack",
        "skills/personalization-pack",
        "scripts/segment_leads.py",
        ["--input", "skills/personalization-pack/examples/leads.csv", "--outdir", "{out}"],
        ["segments.csv"],
        "Segment",
    ),
    (
        "inbound-lead-triage",
        "skills/inbound-lead-triage",
        "scripts/triage.py",
        ["--input", "skills/inbound-lead-triage/examples/inbound.csv", "--outdir", "{out}"],
        ["triage.csv", "priority.md"],
        "Tier",
    ),
    (
        "consent-and-compliance-preflight",
        "skills/consent-and-compliance-preflight",
        "scripts/compliance_preflight.py",
        ["--intake", "skills/consent-and-compliance-preflight/examples/intake.json", "--outdir", "{out}"],
        ["checklist.md"],
        "Verdict",
    ),
    (
        "lead-routing-rules-builder",
        "skills/lead-routing-rules-builder",
        "scripts/routing_builder.py",
        [
            "--roster", "skills/lead-routing-rules-builder/examples/roster.csv",
            "--territories", "US-East,US-West,EMEA,APAC,LATAM",
            "--outdir", "{out}",
        ],
        ["routing_rules.csv", "routing_rules.yaml", "edge_cases.md", "summary.md"],
        "Ownership",
    ),
    (
        "discovery-call-prep-brief",
        "skills/discovery-call-prep-brief",
        "scripts/prep_brief.py",
        ["--input", "skills/discovery-call-prep-brief/examples/call.json", "--outdir", "{out}"],
        ["brief.md"],
        "Hypotheses",
    ),
    (
        "outbound-performance-diagnoser",
        "skills/outbound-performance-diagnoser",
        "scripts/outbound_diagnoser.py",
        ["--input", "skills/outbound-performance-diagnoser/examples/sample_metrics.csv", "--outdir", "{out}"],
        ["report.md"],
        "Funnel",
    ),
]

REQUIRED_FRONTMATTER = ["name", "description", "version", "summary", "tags", "keywords", "use_cases"]


def check_frontmatter(errors):
    """Every SKILL.md needs the frontmatter keys the marketplace and agents rely on."""
    skill_files = sorted(ROOT.glob("skills/*/SKILL.md"))
    if not skill_files:
        errors.append("no SKILL.md files found under skills/")
        return 0
    for path in skill_files:
        text = path.read_text(encoding="utf-8")
        match = re.match(r"^---\n(.*?)\n---\n", text, re.S)
        if not match:
            errors.append("%s: missing YAML frontmatter block" % path)
            continue
        block = match.group(1)
        for key in REQUIRED_FRONTMATTER:
            if not re.search(r"^%s:" % re.escape(key), block, re.M):
                errors.append("%s: frontmatter missing '%s'" % (path, key))
        for section in ("## Inputs", "## Process", "## Output", "## Rules", "## Limits"):
            if section not in text:
                errors.append("%s: missing section '%s'" % (path, section))
    return len(skill_files)


def check_compile(errors):
    scripts = sorted(ROOT.glob("skills/*/scripts/*.py"))
    for path in scripts:
        try:
            compile(path.read_text(encoding="utf-8"), str(path), "exec")
        except SyntaxError as exc:
            errors.append("%s: syntax error: %s" % (path, exc))
    return len(scripts)


def run_case(case, verbose, errors, results):
    name, skill_dir, script, args, expected, marker = case
    with tempfile.TemporaryDirectory() as tmp:
        command = [sys.executable, str(ROOT / skill_dir / script)]
        command += [a.format(out=tmp) for a in args]
        if verbose:
            print("  $ " + " ".join(command))
        try:
            proc = subprocess.run(
                command,
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                timeout=120,
            )
        except subprocess.TimeoutExpired:
            errors.append("%s: timed out after 120s" % name)
            results.append((name, "TIMEOUT"))
            return
        if proc.returncode != 0:
            errors.append("%s: exit %s\n%s" % (name, proc.returncode, (proc.stderr or proc.stdout).strip()[:600]))
            results.append((name, "FAIL"))
            return
        combined = (proc.stdout or "") + (proc.stderr or "")
        if marker not in combined:
            errors.append("%s: output did not contain %r" % (name, marker))
            results.append((name, "NO MARKER"))
            return
        for filename in expected:
            output = Path(tmp) / filename
            if not output.is_file() or output.stat().st_size == 0:
                errors.append("%s: expected output missing or empty: %s" % (name, filename))
                results.append((name, "MISSING OUTPUT"))
                return
        results.append((name, "ok"))


def main():
    parser = argparse.ArgumentParser(description="Run every skill against its example")
    parser.add_argument("--verbose", action="store_true", help="print each command")
    args = parser.parse_args()

    errors = []
    results = []

    print("Checking SKILL.md frontmatter and structure...")
    skill_count = check_frontmatter(errors)

    print("Compiling scripts...")
    script_count = check_compile(errors)

    print("Running skills...")
    for case in CASES:
        run_case(case, args.verbose, errors, results)

    print()
    print("%-44s %s" % ("CASE", "RESULT"))
    print("-" * 56)
    for name, result in results:
        print("%-44s %s" % (name, result))
    print("-" * 56)
    print("%d skills, %d scripts, %d cases" % (skill_count, script_count, len(CASES)))

    if errors:
        print()
        print("FAILURES (%d):" % len(errors))
        for error in errors:
            print("  - " + error)
        return 1

    print()
    print("All checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
