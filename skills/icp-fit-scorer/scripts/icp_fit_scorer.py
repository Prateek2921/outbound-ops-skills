#!/usr/bin/env python3
"""ICP Fit Scorer - score a lead CSV against an ideal customer profile.

Stdlib only. Exits 2 on unusable input.
"""
import argparse
import csv
import json
import os
import re
import sys
from collections import Counter, OrderedDict

COLUMN_SYNONYMS = {
    "email": ["email", "e mail", "email address", "work email", "mail"],
    "company": ["company", "company name", "organization", "organisation", "account", "employer", "account name"],
    "title": ["title", "job title", "position", "role", "seniority"],
    "industry": ["industry", "sector", "vertical", "category"],
    "employees": ["employees", "employee count", "company size", "headcount", "staff", "size", "num employees"],
    "country": ["country", "nation", "region", "location"],
    "technology": ["technology", "technologies", "tech stack", "stack", "software", "tools"],
    "domain": ["domain", "website", "company website", "url"],
    "revenue": ["revenue", "arr", "annual revenue", "turnover"],
}

TIERS = [(80, "A"), (60, "B"), (40, "C"), (0, "D")]
CAP_SCORE = 35


def compact(text):
    return re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()


def clean(value):
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value).replace("\u00a0", " ")).strip()


def map_columns(headers):
    mapped = {}
    for idx, header in enumerate(headers):
        c = compact(header)
        for field, synonyms in COLUMN_SYNONYMS.items():
            if field in mapped:
                continue
            if c in synonyms or c.replace(" ", "") in [s.replace(" ", "") for s in synonyms]:
                mapped[field] = idx
                break
    return mapped


def to_number(value):
    text = clean(value).replace(",", "")
    match = re.search(r"\d+(?:\.\d+)?", text)
    if not match:
        return None
    number = float(match.group(0))
    if re.search(r"\bk\b|thousand", text, re.I):
        number *= 1000
    return int(number)


def get(row, cols, field):
    idx = cols.get(field)
    if idx is None or idx >= len(row):
        return ""
    return clean(row[idx])


def best_match(value, weights):
    """Return (points, key) for the highest-weighted key contained in value."""
    v = compact(value)
    best = (0, "")
    for key, points in weights.items():
        k = compact(key)
        if k and k in v and points > best[0]:
            best = (points, key)
    return best


COUNTRY_ALIASES = {
    "us": ["us", "usa", "united states", "united states of america", "america"],
    "ca": ["ca", "canada"],
    "gb": ["gb", "uk", "united kingdom", "great britain", "england", "scotland", "wales"],
    "au": ["au", "australia"],
    "de": ["de", "germany", "deutschland"],
    "fr": ["fr", "france"],
    "in": ["in", "india"],
    "nl": ["nl", "netherlands", "holland"],
    "ie": ["ie", "ireland"],
    "es": ["es", "spain"],
    "it": ["it", "italy"],
    "br": ["br", "brazil"],
    "mx": ["mx", "mexico"],
    "sg": ["sg", "singapore"],
    "ae": ["ae", "uae", "united arab emirates"],
}


def country_matches(actual, expected):
    a = compact(actual)
    for choice in expected:
        names = COUNTRY_ALIASES.get(compact(choice), [compact(choice)])
        if any(name and (a == name or name in a) for name in names):
            return True
    return False


