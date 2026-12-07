#!/usr/bin/env python3
"""Inbound Lead Triage - score, route and brief inbound leads.

Stdlib only. Exits 2 on unusable input.
"""
import argparse
import csv
import datetime as dt
import json
import os
import re
import sys
from collections import Counter, OrderedDict

ALIASES = {
    "email": ["email", "e mail", "email address", "work email"],
    "name": ["name", "full name", "contact name", "first name"],
    "company": ["company", "company name", "organization", "organisation", "account", "employer"],
    "title": ["title", "job title", "position", "role"],
    "employees": ["employees", "employee count", "company size", "headcount", "size"],
    "country": ["country", "nation", "region"],
    "source": ["source", "form", "lead source", "channel", "page", "origin"],
    "message": ["message", "comments", "comment", "notes", "body", "how can we help", "inquiry"],
    "budget": ["budget", "budget range", "spend"],
    "timeline": ["timeline", "timeframe", "when", "urgency"],
    "existing_customer": ["existing customer", "current customer", "customer"],
    "phone": ["phone", "phone number", "mobile", "telephone"],
}

SENIORITY = [
    (30, ["ceo", "cto", "cfo", "coo", "founder", "owner", "president", "chief", "managing director", "partner"]),
    (25, ["vp", "vice president", "svp", "evp"]),
    (20, ["director", "head of", "head,"]),
    (12, ["manager", "lead", "supervisor"]),
    (5, ["specialist", "analyst", "associate", "coordinator", "engineer", "rep", "consultant"]),
]

INTENT_WORDS = {
    "demo": 8, "pricing": 8, "price": 6, "quote": 8, "cost": 5, "evaluating": 8,
    "evaluation": 8, "implement": 6, "migration": 5, "replace": 6, "trial": 5,
    "asap": 6, "urgent": 5, "this quarter": 6, "soon": 3, "budget": 5,
}

NEGATIVE = {
    "student": ["student", "university project", "thesis", "coursework"],
    "job seeker": ["resume", "cv attached", "looking for a job", "job opening", "apply for", "career opportunity"],
    "vendor": ["we offer", "our services", "we can help you", "partnership proposal", "seo services", "web design services", "lead generation services"],
    "recruiter": ["candidate", "we are hiring", "staffing"],
    "competitor": ["competitor", "we are also a"],
    "spam": ["seo backlinks", "crypto", "casino", "loan offer", "viagra", "guest post"],
}

SIZE_POINTS = [(50, 500, 25), (500, 2000, 20), (2000, 10 ** 9, 15), (0, 49, 10)]
SOURCE_POINTS = {"demo": 20, "pricing": 15, "contact": 10, "newsletter": 5, "ebook": 5, "content": 5}


def compact(text):
    return re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()


def clean(value):
    return re.sub(r"\s+", " ", str(value or "").replace("\u00a0", " ")).strip()


def map_headers(headers):
    mapping = {}
    for idx, header in enumerate(headers):
        c = compact(header)
        for field, names in ALIASES.items():
            if field in mapping:
                continue
            if c in [compact(n) for n in names]:
                mapping[field] = idx
                break
    return mapping


def to_int(value):
    match = re.search(r"\d[\d,]*", str(value or ""))
    if not match:
        return None
    return int(match.group(0).replace(",", ""))


def score_lead(lead):
    reasons, negatives = [], []
    score = 0

    title = compact(lead.get("title", ""))
    for points, words in SENIORITY:
        if any(w in title for w in words):
            score += points
            reasons.append(f"+{points} seniority: {lead.get('title')}")
            break
    else:
        reasons.append("+0 seniority: not recognised")

    employees = to_int(lead.get("employees"))
    if employees is None:
        reasons.append("+0 size: unknown")
    else:
        for low, high, points in SIZE_POINTS:
            if low <= employees <= high:
                score += points
                reasons.append(f"+{points} size: {employees} employees")
                break

    message = compact(lead.get("message", ""))
    intent = 0
    hits = [w for w in INTENT_WORDS if w in message]
    for word in hits:
        intent += INTENT_WORDS[word]
    intent = min(intent, 20)
    if intent:
        score += intent
        reasons.append(f"+{intent} intent: {', '.join(sorted(hits)[:4])}")

    source = compact(lead.get("source", ""))
    for key, points in SOURCE_POINTS.items():
        if key in source:
            score += points
            reasons.append(f"+{points} source: {lead.get('source')}")
            break

    timeline = compact(lead.get("timeline", ""))
    if timeline and any(w in timeline for w in ("asap", "now", "30", "month", "quarter", "week")):
        score += 10
        reasons.append("+10 timeline stated")
    if clean(lead.get("budget")):
        score += 10
        reasons.append("+10 budget stated")

    haystack = compact(" ".join(str(v) for v in lead.values()))
    for label, words in NEGATIVE.items():
        if any(w in haystack for w in words):
            negatives.append(label)

    existing = compact(lead.get("existing_customer", ""))
    customer_phrases = ["our plan", "our account", "our subscription", "add seats", "more seats",
                        "renewal", "renew", "upgrade our", "current plan", "invoice"]
    is_customer = existing in ("yes", "true", "1", "y", "current") or any(p in message for p in customer_phrases)

    # tier boundaries computed on the positive score before negatives
    if negatives:
        tier = "spam"
    elif is_customer:
        tier = "customer"
    elif score >= 70:
        tier = "hot"
    elif score >= 45:
        tier = "warm"
    else:
        tier = "cold"

    # queue
    if tier == "spam":
        queue = "inbound-spam"
    elif is_customer:
        queue = "account-owner"
    elif employees and (employees >= 2000 or (employees >= 1000 and tier == "hot")):
        queue = "inbound-enterprise"
    elif tier == "hot":
        queue = "inbound-hot"
    elif tier == "warm":
        queue = "inbound-warm"
    else:
        queue = "inbound-nurture"

    sla = {"hot": 1, "customer": 2, "warm": 4, "cold": 24, "spam": None}[tier]
    reasons.extend(f"NEGATIVE: {n}" for n in negatives)

    return score, tier, queue, sla, reasons, negatives


