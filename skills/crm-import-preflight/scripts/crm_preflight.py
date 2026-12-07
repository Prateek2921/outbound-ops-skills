#!/usr/bin/env python3
"""CRM Import Preflight - map a contact CSV to HubSpot, Salesforce or Pipedrive fields.

Stdlib only. Exits 2 on unusable input.
"""
import argparse
import csv
import datetime as dt
import difflib
import os
import re
import sys
from collections import Counter, OrderedDict

TARGETS = OrderedDict([
    ("hubspot", {
        "required": ["email"],
        "alternate_key": ["phone"],
        "recommended": ["firstname", "lastname", "company", "phone", "jobtitle"],
        "fields": {
            "email": ["email", "e mail", "email address", "work email", "emailaddress", "mail"],
            "phone": ["phone", "phone number", "mobile", "mobile number", "telephone", "tel", "cell", "direct phone"],
            "firstname": ["first name", "firstname", "first", "fname", "given name"],
            "lastname": ["last name", "lastname", "last", "lname", "surname", "family name"],
            "company": ["company", "company name", "organization", "organisation", "account", "account name", "employer"],
            "jobtitle": ["job title", "title", "position", "role"],
            "website": ["website", "domain", "company website", "url", "site", "web"],
            "city": ["city", "town", "locality"],
            "state": ["state", "province", "region", "state province"],
            "country": ["country", "nation"],
            "zip": ["zip", "postal code", "postcode", "zip code", "post code"],
            "lifecyclestage": ["lifecycle stage", "stage", "status", "lead status"],
            "hs_lead_status": ["lead status", "sales status"],
            "linkedin_url": ["linkedin", "linkedin url", "linkedin profile", "li url"],
            "notes": ["notes", "note", "comment", "comments", "description"],
            "createdate": ["created", "created date", "create date", "date created", "signup date"],
        },
    }),
    ("salesforce", {
        "required": ["lastname", "company"],
        "alternate_key": [],
        "recommended": ["email", "firstname", "phone", "title"],
        "fields": {
            "email": ["email", "e mail", "email address", "work email", "emailaddress", "mail"],
            "phone": ["phone", "phone number", "mobile", "mobile number", "telephone", "tel", "cell", "direct phone"],
            "firstname": ["first name", "firstname", "first", "fname", "given name"],
            "lastname": ["last name", "lastname", "last", "lname", "surname", "family name", "full name", "name", "contact name"],
            "company": ["company", "company name", "organization", "organisation", "account", "account name", "employer"],
            "title": ["job title", "title", "position", "role"],
            "website": ["website", "domain", "company website", "url", "site", "web"],
            "city": ["city", "town", "locality"],
            "state": ["state", "province", "region", "state province"],
            "country": ["country", "nation"],
            "postalcode": ["zip", "postal code", "postcode", "zip code", "post code"],
            "leadsource": ["source", "lead source", "channel", "origin"],
            "industry": ["industry", "sector", "vertical"],
            "description": ["notes", "note", "comment", "comments", "description"],
            "createddate": ["created", "created date", "create date", "date created", "signup date"],
            "linkedin_url__c": ["linkedin", "linkedin url", "linkedin profile", "li url"],
        },
    }),
    ("pipedrive", {
        "required": ["name"],
        "alternate_key": ["email"],
        "recommended": ["email", "phone", "org_name", "job_title"],
        "fields": {
            "email": ["email", "e mail", "email address", "work email", "emailaddress", "mail"],
            "phone": ["phone", "phone number", "mobile", "mobile number", "telephone", "tel", "cell", "direct phone"],
            "first_name": ["first name", "firstname", "first", "fname", "given name"],
            "last_name": ["last name", "lastname", "last", "lname", "surname", "family name"],
            "name": ["full name", "name", "contact name", "person"],
            "org_name": ["company", "company name", "organization", "organisation", "account", "account name", "employer", "org"],
            "job_title": ["job title", "title", "position", "role"],
            "website": ["website", "domain", "company website", "url", "site", "web"],
            "city": ["city", "town", "locality"],
            "state": ["state", "province", "region"],
            "country": ["country", "nation"],
            "postal_code": ["zip", "postal code", "postcode", "zip code"],
            "linkedin": ["linkedin", "linkedin url", "linkedin profile", "li url"],
            "notes": ["notes", "note", "comment", "comments", "description"],
            "source_name": ["source", "lead source", "channel", "origin"],
        },
    }),
])

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-']+@[A-Za-z0-9](?:[A-Za-z0-9\-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9\-]{0,61}[A-Za-z0-9])?)*\.[A-Za-z]{2,24}$")
ANGLE_RE = re.compile(r"<([^<>]+)>")
SUFFIXES = {"llc", "inc", "ltd", "co", "corp", "plc", "gmbh", "sa", "bv", "pvt", "llp"}

