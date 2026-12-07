#!/usr/bin/env python3
"""Lead List Preflight - normalize, validate and de-duplicate a lead CSV.

Stdlib only. Exits 2 on unusable input.
"""
import argparse
import csv
import os
import re
import sys
from collections import Counter, OrderedDict

# ---------------------------------------------------------------- constants

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-']+@[A-Za-z0-9](?:[A-Za-z0-9\-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9\-]{0,61}[A-Za-z0-9])?)*\.[A-Za-z]{2,24}$")
ANGLE_RE = re.compile(r"<([^<>]+)>")
EXTLESS_RE = re.compile(r"^\D*(\d[\d\s().\-]{5,})\D*$")

SYNONYMS = {
    "email": ["email", "e-mail", "email address", "work email", "business email", "emailaddress", "mail", "e_mail", "primary email"],
    "phone": ["phone", "phone number", "mobile", "mobile number", "cell", "telephone", "tel", "direct phone", "work phone", "phonenumber"],
    "first_name": ["first name", "firstname", "first", "fname", "given name", "givenname"],
    "last_name": ["last name", "lastname", "last", "lname", "surname", "family name"],
    "full_name": ["name", "full name", "fullname", "contact name", "contact", "person"],
    "company": ["company", "company name", "organization", "organisation", "org", "account", "account name", "employer", "business"],
    "domain": ["domain", "website", "company website", "url", "site", "web"],
    "job_title": ["title", "job title", "position", "role", "seniority"],
    "linkedin_url": ["linkedin", "linkedin url", "linkedin profile", "li url", "profile url"],
}

ROLE_PREFIXES = {
    "info", "sales", "support", "admin", "administrator", "hello", "contact", "team",
    "billing", "accounts", "accounting", "noreply", "no-reply", "donotreply", "postmaster",
    "webmaster", "marketing", "hr", "jobs", "careers", "office", "enquiries", "enquiry",
    "inquiries", "help", "service", "customerservice", "orders", "pr", "press", "legal",
    "finance", "partners", "partnerships", "events", "newsletter", "unsubscribe",
}

DISPOSABLE = {
    "mailinator.com", "guerrillamail.com", "10minutemail.com", "tempmail.com", "temp-mail.org",
    "throwam.com", "yopmail.com", "trashmail.com", "sharklasers.com", "getnada.com",
    "dispostable.com", "fakeinbox.com", "maildrop.cc", "mintemail.com", "spamgourmet.com",
    "mohmal.com", "emailondeck.com", "burnermail.io", "tempail.com", "mailnesia.com",
}

TYPO_DOMAINS = {
    "gmial.com": "gmail.com", "gmai.com": "gmail.com", "gmil.com": "gmail.com",
    "gmail.co": "gmail.com", "gmail.con": "gmail.com", "gmail.cm": "gmail.com",
    "gnail.com": "gmail.com", "gamil.com": "gmail.com", "gmaill.com": "gmail.com",
    "gmail.comm": "gmail.com", "gmailcom": "gmail.com",
    "yaho.com": "yahoo.com", "yahoo.co": "yahoo.com", "yahooo.com": "yahoo.com",
    "yahoo.con": "yahoo.com", "yhaoo.com": "yahoo.com",
    "hotmai.com": "hotmail.com", "hotmail.co": "hotmail.com", "hotmail.con": "hotmail.com",
    "homail.com": "hotmail.com", "hotmal.com": "hotmail.com",
    "outlok.com": "outlook.com", "outlook.co": "outlook.com", "outllok.com": "outlook.com",
    "icloud.co": "icloud.com", "iclod.com": "icloud.com",
    "aol.co": "aol.com", "protonmai.com": "protonmail.com",
}