def brief(row):
    """Short context block for writing the first response."""
    parts = []
    who = " · ".join(x for x in (row["name"], row["title"], row["company"]) if x)
    parts.append(f"**Lead:** {who or row['email'] or 'unknown'}")
    if row["employees"]:
        parts.append(f"**Size:** {row['employees']} employees")
    if row["source"]:
        parts.append(f"**Came from:** {row['source']}")
    if row["message"]:
        parts.append(f"**Said:** {row['message'][:300]}")
    parts.append(f"**Score:** {row['score']} ({row['tier']}) · **Queue:** {row['queue']} · **Reply within:** {row['sla_hours'] or '-'}h")
    parts.append(f"**Why:** {row['reasons']}")
    parts.append("**One thing to confirm:** " + ("budget and decision timeline" if not row["budget_known"] else "who else is involved in the decision"))
    return "\n".join(parts)


def main():
    parser = argparse.ArgumentParser(description="Inbound Lead Triage")
    parser.add_argument("--input", required=True, help="Inbound leads CSV or a single lead JSON")
    parser.add_argument("--outdir", default="out", help="Output folder")
    args = parser.parse_args()

    if not os.path.isfile(args.input):
        print(f"ERROR: file not found: {args.input}", file=sys.stderr)
        return 2

    leads = []
    if args.input.lower().endswith(".json"):
        with open(args.input, "r", encoding="utf-8-sig") as handle:
            data = json.load(handle)
        leads = data if isinstance(data, list) else [data]
    else:
        with open(args.input, "r", encoding="utf-8-sig", newline="") as handle:
            sample = handle.read(8192)
            handle.seek(0)
            try:
                dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
            except csv.Error:
                dialect = csv.excel
            rows = [r for r in csv.reader(handle, dialect) if any((c or "").strip() for c in r)]
        if len(rows) < 2:
            print("ERROR: no data rows found.", file=sys.stderr)
            return 2
        headers = [clean(h) for h in rows[0]]
        cols = map_headers(headers)
        if "email" not in cols and "message" not in cols:
            print("ERROR: need at least an email or message column.", file=sys.stderr)
            return 2
        for row in rows[1:]:
            lead = {}
            for field in ALIASES:
                idx = cols.get(field)
                lead[field] = clean(row[idx]) if idx is not None and idx < len(row) else ""
            leads.append(lead)

    if not leads:
        print("ERROR: no leads found.", file=sys.stderr)
        return 2

    now = dt.datetime.now()
    results = []
    tier_counts = Counter()
    for lead in leads:
        score, tier, queue, sla, reasons, negatives = score_lead(lead)
        due = (now + dt.timedelta(hours=sla)).strftime("%Y-%m-%d %H:%M") if sla else ""
        tier_counts[tier] += 1
        results.append(OrderedDict([
            ("score", score), ("tier", tier), ("queue", queue), ("sla_hours", sla or ""),
            ("due_by", due), ("name", lead.get("name", "")), ("email", lead.get("email", "")),
            ("company", lead.get("company", "")), ("title", lead.get("title", "")),
            ("employees", lead.get("employees", "")), ("source", lead.get("source", "")),
            ("message", lead.get("message", "")), ("budget_known", bool(clean(lead.get("budget")))),
            ("reasons", "; ".join(reasons)), ("negative_flags", ", ".join(negatives)),
        ]))

    results.sort(key=lambda r: -r["score"])
    os.makedirs(args.outdir, exist_ok=True)
    csv_path = os.path.join(args.outdir, "triage.csv")
    report_path = os.path.join(args.outdir, "priority.md")
    with open(csv_path, "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(results[0].keys()))
        writer.writeheader()
        writer.writerows(results)

    hot = [r for r in results if r["tier"] in ("hot", "customer")]
    if hot:
        verdict = f"{len(hot)} lead(s) need a reply within the hour; work the list top down."
    elif any(r["tier"] == "warm" for r in results):
        verdict = "No hot leads. Work the warm queue within 4 hours and keep the nurture list moving."
    else:
        verdict = "Nothing urgent inbound. Most of this batch is cold or spam."

    lines = ["# Inbound Triage", "", f"**Verdict:** {verdict}", "",
             f"Hot: {tier_counts['hot']} · Warm: {tier_counts['warm']} · Cold: {tier_counts['cold']} · "
             f"Customers: {tier_counts['customer']} · Spam: {tier_counts['spam']}", "",
             "## Priority list", "", "| Score | Tier | Who | Queue | Due |", "| --- | --- | --- | --- | --- |"]
    for r in results[:10]:
        who = r["company"] or r["email"] or "unknown"
        lines.append(f"| {r['score']} | {r['tier']} | {who} | {r['queue']} | {r['due_by'] or '-'} |")

    lines += ["", "## First-response briefs", ""]
    for r in results:
        if r["tier"] in ("spam",):
            continue
        lines += [brief(r), "", "---", ""]

    lines += ["## Files", "", f"- Full table: `{csv_path}`", ""]
    with open(report_path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines))
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
