#!/usr/bin/env python3
"""Personalization Pack - group a lead CSV into segments with usable hooks.

Stdlib only. Exits 2 on unusable input.
"""
import argparse
import csv
import os
import re
import sys
from collections import Counter, OrderedDict, defaultdict

ALIASES = {
    "email": ["email", "e mail", "email address", "work email"],
    "company": ["company", "company name", "organization", "organisation", "account", "employer"],
    "title": ["title", "job title", "position", "role", "seniority"],
    "industry": ["industry", "sector", "vertical", "category"],
    "employees": ["employees", "employee count", "company size", "headcount", "size"],
    "city": ["city", "town", "location", "region"],
    "country": ["country", "nation"],
    "technology": ["technology", "technologies", "tech stack", "stack", "software", "tools"],
    "notes": ["notes", "note", "description", "comment"],
}

SENIORITY = [
    ("exec", ["ceo", "cto", "cfo", "coo", "founder", "owner", "president", "chief", "managing director"]),
    ("vp", ["vp", "vice president", "svp", "evp"]),
    ("director", ["director", "head of", "head,"]),
    ("manager", ["manager", "lead", "supervisor"]),
    ("ic", ["specialist", "analyst", "associate", "coordinator", "engineer", "rep"]),
]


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


def seniority(title):
    t = compact(title)
    for band, words in SENIORITY:
        if any(w in t for w in words):
            return band
    return "other"


def size_band(value):
    digits = re.sub(r"[^0-9]", "", str(value or ""))
    if not digits:
        return "unknown"
    number = int(digits[:7]) if len(digits) > 7 else int(digits)
    if "k" in str(value).lower():
        number *= 1000
    if number < 50:
        return "1-49"
    if number < 200:
        return "50-199"
    if number < 1000:
        return "200-999"
    if number < 5000:
        return "1k-5k"
    return "5k+"