def main():
    parser = argparse.ArgumentParser(description="ICP Fit Scorer")
    parser.add_argument("--input", required=True, help="Lead CSV")
    parser.add_argument("--icp", required=True, help="ICP JSON file")
    parser.add_argument("--outdir", default="out", help="Output folder")
    args = parser.parse_args()

    for path in (args.input, args.icp):
        if not os.path.isfile(path):
            print(f"ERROR: file not found: {path}", file=sys.stderr)
            return 2
    try:
        with open(args.icp, "r", encoding="utf-8-sig") as handle:
            icp = json.load(handle)
    except (ValueError, OSError) as exc:
        print(f"ERROR: could not read ICP JSON: {exc}", file=sys.stderr)
        return 2
    if not isinstance(icp.get("score"), dict) and not icp.get("must_have"):
        print("ERROR: the ICP file needs a 'score' or 'must_have' section.", file=sys.stderr)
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
    cols = map_columns(headers)
    missing = [f for f in ("title", "industry", "employees", "country") if f not in cols]
    if not cols:
        print("ERROR: no recognizable columns. Need at least a title, industry, company size or country column.", file=sys.stderr)
        return 2

    must = icp.get("must_have", {}) or {}
    weighted = icp.get("score", {}) or {}
    exclude = icp.get("exclude", {}) or {}

    # maximum points available per criterion, for normalization
    maxima = {group: max(list(weights.values()) + [0]) for group, weights in weighted.items()}
    available = sum(maxima.values()) or 1

    results = []
    tier_counts = Counter()
    miss_counter = Counter()
    for offset, row in enumerate(rows[1:]):
        row_no = offset + 2
        values = {f: get(row, cols, f) for f in COLUMN_SYNONYMS}
        reasons = []
        points = 0
        capped_by = []

        # must-have
        for field, expected in must.items():
            lookup = "employees" if field == "employee_count" else field
            actual = values.get(lookup, "")
            if field in ("employee_count", "employees"):
                number = to_number(actual)
                low, high = (expected + [0, 10 ** 9])[:2]
                if number is None:
                    capped_by.append("employee_count missing")
                elif not (low <= number <= high):
                    capped_by.append(f"employees {number} outside {low}-{high}")
            elif isinstance(expected, list):
                if not actual:
                    capped_by.append(f"{field} missing")
                elif field == "country":
                    if not country_matches(actual, expected):
                        capped_by.append(f"country '{actual}' not in {expected}")
                elif not any(compact(e) == compact(actual) or compact(e) in compact(actual) for e in expected):
                    capped_by.append(f"{field} '{actual}' not in {expected}")
            else:
                if compact(str(expected)) not in compact(actual):
                    capped_by.append(f"{field} does not match '{expected}'")

        # exclusions
        excluded = []
        for field, banned in exclude.items():
            actual = compact(values.get(field, ""))
            for word in banned:
                if compact(word) and compact(word) in actual:
                    excluded.append(f"{field} contains '{word}'")

        # weighted points
        for group, weights in weighted.items():
            actual = values.get(group, "")
            if group == "keyword":
                haystack = compact(" ".join(values.values()))
                earned, key = best_match(haystack, weights)
            else:
                earned, key = best_match(actual, weights)
            if earned:
                points += earned
                reasons.append(f"+{earned} {group}: matched '{key}'")
            else:
                reasons.append(f"+0 {group}: no match" + (" (column missing)" if not actual and group not in ("keyword",) else ""))

        score = round(min(100, points / available * 100))
        if capped_by:
            score = min(score, CAP_SCORE)
            reasons.extend(f"cap: {c}" for c in capped_by)
            for c in capped_by:
                miss_counter[c.split("'")[0].strip()] += 1
        if excluded:
            score = min(score, 20)
            reasons.extend(f"excluded: {e}" for e in excluded)

        tier = next(name for threshold, name in TIERS if score >= threshold)
        tier_counts[tier] += 1
        results.append(OrderedDict([
            ("email", values["email"]),
            ("company", values["company"]),
            ("title", values["title"]),
            ("industry", values["industry"]),
            ("employees", values["employees"]),
            ("country", values["country"]),
            ("score", score),
            ("tier", tier),
            ("reasons", " | ".join(reasons)),
            ("source_row", row_no),
        ]))

    results.sort(key=lambda r: (-r["score"], r["company"].lower()))
    os.makedirs(args.outdir, exist_ok=True)
    scored_path = os.path.join(args.outdir, "scored_leads.csv")
    summary_path = os.path.join(args.outdir, "summary.md")
    with open(scored_path, "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(results[0].keys()))
        writer.writeheader()
        writer.writerows(results)

    total = len(results)
    ab = tier_counts["A"] + tier_counts["B"]
    share = ab / total * 100 if total else 0
    if share >= 50:
        verdict = f"Strong match. {ab} of {total} leads are A or B tier; work the A list first."
    elif share >= 20:
        verdict = f"Workable. {ab} of {total} leads fit well; the rest need a different motion or a different list."
    else:
        verdict = "Poor fit. Fewer than one in five leads match the ICP; fix the list or the profile before spending on outreach."

    lines = [
        "# ICP Fit Score",
        "",
        f"**ICP:** {icp.get('name', 'unnamed')}",
        "",
        f"**Verdict:** {verdict}",
        "",
        "## Tiers",
        "",
        "| Tier | Leads | Band |",
        "| --- | --- | --- |",
    ]
    for _, name in TIERS:
        band = {"A": "80-100", "B": "60-79", "C": "40-59", "D": "below 40"}[name]
        lines.append(f"| {name} | {tier_counts[name]} | {band} |")
    lines += ["", "## Top accounts", "", "| Company | Score | Tier | Best reason |", "| --- | --- | --- | --- |"]
    for row in results[:10]:
        best = next((r for r in row["reasons"].split(" | ") if r.startswith("+") and r.split(" ")[0] != "+0"), "")
        lines.append(f"| {row['company'] or row['email']} | {row['score']} | {row['tier']} | {best} |")
    lines += ["", "## Most common gaps", ""]
    if miss_counter:
        lines.append("| Gap | Leads affected |")
        lines.append("| --- | --- |")
        for gap, count in miss_counter.most_common(6):
            lines.append(f"| {gap} | {count} |")
    else:
        lines.append("No must-have failures across the list.")
    lines += ["", "## Columns", "",
              f"- Scored: {', '.join(sorted(cols)) or 'none'}",
              f"- Missing (not scored): {', '.join(missing) or 'none'}",
              "", "## Files", "", f"- Ranked leads: `{scored_path}`", ""]
    if missing:
        lines.append(f"**Confidence note:** {', '.join(missing)} column(s) were absent, so the score is normalized only over the criteria present.")
        lines.append("")
    lines.append("Open `scored_leads.csv` and read the `reasons` column before trusting a score; it shows every point earned.")
    lines.append("")

    with open(summary_path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines))
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