COUNTRY_CODES = {
    "US": "1", "CA": "1", "GB": "44", "UK": "44", "IN": "91", "AU": "61", "NZ": "64",
    "DE": "49", "FR": "33", "ES": "34", "IT": "39", "NL": "31", "BE": "32", "SE": "46",
    "NO": "47", "DK": "45", "FI": "358", "IE": "353", "CH": "41", "AT": "43", "PT": "351",
    "PL": "48", "CZ": "420", "SG": "65", "MY": "60", "ID": "62", "PH": "63", "TH": "66",
    "VN": "84", "JP": "81", "KR": "82", "CN": "86", "HK": "852", "TW": "886", "AE": "971",
    "SA": "966", "IL": "972", "ZA": "27", "NG": "234", "KE": "254", "EG": "20", "BR": "55",
    "MX": "52", "AR": "54", "CL": "56", "CO": "57", "PE": "51",
}

# national significant number length ranges (excluding country code)
NATIONAL_LENGTHS = {
    "1": (10, 10), "44": (9, 10), "91": (10, 10), "61": (9, 9), "64": (8, 10),
    "49": (6, 11), "33": (9, 9), "34": (9, 9), "39": (9, 11), "31": (9, 9),
    "32": (8, 9), "46": (7, 10), "47": (8, 8), "45": (8, 8), "358": (6, 10),
    "353": (7, 9), "41": (9, 9), "43": (7, 11), "351": (9, 9), "48": (9, 9),
    "420": (9, 9), "65": (8, 8), "60": (7, 10), "62": (8, 12), "63": (10, 10),
    "66": (8, 9), "84": (9, 10), "81": (9, 10), "82": (9, 10), "86": (11, 11),
    "852": (8, 8), "886": (9, 9), "971": (8, 9), "966": (9, 9), "972": (8, 9),
    "27": (9, 9), "234": (7, 10), "254": (9, 9), "20": (9, 10), "55": (10, 11),
    "52": (10, 10), "54": (10, 11), "56": (9, 9), "57": (10, 10), "51": (8, 9),
}

EMOJI_RE = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200D]")
BRACKET_RE = re.compile(r"\[[^\]]*\]|\([^)]*(?:via|source|import|list)[^)]*\)", re.I)


def clean_text(value):
    if value is None:
        return ""
    text = str(value).replace("\u00a0", " ").replace("\ufeff", "")
    text = EMOJI_RE.sub(" ", text)
    text = BRACKET_RE.sub(" ", text)
    return re.sub(r"\s+", " ", text).strip()


def looks_upper(text):
    letters = [c for c in text if c.isalpha()]
    return len(letters) >= 2 and all(c.isupper() for c in letters)


def title_case_name(text):
    text = clean_text(text)
    if not text:
        return ""
    if looks_upper(text) or text.islower():
        parts = []
        for token in text.split(" "):
            if "-" in token:
                parts.append("-".join(p[:1].upper() + p[1:].lower() for p in token.split("-")))
            elif "'" in token:
                parts.append("'".join(p[:1].upper() + p[1:].lower() for p in token.split("'")))
            else:
                parts.append(token[:1].upper() + token[1:].lower())
        text = " ".join(parts)
    return text


def normalize_header(header):
    key = re.sub(r"[^a-z0-9]+", " ", (header or "").lower()).strip()
    compact = re.sub(r"[^a-z0-9]+", "", (header or "").lower())
    for field, options in SYNONYMS.items():
        if key in options or compact in [re.sub(r"[^a-z0-9]+", "", o) for o in options]:
            return field
    # prefix / substring fallback, longest option first
    best = None
    for field, options in SYNONYMS.items():
        for option in sorted(options, key=len, reverse=True):
            opt_compact = re.sub(r"[^a-z0-9]+", "", option)
            if key == option or key.startswith(option + " ") or key.endswith(" " + option):
                if best is None or len(option) > len(best[1]):
                    best = (field, option)
            elif compact and opt_compact and (compact == opt_compact or compact.endswith(opt_compact)):
                if best is None or len(option) > len(best[1]):
                    best = (field, option)
    return best[0] if best else None


def map_headers(headers):
    mapping = {}
    used = set()
    for idx, header in enumerate(headers):
        field = normalize_header(header)
        if field and field not in used:
            mapping[field] = idx
            used.add(field)
        elif field:
            # keep the first match, record extras as unmapped
            pass
    unmapped = [h for i, h in enumerate(headers) if h and h not in [
        headers[j] for j in mapping.values()]]
    return mapping, unmapped