DATE_FORMATS = [
    ("%Y-%m-%d", "iso"), ("%Y/%m/%d", "iso"), ("%Y.%m.%d", "iso"),
    ("%d/%m/%Y", "dmy"), ("%m/%d/%Y", "mdy"), ("%d-%m-%Y", "dmy"), ("%m-%d-%Y", "mdy"),
    ("%d.%m.%Y", "dmy"), ("%m.%d.%Y", "mdy"),
    ("%d %b %Y", "named"), ("%d %B %Y", "named"), ("%b %d %Y", "named"), ("%B %d, %Y", "named"),
    ("%b %d, %Y", "named"), ("%d-%b-%Y", "named"),
]


def compact(text):
    return re.sub(r"[^a-z0-9]+", "", (text or "").lower())


def clean_text(value):
    if value is None:
        return ""
    text = str(value).replace("\u00a0", " ").replace("\ufeff", "")
    return re.sub(r"\s+", " ", text).strip()


def map_headers(headers, targets):
    mapping = OrderedDict()
    used_targets = set()
    unmapped = []
    for header in headers:
        if not header:
            unmapped.append(header)
            continue
        c = compact(header)
        best_field, best_score, best_how = None, 0.0, ""
        for field, synonyms in targets.items():
            for syn in synonyms:
                c_syn = compact(syn)
                if c == c_syn:
                    best_field, best_score, best_how = field, 1.0, "exact synonym"
                    break
                score = difflib.SequenceMatcher(None, c, c_syn).ratio()
                # header like "contact email" or "customer phone" still belongs to the field
                if c_syn and len(c_syn) >= 4 and (c.endswith(c_syn) or c.startswith(c_syn)):
                    score = max(score, 0.86)
                if score > best_score:
                    best_field, best_score, best_how = field, score, f"fuzzy match on '{syn}'"
            if best_score == 1.0:
                break
        if best_field and best_score >= 0.72 and best_field not in used_targets:
            mapping[header] = (best_field, round(best_score, 2), best_how if best_score < 1 else "exact synonym")
            used_targets.add(best_field)
        elif best_field and best_score >= 0.72 and best_field in used_targets:
            mapping[header] = (None, round(best_score, 2), f"duplicate of an already mapped column -> {best_field}")
        else:
            unmapped.append(header)
    return mapping, unmapped


def normalize_email(value):
    raw = clean_text(value)
    if not raw:
        return "", ""
    match = ANGLE_RE.search(raw)
    if match:
        raw = match.group(1)
    raw = raw.replace("mailto:", "").replace(" ", "").strip(" .,;:<>\"'").lower()
    if not EMAIL_RE.match(raw):
        return raw, "invalid email syntax"
    return raw, ""


def normalize_phone(value, default_country="US"):
    raw = clean_text(value)
    if not raw:
        return "", ""
    digits = re.sub(r"\D", "", raw)
    if not digits:
        return "", "no digits in phone"
    if digits.startswith("00"):
        digits = digits[2:]
    elif not raw.strip().startswith("+") and len(digits) == 10:
        digits = "1" + digits
    if len(digits) < 8 or len(digits) > 15:
        return "+" + digits, "implausible phone length"
    return "+" + digits, ""


