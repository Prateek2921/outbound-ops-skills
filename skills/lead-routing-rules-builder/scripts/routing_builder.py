#!/usr/bin/env python3
"""Lead Routing Rules Builder - roster + territories -> routing table and edge cases.

Stdlib only. Exits 2 on unusable input.
"""
import argparse
import csv
import json
import os
import re
import sys
from collections import Counter, OrderedDict

ALIASES = {
    "name": ["name", "rep", "sales rep", "owner", "full name", "account executive", "ae"],
    "email": ["email", "e mail", "work email", "rep email"],
    "territories": ["territories", "territory", "region", "regions", "geo", "patch", "area"],
    "segments": ["segments", "segment", "tier", "account tier", "market", "vertical"],
    "capacity": ["capacity", "weekly capacity", "leads per week", "max leads", "quota"],
    "timezone": ["timezone", "time zone", "tz", "location"],
    "backup": ["backup", "backup owner", "secondary", "deputy"],
}

TERRITORY_TZ = {
    "us-east": "America/New_York", "us west": "America/Los_Angeles", "us-west": "America/Los_Angeles",
    "emea": "Europe/London", "europe": "Europe/London", "apac": "Asia/Singapore",
    "latam": "America/Sao_Paulo", "anz": "Australia/Sydney", "uk": "Europe/London",
    "canada": "America/Toronto", "india": "Asia/Kolkata", "japan": "Asia/Tokyo",
}


def compact(text):
    return re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()


def clean(value):
    return re.sub(r"\s+", " ", str(value or "").replace("\u00a0", " ")).strip()


def split_list(value):
    return [clean(p) for p in re.split(r"[;,/|]", str(value or "")) if clean(p)]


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