def get(row, mapping, field):
    idx = mapping.get(field)
    if idx is None or idx >= len(row):
        return ""
    return row[idx]


def normalize_email(value):
    raw = clean_text(value)
    if not raw:
        return "", "missing", "no email"
    match = ANGLE_RE.search(raw)
    if match:
        raw = match.group(1)
    raw = raw.replace("mailto:", "").replace(" ", "").strip(" .,;:<>\"'")
    raw = raw.lower()
    if raw.count("@") != 1:
        return raw, "invalid", "not exactly one @"
    local, domain = raw.split("@")
    if not local:
        return raw, "invalid", "empty local part"
    if not EMAIL_RE.match(raw):
        return raw, "invalid", "fails email syntax"
    if domain in TYPO_DOMAINS:
        return raw, "invalid", f"likely typo of {TYPO_DOMAINS[domain]}"
    if domain in DISPOSABLE:
        return raw, "risky", "disposable email domain"
    if local in ROLE_PREFIXES or local.split("+")[0] in ROLE_PREFIXES:
        return raw, "risky", "role account, not a named person"
    if len(local) > 64:
        return raw, "invalid", "local part longer than 64 characters"
    if domain.endswith(".local") or domain.endswith(".test") or domain.endswith(".invalid"):
        return raw, "invalid", "reserved test domain"
    if domain in ("example.com", "example.org", "example.net"):
        return raw, "risky", "example/test domain, not a real inbox"
    return raw, "valid", ""


def normalize_phone(value, default_country):
    raw = clean_text(value)
    if not raw:
        return "", "missing", "no phone"
    ext = ""
    ext_match = re.search(r"(?:ext\.?|extension|x)\s*(\d{1,6})\s*$", raw, re.I)
    if ext_match:
        ext = ext_match.group(1)
        raw = raw[:ext_match.start()]
    digits = re.sub(r"\D", "", raw)
    if not digits:
        return "", "invalid", "no digits"
    if digits.startswith("00"):
        digits = digits[2:]
        international = True
    else:
        international = raw.strip().startswith("+")
    country = COUNTRY_CODES.get((default_country or "").upper(), "1")
    if not international:
        if digits.startswith("0"):
            digits = digits[1:]
        if len(digits) <= 11 and not digits.startswith(country):
            digits = country + digits
        elif len(digits) <= 11 and digits.startswith(country):
            pass
    if len(digits) < 8:
        return "+" + digits if digits else "", "invalid", "too short for an international number"
    if len(digits) > 15:
        return "+" + digits, "invalid", "longer than the 15-digit E.164 maximum"
    cc = None
    for code in sorted(COUNTRY_CODES.values(), key=len, reverse=True):
        if digits.startswith(code):
            cc = code
            break
    if cc and cc in NATIONAL_LENGTHS:
        national = digits[len(cc):]
        low, high = NATIONAL_LENGTHS[cc]
        if not (low <= len(national) <= high):
            return "+" + digits, "risky", f"unusual length for country code +{cc}"
    if len(set(digits)) == 1:
        return "+" + digits, "invalid", "all digits are the same"
    if digits in "0123456789" or digits in "9876543210":
        return "+" + digits, "invalid", "sequential placeholder number"
    out = "+" + digits + (f" x{ext}" if ext else "")
    return out, "valid", ""


def normalize_domain(email, raw_domain):
    domain = clean_text(raw_domain).lower()
    if domain:
        domain = re.sub(r"^https?://", "", domain)
        domain = domain.split("/")[0].split("?")[0]
        domain = domain[4:] if domain.startswith("www.") else domain
        return domain.strip(".")
    if "@" in email:
        return email.split("@", 1)[1]
    return ""


SUFFIXES = {"llc": "LLC", "inc": "Inc.", "ltd": "Ltd.", "co": "Co.", "corp": "Corp.",
            "plc": "PLC", "gmbh": "GmbH", "sa": "SA", "bv": "BV", "pvt": "Pvt.", "llp": "LLP"}