def main():
    parser = argparse.ArgumentParser(description="Personalization Pack segmentation")
    parser.add_argument("--input", required=True, help="Lead CSV")
    parser.add_argument("--max-segments", type=int, default=8, help="Maximum segments to produce")
    parser.add_argument("--outdir", default="out", help="Output folder")
    args = parser.parse_args()

    if not os.path.isfile(args.input):
        print(f"ERROR: file not found: {args.input}", file=sys.stderr)
        return 2
    with open(args.input, "r", encoding="utf-8-sig", newline="") as handle:
        sample = handle.read(8192)
        handle.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        except csv.Error:
            dialect = csv.excel
        reader = csv.reader(handle, dialect)
        rows = [r for r in reader if any((c or "").strip() for c in r)]
    if len(rows) < 2:
        print("ERROR: no data rows found.", file=sys.stderr)
        return 2

    headers = [clean(h) for h in rows[0]]
    cols = map_headers(headers)
    if not cols:
        print("ERROR: no recognizable columns. Need at least company, title or industry.", file=sys.stderr)
        return 2

    def get(row, field):
        idx = cols.get(field)
        if idx is None or idx >= len(row):
            return ""
        return clean(row[idx])

    leads = []
    for row in rows[1:]:
        company = get(row, "company")
        title = get(row, "title")
        industry = get(row, "industry")
        if not (company or title or industry):
            continue
        leads.append({
            "company": company,
            "title": title,
            "industry": industry,
            "size": size_band(get(row, "employees")),
            "country": get(row, "country"),
            "city": get(row, "city"),
            "technology": get(row, "technology"),
            "notes": get(row, "notes"),
            "seniority": seniority(title),
        })

    if not leads:
        print("ERROR: no rows with a company, title or industry value.", file=sys.stderr)
        return 2

    # primary grouping is industry; split a large industry by seniority
    by_industry = defaultdict(list)
    for lead in leads:
        by_industry[lead["industry"] or "industry unknown"].append(lead)

    groups = defaultdict(list)
    for industry, members in by_industry.items():
        if len(members) >= 15:
            for lead in members:
                groups[(industry, lead["seniority"])].append(lead)
        else:
            groups[(industry, None)].extend(members)

    # keep the big segments separate; pool the small ones honestly
    big = [(k, v) for k, v in groups.items() if len(v) >= 5]
    small = []
    for k, v in groups.items():
        if len(v) < 5:
            small.extend(v)
    if small:
        if big:
            big.append((("mixed", None), small))
        else:
            big.append((("mixed", None), small))
    items = sorted(big, key=lambda item: (-len(item[1]), str(item[0][0]).lower()))

    # cap segments, fold the rest into a mixed bucket
    if len(items) > args.max_segments:
        kept = items[:args.max_segments]
        overflow = items[args.max_segments:]
        rest = [m for _, members in overflow for m in members]
        merged_into = next((i for i, (k, _) in enumerate(kept) if k[0] == "mixed"), None)
        if merged_into is not None:
            kept[merged_into][1].extend(rest)
        else:
            kept.append((("other", None), rest))
        items = kept

    rows_out = []
    for index, ((industry, band), members) in enumerate(items, start=1):
        sizes = Counter(m["size"] for m in members)
        countries = Counter(m["country"] for m in members if m["country"])
        techs = Counter(t.strip() for m in members for t in re.split(r"[;,|]", m["technology"]) if t.strip())
        companies = [m["company"] for m in members if m["company"]]
        sample_companies = ", ".join(sorted(set(companies))[:5])
        shared = []
        if industry not in ("industry unknown", "mixed", "other"):
            shared.append(f"industry: {industry}")
        if band and band != "other":
            shared.append(f"seniority: {band}")
        if sizes:
            shared.append("size: " + sizes.most_common(1)[0][0])
        if countries:
            shared.append("country: " + countries.most_common(1)[0][0])
        if techs:
            shared.append("tech: " + techs.most_common(1)[0][0])
        rows_out.append(OrderedDict([
            ("segment_id", f"S{index}"),
            ("segment", ("Small mixed accounts" if industry == "mixed" else
                         "Industry unknown" if industry == "industry unknown" else
                         "Other accounts" if industry == "other" else
                         (f"{industry} / {band}" if band else industry))),
            ("leads", len(members)),
            ("shared_facts", "; ".join(shared) or "no shared facts in the data"),
            ("sample_companies", sample_companies),
            ("has_company", sum(1 for m in members if m["company"])),
            ("has_title", sum(1 for m in members if m["title"])),
            ("has_industry", sum(1 for m in members if m["industry"])),
            ("has_notes", sum(1 for m in members if m["notes"])),
        ]))

    os.makedirs(args.outdir, exist_ok=True)
    path = os.path.join(args.outdir, "segments.csv")
    with open(path, "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows_out[0].keys()))
        writer.writeheader()
        writer.writerows(rows_out)

    total = len(leads)
    thin = [r for r in rows_out if r["has_company"] < r["leads"] * 0.5 and r["has_title"] < r["leads"] * 0.5]
    print("# Personalization Pack - Segments\n")
    print(f"Segments: {len(rows_out)} · Leads: {total}")
    print()
    print("| Segment | Leads | Shared facts | Sample companies |")
    print("| --- | --- | --- | --- |")
    for row in rows_out:
        print(f"| {row['segment']} | {row['leads']} | {row['shared_facts']} | {row['sample_companies']} |")
    print()
    if thin:
        print("**Data warning:** these segments lack company or title values for most leads, so their lines will be closer to generic outreach:")
        for row in thin:
            print(f"- {row['segment']} ({row['leads']} leads)")
        print()
    covered = sum(r['leads'] for r in rows_out if r['leads'] >= 5)
    print(f"{covered} of {total} leads fall in segments with 5 or more leads.")
    print(f"\nFile: `{path}`\n")
    print("Next: write one first line per segment using only the shared facts above, then the three-email sequence.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