def main():
    parser = argparse.ArgumentParser(description="Lead Routing Rules Builder")
    parser.add_argument("--roster", required=True, help="Roster CSV")
    parser.add_argument("--territories", default="", help="Comma-separated full territory list")
    parser.add_argument("--outdir", default="out", help="Output folder")
    args = parser.parse_args()

    if not os.path.isfile(args.roster):
        print(f"ERROR: file not found: {args.roster}", file=sys.stderr)
        return 2
    with open(args.roster, "r", encoding="utf-8-sig", newline="") as handle:
        sample = handle.read(8192)
        handle.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        except csv.Error:
            dialect = csv.excel
        rows = [r for r in csv.reader(handle, dialect) if any((c or "").strip() for c in r)]
    if len(rows) < 2:
        print("ERROR: no reps found. The roster needs a header and at least one rep.", file=sys.stderr)
        return 2

    headers = [clean(h) for h in rows[0]]
    cols = map_headers(headers)
    if "name" not in cols or "territories" not in cols:
        print("ERROR: the roster needs a name column and a territories (or region) column.", file=sys.stderr)
        print(f"Columns seen: {', '.join(headers)}", file=sys.stderr)
        return 2

    def get(row, field):
        idx = cols.get(field)
        if idx is None or idx >= len(row):
            return ""
        return clean(row[idx])

    reps = []
    for row in rows[1:]:
        name = get(row, "name")
        if not name:
            continue
        capacity_text = get(row, "capacity")
        capacity = None
        if capacity_text:
            match = re.search(r"\d+", capacity_text)
            capacity = int(match.group(0)) if match else None
        reps.append({
            "name": name,
            "email": get(row, "email"),
            "territories": split_list(get(row, "territories")),
            "segments": split_list(get(row, "segments")),
            "capacity": capacity,
            "timezone": get(row, "timezone"),
            "backup": get(row, "backup"),
        })

    if not reps:
        print("ERROR: no reps with a name and territory.", file=sys.stderr)
        return 2

    territory_list = [t for t in split_list(args.territories)] if args.territories else []
    seen_terr = {compact(t) for t in territory_list}
    for rep in reps:
        for t in rep["territories"]:
            if compact(t) not in seen_terr:
                territory_list.append(t)
                seen_terr.add(compact(t))

    segments = sorted({s for rep in reps for s in rep["segments"]}, key=str.lower)

    # build pools
    pools = OrderedDict()
    for rep in reps:
        tz = rep["timezone"] or TERRITORY_TZ.get(compact(rep["territories"][0]) if rep["territories"] else "", "")
        for territory in rep["territories"]:
            seg_keys = rep["segments"] or [""]
            for segment in seg_keys:
                key = (territory, segment)
                pools.setdefault(key, []).append({"rep": rep, "tz": tz})

    conflicts, gaps, rules = [], [], []
    priority = 1
    # unowned territories
    owned = {compact(k[0]) for k in pools}
    for territory in territory_list:
        if compact(territory) not in owned:
            gaps.append(territory)
            rules.append(OrderedDict([
                ("priority", priority), ("territory", territory), ("segment", "any"),
                ("primary", "UNASSIGNED - fallback queue"), ("backup", ""),
                ("rotation", "manual review"), ("note", "no owner in roster"),
            ]))
            priority += 1

    for (territory, segment), members in pools.items():
        members.sort(key=lambda m: (-(m["rep"]["capacity"] or 0), m["rep"]["name"].lower()))
        primary = members[0]
        if len(members) > 1:
            conflicts.append((territory, segment, [m["rep"]["name"] for m in members]))
        backup = ""
        if primary["rep"]["backup"]:
            backup = primary["rep"]["backup"]
            note = "named backup"
        elif len(members) > 1:
            backup = members[1]["rep"]["name"]
            note = "inferred from shared territory"
        else:
            others = [r for r in reps if r["name"] != primary["rep"]["name"]]
            if others:
                others.sort(key=lambda r: (-(r["capacity"] or 0), r["name"].lower()))
                backup = others[0]["name"]
                note = "inferred fallback by capacity"
            else:
                note = "no backup available"
        rotation = " > ".join(m["rep"]["name"] for m in members) if len(members) > 1 else primary["rep"]["name"]
        expected_tz = TERRITORY_TZ.get(compact(territory), "")
        tz_note = ""
        if expected_tz and primary["tz"] and expected_tz != primary["tz"]:
            tz_note = f"timezone mismatch: {primary['tz']} vs {expected_tz}"
        rules.append(OrderedDict([
            ("priority", priority), ("territory", territory), ("segment", segment or "all"),
            ("primary", primary["rep"]["name"]), ("backup", backup),
            ("rotation", rotation), ("note", "; ".join(n for n in (note, tz_note) if n)),
        ]))
        priority += 1

    # capacity check
    load = Counter()
    for (territory, segment), members in pools.items():
        for m in members:
            load[m["rep"]["name"]] += 1
    overloaded = []
    for rep in reps:
        if rep["capacity"] and len(rep["territories"]) * max(1, len(rep["segments"])) > rep["capacity"]:
            overloaded.append((rep["name"], rep["capacity"], len(rep["territories"])))
    unassigned = [r["name"] for r in reps if not r["territories"]]

    os.makedirs(args.outdir, exist_ok=True)
    rules_path = os.path.join(args.outdir, "routing_rules.csv")
    yaml_path = os.path.join(args.outdir, "routing_rules.yaml")
    edge_path = os.path.join(args.outdir, "edge_cases.md")
    summary_path = os.path.join(args.outdir, "summary.md")

    with open(rules_path, "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["priority", "territory", "segment", "primary", "backup", "rotation", "note"])
        writer.writeheader()
        writer.writerows(rules)

    with open(yaml_path, "w", encoding="utf-8") as handle:
        handle.write("# Lead routing rules generated from roster\n")
        handle.write(f"# {len(rules)} rules, priority order\n")
        handle.write("rules:\n")
        for rule in rules:
            handle.write(f"  - priority: {rule['priority']}\n")
            handle.write(f"    territory: {json.dumps(rule['territory'])}\n")
            handle.write(f"    segment: {json.dumps(rule['segment'])}\n")
            handle.write(f"    primary: {json.dumps(rule['primary'])}\n")
            handle.write(f"    backup: {json.dumps(rule['backup'])}\n")
        handle.write("fallback:\n  queue: unassigned-leads\n  owner: sales-ops\n")

    edge_cases = [
        "# Routing Edge Cases",
        "",
        "These are the cases that break routing in production. Implement each one explicitly.",
        "",
        "| Case | Example | Rule |",
        "| --- | --- | --- |",
        "| Territory blank or unknown | Lead from `LATAM`, no owner in roster | Send to the fallback queue and alert sales ops; never drop the lead. |",
        "| Territory spelled differently | `East US` vs `US-East` | Add a normalization map before matching; exact text match will miss it. |",
        "| Segment missing | No company size on the form | Route on territory only, and set segment after enrichment. |",
        "| Two reps claim the same patch | Both EMEA | Use the higher-capacity rep as primary, the other as backup, and rotate weekly. |",
        "| Rep at capacity | 60 leads against a 40 lead cap | Overflow to backup, then to the fallback queue. |",
        "| Rep on leave | Planned absence | Set an `out_of_office` flag that promotes the backup without editing every rule. |",
        "| Duplicate submission | Same lead twice in a minute | De-duplicate on email before routing; the second submission must not consume a rotation slot. |",
        "| Existing customer | Current account asks for a demo | Route to the account owner first, not the territory rep. |",
        "| Timezone mismatch | APAC lead to a US rep | Warn, and add an SLA for first response instead of blocking the route. |",
        "| Reassignment | Rep leaves | Re-run this builder; do not hand-edit rules in the CRM. |",
        "",
    ]

    total_territories = len(territory_list)
    if gaps:
        verdict = f"Incomplete: {len(gaps)} of {total_territories} territories have no owner."
    elif conflicts:
        verdict = f"Workable with overlaps: {len(conflicts)} territory/segment pair(s) are claimed by more than one rep."
    else:
        verdict = "Complete: every territory has one primary owner and a backup."

    lines = [
        "# Lead Routing Plan",
        "",
        f"**Verdict:** {verdict}",
        "",
        f"Reps: {len(reps)} · Territories: {total_territories} · Rules: {len(rules)}",
        "",
        "## Ownership",
        "",
        "| Priority | Territory | Segment | Primary | Backup |",
        "| --- | --- | --- | --- | --- |",
    ]
    for rule in rules:
        lines.append(f"| {rule['priority']} | {rule['territory']} | {rule['segment']} | {rule['primary']} | {rule['backup']} |")

    lines += ["", "## Conflicts", ""]
    if conflicts:
        lines.append("| Territory | Segment | Reps claiming it | Suggested fix |")
        lines.append("| --- | --- | --- | --- |")
        for territory, segment, names in conflicts:
            lines.append(f"| {territory} | {segment or 'all'} | {', '.join(names)} | Primary is the higher-capacity rep; rotate the rest weekly. |")
    else:
        lines.append("No overlaps.")

    lines += ["", "## Gaps", ""]
    if gaps:
        for territory in gaps:
            lines.append(f"- **{territory}** has no owner. Route to the fallback queue until assigned.")
    else:
        lines.append("Every territory has an owner.")

    if overloaded or unassigned:
        lines += ["", "## Capacity notes", ""]
        for name, capacity, count in overloaded:
            lines.append(f"- {name} covers {count} territories against a stated capacity of {capacity} leads per week. Confirm this is realistic.")
        for name in unassigned:
            lines.append(f"- {name} has no territory and is currently unused capacity.")

    lines += [
        "",
        "## Files",
        "",
        f"- Routing table: `{rules_path}`",
        f"- Machine-readable rules: `{yaml_path}`",
        f"- Edge cases: `{edge_path}`",
        "",
        "Implement in priority order: the first matching rule wins.",
        "",
    ]

    with open(edge_path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(edge_cases))
    with open(summary_path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines))
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