def parse_date(value, order="mdy"):
    raw = clean_text(value)
    if not raw:
        return "", ""
    if re.fullmatch(r"\d{5}(?:\.\d+)?", raw):
        try:
            serial = float(raw)
            if 20000 < serial < 60000:
                return (dt.date(1899, 12, 30) + dt.timedelta(days=int(serial))).isoformat(), ""
        except ValueError:
            pass
    parts = re.findall(r"\d+", raw)
    numeric = re.fullmatch(r"\s*\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4}\s*", raw)
    if numeric and len(parts) >= 3:
        a, b = int(parts[0]), int(parts[1])
        if a > 12 and b <= 12:
            day, month = a, b
            note = ""
        elif b > 12 and a <= 12:
            month, day = a, b
            note = ""
        else:
            note = "ambiguous day/month; assumed " + ("M/D/Y" if order == "mdy" else "D/M/Y")
            if order == "dmy":
                day, month = a, b
            else:
                month, day = a, b
        year = parts[2]
        year = int(year) + (2000 if len(year) == 2 else 0)
        try:
            return dt.date(year, month, day).isoformat(), note
        except ValueError:
            return raw, "impossible date"
    cleaned = raw
    for fmt, kind in DATE_FORMATS:
        if kind in ("dmy", "mdy"):
            continue
        try:
            parsed = dt.datetime.strptime(cleaned, fmt)
            return parsed.date().isoformat(), ""
        except ValueError:
            continue
    try:
        parsed = dt.datetime.strptime(cleaned, "%Y-%m-%dT%H:%M:%S")
        return parsed.date().isoformat(), ""
    except ValueError:
        pass
    return raw, "unrecognised date format"


def split_name(full_name):
    parts = [p for p in re.split(r"\s+", clean_text(full_name)) if p]
    if not parts:
        return "", ""
    if len(parts) == 1:
        return parts[0], ""
    return parts[0], " ".join(parts[1:])