def normalize_company(text):
    text = clean_text(text)
    if not text:
        return ""
    if looks_upper(text) or text.islower():
        words = []
        for token in text.split(" "):
            word = token[:1].upper() + token[1:].lower()
            bare = token.lower().rstrip(".")
            if bare in SUFFIXES:
                word = SUFFIXES[bare]
            words.append(word)
        text = " ".join(words)
    return text


def split_name(full_name):
    parts = clean_text(full_name).split(" ")
    if not parts or not parts[0]:
        return "", ""
    if len(parts) == 1:
        return parts[0], ""
    return parts[0], " ".join(parts[1:])


def main():
    parser = argparse.ArgumentParser(description="Lead List Preflight")
    parser.add_argument("--input", required=True, help="Path to the lead CSV")
    parser.add_argument("--outdir", default="out", help="Folder for outputs")
    parser.add_argument("--country", default="US", help="Default ISO country for phones without a code")
    args = parser.parse_args()

    if not os.path.isfile(args.input):
        print(f"ERROR: input file not found: {args.input}", file=sys.stderr)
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
        print("ERROR: no data rows found. The file needs a header row and at least one lead.", file=sys.stderr)
        return 2

    headers = [clean_text(h) for h in rows[0]]
    body = rows[1:]
    mapping, unmapped = map_headers(headers)

    if "email" not in mapping and "phone" not in mapping:
        print("ERROR: could not find an email or phone column. Rename the column to 'Email' or 'Phone' and retry.", file=sys.stderr)
        print(f"Columns seen: {', '.join(h for h in headers if h)}", file=sys.stderr)
        return 2

    os.makedirs(args.outdir, exist_ok=True)
    issues = []
    leads = []
    seen_email, seen_phone, seen_name_company = {}, {}, {}
    counts = Counter()

    for offset, row in enumerate(body):
        row_number = offset + 2  # 1-based including header
        email_raw = get(row, mapping, "email")
        phone_raw = get(row, mapping, "phone")
        email, email_status, email_reason = normalize_email(email_raw)
        phone, phone_status, phone_reason = normalize_phone(phone_raw, args.country)

        first = title_case_name(get(row, mapping, "first_name"))
        last = title_case_name(get(row, mapping, "last_name"))
        if not first and not last:
            first, last = (title_case_name(p) for p in split_name(get(row, mapping, "full_name")))
        company = normalize_company(get(row, mapping, "company"))
        domain = normalize_domain(email, get(row, mapping, "domain"))
        title = clean_text(get(row, mapping, "job_title"))
        linkedin = clean_text(get(row, mapping, "linkedin_url"))

        counts["rows"] += 1
        if email_status == "invalid":
            counts["invalid_email"] += 1
        elif email_status == "risky":
            counts["risky_email"] += 1
        if phone_status == "invalid":
            counts["invalid_phone"] += 1
        elif phone_status == "risky":
            counts["risky_phone"] += 1
        if not email and not phone:
            counts["no_contact"] += 1
        if not first and not last:
            counts["no_name"] += 1
        if not company and not domain:
            counts["no_company"] += 1

        if email_status in ("invalid", "risky") and email:
            issues.append([row_number, "email", email_raw, email_reason, email_status, email])
        if phone_status in ("invalid", "risky") and phone:
            issues.append([row_number, "phone", phone_raw, phone_reason, phone_status, phone])
        if not email and not phone:
            issues.append([row_number, "contact", "", "no usable email or phone", "invalid", ""])
        if company and (looks_upper(company) or company.islower()):
            counts["company_case_fixed"] += 1

        duplicate_of = None
        if email and email_status != "invalid":
            if email in seen_email:
                duplicate_of = seen_email[email]
            else:
                seen_email[email] = row_number
        if phone and phone_status != "invalid" and not duplicate_of:
            if phone in seen_phone:
                duplicate_of = seen_phone[phone]
            else:
                seen_phone[phone] = row_number
        if not duplicate_of and (first or last) and company:
            key = f"{first.lower()}|{last.lower()}|{company.lower()}"
            if key in seen_name_company:
                duplicate_of = seen_name_company[key]
            else:
                seen_name_company[key] = row_number
        if duplicate_of:
            counts["duplicates"] += 1
            issues.append([row_number, "duplicate", email or phone, f"matches row {duplicate_of}", "duplicate", f"row {duplicate_of}"])
            continue

        leads.append(OrderedDict([
            ("email", email),
            ("email_status", email_status),
            ("phone_e164", phone),
            ("phone_status", phone_status),
            ("first_name", first),
            ("last_name", last),
            ("company", company),
            ("domain", domain),
            ("job_title", title),
            ("linkedin_url", linkedin),
            ("source_row", row_number),
        ]))

    clean_path = os.path.join(args.outdir, "leads_clean.csv")
    issues_path = os.path.join(args.outdir, "issues.csv")
    summary_path = os.path.join(args.outdir, "summary.md")

    with open(clean_path, "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(leads[0].keys()) if leads else ["email"])
        writer.writeheader()
        writer.writerows(leads)

    with open(issues_path, "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["row", "field", "value", "issue", "severity", "suggestion"])
        writer.writerows(issues)

    safe = sum(1 for l in leads if l["email_status"] == "valid")
    safe_share = (safe / len(leads) * 100) if leads else 0
    if safe_share >= 90:
        verdict = "Strong list. Most rows are upload-ready after a quick review of the exceptions file."
    elif safe_share >= 70:
        verdict = "Usable list with real cleanup debt. Fix the flagged emails before you send."
    elif safe_share >= 40:
        verdict = "Weak list. A large share of rows will bounce or fail to import."
    else:
        verdict = "Unsafe list. Most rows are unusable; re-source before spending anything on outreach."

    issue_counter = Counter(i[3] for i in issues)
    top_issues = issue_counter.most_common(6)
    examples = {}
    for issue in issues:
        examples.setdefault(issue[3], issue[2])

    lines = [
        "# Lead List Preflight Summary",
        "",
        f"**Verdict:** {verdict}",
        "",
        "## Counts",
        "",
        f"- Rows read: {counts['rows']}",
        f"- Unique leads kept: {len(leads)}",
        f"- Duplicates removed: {counts['duplicates']}",
        f"- Valid emails: {safe} ({safe_share:.1f}% of kept rows)",
        f"- Risky emails: {counts['risky_email']}",
        f"- Invalid emails: {counts['invalid_email']}",
        f"- Invalid phones: {counts['invalid_phone']}",
        f"- Rows with no contact method: {counts['no_contact']}",
        f"- Rows with no name: {counts['no_name']}",
        f"- Rows with no company or domain: {counts['no_company']}",
        "",
        "## Top issues",
        "",
    ]
    if top_issues:
        lines.append("| Issue | Count | Example |")
        lines.append("| --- | --- | --- |")
        for reason, count in top_issues:
            example = examples.get(reason, "")
            lines.append(f"| {reason} | {count} | `{example}` |")
    else:
        lines.append("No issues found.")
    lines += [
        "",
        "## Columns",
        "",
        f"- Detected: {', '.join(sorted(mapping)) or 'none'}",
        f"- Unmapped: {', '.join(h for h in unmapped if h) or 'none'}",
        "",
        "## Files",
        "",
        f"- Clean leads: `{clean_path}`",
        f"- Issues: `{issues_path}`",
        "",
        "## Next step",
        "",
    ]
    if counts["invalid_email"] or counts["risky_email"]:
        lines.append("1. Fix or remove the flagged emails in `issues.csv` first; bounced sends damage your domain reputation.")
    if counts["duplicates"]:
        lines.append("2. The clean file already excludes duplicates; spot-check the matches before trusting them.")
    if counts["invalid_phone"]:
        lines.append("3. Phone numbers without a country code were assumed to be " + args.country + "; re-run with `--country` if that is wrong.")
    if safe_share < 90:
        lines.append("4. If this list was purchased, ask the vendor to replace the flagged rows before using it.")
    lines.append("")

    with open(summary_path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines))

    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