def main():
    parser = argparse.ArgumentParser(description="CRM Import Preflight")
    parser.add_argument("--input", required=True, help="Path to the contact CSV")
    parser.add_argument("--crm", required=True, choices=list(TARGETS.keys()), help="Target CRM")
    parser.add_argument("--outdir", default="out", help="Folder for outputs")
    parser.add_argument("--country", default="US", help="Default country for phones without a code")
    parser.add_argument("--date-order", default="mdy", choices=["mdy", "dmy"],
                        help="How to read ambiguous dates like 03/04/2026 (default mdy)")
    args = parser.parse_args()

    if not os.path.isfile(args.input):
        print(f"ERROR: input file not found: {args.input}", file=sys.stderr)
        return 2

    config = TARGETS[args.crm]
    target_fields = config["fields"]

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

    headers = [clean_text(h) for h in rows[0]]
    body = rows[1:]
    mapping, unmapped = map_headers(headers, target_fields)

    if not mapping:
        print("ERROR: no column could be mapped to a CRM field. Check the headers and retry.", file=sys.stderr)
        print(f"Columns seen: {', '.join(h for h in headers if h)}", file=sys.stderr)
        return 2

    # reverse: target field -> source index
    field_index = {}
    for idx, header in enumerate(headers):
        if header in mapping and mapping[header][0]:
            field_index[mapping[header][0]] = idx

    def get(row, field):
        idx = field_index.get(field)
        if idx is None or idx >= len(row):
            return ""
        return row[idx]

    os.makedirs(args.outdir, exist_ok=True)
    issues = []
    out_rows = []
    seen = {}
    counts = Counter()
    low_confidence = [h for h, (f, s, how) in mapping.items() if f and s < 1.0]

    for offset, row in enumerate(body):
        row_number = offset + 2
        values = OrderedDict()
        row_issues = []

        if len(row) != len(headers):
            row_issues.append(("row", str(len(row)),
                               f"row has {len(row)} values but the header has {len(headers)}; columns may be shifted",
                               "blocked"))

        email, email_issue = normalize_email(get(row, "email"))
        phone, phone_issue = normalize_phone(get(row, "phone"), args.country)
        first = clean_text(get(row, "firstname") or get(row, "first_name"))
        last = clean_text(get(row, "lastname") or get(row, "last_name"))
        full = clean_text(get(row, "name"))
        company = clean_text(get(row, "company") or get(row, "org_name"))

        if not first and not last and full:
            first, last = split_name(full)
        if not full and (first or last):
            full = f"{first} {last}".strip()

        for field in ("email", "phone", "firstname", "first_name", "lastname", "last_name",
                      "name", "company", "org_name", "jobtitle", "title", "job_title",
                      "website", "city", "state", "country", "zip", "postalcode", "postal_code",
                      "lifecyclestage", "hs_lead_status", "linkedin_url", "linkedin", "linkedin_url__c",
                      "notes", "description", "source", "leadsource", "source_name", "industry"):
            if field in target_fields:
                values[field] = clean_text(get(row, field))

        if "email" in target_fields:
            values["email"] = email
        if "phone" in target_fields:
            values["phone"] = phone
        if "firstname" in target_fields:
            values["firstname"] = first
        if "first_name" in target_fields:
            values["first_name"] = first
        if "lastname" in target_fields:
            values["lastname"] = last
        if "last_name" in target_fields:
            values["last_name"] = last
        if "name" in target_fields:
            values["name"] = full
        if "company" in target_fields:
            values["company"] = company
        if "org_name" in target_fields:
            values["org_name"] = company

        for date_field in ("createdate", "createddate"):
            if date_field in target_fields:
                parsed, note = parse_date(get(row, date_field), args.date_order)
                values[date_field] = parsed
                if note:
                    row_issues.append((date_field, get(row, date_field), note, "warning"))

        if email_issue:
            row_issues.append(("email", email, email_issue, "warning" if email else "blocked"))
        if phone_issue:
            row_issues.append(("phone", phone, phone_issue, "warning"))

        missing = []
        for required in config["required"]:
            value = values.get(required, "")
            if required == "email" and not value and config["alternate_key"]:
                if any(values.get(k) for k in config["alternate_key"]):
                    continue
            if required == "name" and not value:
                value = full
            if not value:
                missing.append(required)
        if missing:
            row_issues.append(("required", "", "missing: " + ", ".join(missing), "blocked"))

        # duplicates
        dup_key = None
        if email and not email_issue:
            dup_key = "email:" + email
        elif phone:
            dup_key = "phone:" + phone
        elif full and company:
            dup_key = "name:" + compact(full) + "|" + compact(company)
        if dup_key:
            if dup_key in seen:
                row_issues.append(("duplicate", "", f"matches row {seen[dup_key]}", "duplicate"))
            else:
                seen[dup_key] = row_number

        for field, value, issue, severity in row_issues:
            issues.append([row_number, field, value, issue, severity])
            counts[severity] += 1

        status = "ready"
        if any(s == "blocked" for _, _, _, s in row_issues):
            status = "blocked"
        elif any(s == "duplicate" for _, _, _, s in row_issues):
            status = "duplicate"
        elif row_issues:
            status = "review"
        counts["rows"] += 1
        counts[status] += 1

        values["_source_row"] = row_number
        values["_preflight_status"] = status
        out_rows.append(values)

    out_fields = [f for f in target_fields if f in field_index] + ["_source_row", "_preflight_status"]
    for needed in ("email", "firstname", "lastname", "name", "company", "org_name"):
        if needed in target_fields and needed not in out_fields:
            out_fields.insert(0, needed)
    # stable unique
    seen_fields = set()
    out_fields = [f for f in out_fields if not (f in seen_fields or seen_fields.add(f))]
    for row in out_rows:
        for field in out_fields:
            row.setdefault(field, "")

    ready_path = os.path.join(args.outdir, "import_ready.csv")
    issues_path = os.path.join(args.outdir, "issues.csv")
    map_path = os.path.join(args.outdir, "field_map.csv")
    summary_path = os.path.join(args.outdir, "summary.md")

    with open(ready_path, "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=out_fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(out_rows)

    with open(issues_path, "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["row", "field", "value", "issue", "severity"])
        writer.writerows(issues)

    with open(map_path, "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["source_column", "crm_field", "confidence", "how"])
        for header in headers:
            if header in mapping:
                field, confidence, how = mapping[header]
                writer.writerow([header, field or "(skipped)", confidence, how])
            else:
                writer.writerow([header, "(unmapped)", 0, "no close match"])

    ready = counts["ready"]
    blocked = counts["blocked"]
    review = counts["review"]
    dupes = counts["duplicate"]
    total = counts["rows"]
    ready_pct = ready / total * 100 if total else 0
    if blocked == 0 and dupes == 0:
        verdict = f"Import-ready. All {total} rows satisfy the {args.crm.title()} requirements after the fixes below."
    elif blocked == 0:
        verdict = f"Import-ready after cleanup. No rows are missing required {args.crm.title()} fields; {dupes} duplicates should be removed first."
    elif ready_pct >= 80:
        verdict = f"Mostly ready. {blocked} rows are blocked and {dupes} are duplicates; fix those and the rest imports."
    elif ready_pct >= 40:
        verdict = f"Half-ready. {blocked} rows cannot be imported to {args.crm.title()} without edits."
    else:
        verdict = f"Not importable yet. {blocked} of {total} rows are missing required {args.crm.title()} fields."

    lines = [
        "# CRM Import Preflight",
        "",
        f"**Target:** {args.crm.title()} · **Verdict:** {verdict}",
        "",
        "## Counts",
        "",
        "| Status | Rows |",
        "| --- | --- |",
        f"| Ready | {ready} |",
        f"| Review (warnings only) | {review} |",
        f"| Blocked (missing required) | {blocked} |",
        f"| Duplicates | {dupes} |",
        f"| Total | {total} |",
        "",
        "## Field map",
        "",
        "| Source column | CRM field | Confidence | Note |",
        "| --- | --- | --- | --- |",
    ]
    for header in headers:
        if header in mapping:
            field, confidence, how = mapping[header]
            lines.append(f"| {header} | {field or 'skipped'} | {confidence} | {how} |")
    if unmapped:
        lines += ["", "**Unmapped columns** (will not be imported): " + ", ".join(h for h in unmapped if h)]

    issue_counter = Counter(i[3] for i in issues)
    lines += ["", "## Most common issues", ""]
    if issue_counter:
        lines.append("| Issue | Count |")
        lines.append("| --- | --- |")
        for issue, count in issue_counter.most_common(8):
            lines.append(f"| {issue} | {count} |")
    else:
        lines.append("No issues found.")

    lines += [
        "",
        "## Required fields for " + args.crm.title(),
        "",
        "- Required: " + ", ".join(config["required"]),
        "- Recommended: " + ", ".join(config["recommended"]),
        "",
        "## Files",
        "",
        f"- Import file: `{ready_path}`",
        f"- Issues: `{issues_path}`",
        f"- Field map: `{map_path}`",
        "",
    ]
    if low_confidence:
        lines.append(f"**Check these mappings before importing:** {', '.join(low_confidence)}")
        lines.append("")
    lines.append("Rows marked `blocked` or `duplicate` are still in the import file so nothing is silently lost; filter on `_preflight_status` before uploading.")
    lines.append("")

    with open(summary_path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines))
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
