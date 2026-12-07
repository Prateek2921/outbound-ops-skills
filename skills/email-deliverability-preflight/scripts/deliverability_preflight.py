#!/usr/bin/env python3
"""Email Deliverability Preflight - score outbound copy for spam risk and check domain auth.

Stdlib only for copy analysis. Live DNS checks are optional (dnspython).
"""
import argparse
import json
import os
import re
import sys
from collections import OrderedDict

HIGH_RISK = [
    "act now", "act immediately", "apply now", "buy now", "call now", "click below",
    "click here", "do it today", "don't delete", "expires today", "free money",
    "guaranteed", "guarantee", "instant", "limited time", "make money", "no obligation",
    "order now", "risk-free", "risk free", "special promotion", "this isn't spam",
    "this is not spam", "urgent", "why pay more", "100% free", "100% satisfied",
    "cash bonus", "double your", "earn extra cash", "eliminate debt", "lower your bills",
    "million dollars", "no credit check", "no fees", "no strings attached", "once in a lifetime",
    "promise you", "satisfaction guaranteed", "unsecured credit", "winner", "you have been selected",
    "congratulations you", "final notice", "last chance", "only today",
]

MEDIUM_RISK = [
    "amazing", "as seen on", "bargain", "best price", "bonus", "cheap", "click",
    "compare", "credit", "deal", "discount", "exclusive", "free", "gift", "incredible",
    "info you requested", "investment", "offer", "opportunity", "opt in", "please read",
    "promotion", "quote", "save", "solution", "special", "trial", "unlimited",
    "what are you waiting for", "while supplies last", "winner",
]

SHORTENERS = {
    "bit.ly", "tinyurl.com", "t.co", "goo.gl", "ow.ly", "buff.ly", "is.gd",
    "cutt.ly", "rebrand.ly", "shorturl.at", "rb.gy", "s.id", "lnkd.in", "t.ly",
}

FREE_MAIL = {
    "gmail.com", "googlemail.com", "outlook.com", "hotmail.com", "yahoo.com",
    "aol.com", "icloud.com", "protonmail.com", "gmx.com", "mail.com", "zoho.com",
}

ADDRESS_RE = re.compile(
    r"\b\d{1,6}\s+[A-Za-z0-9.\-]+(?:\s+[A-Za-z0-9.\-]+)*\s+"
    r"(?:street|st|avenue|ave|road|rd|boulevard|blvd|drive|dr|lane|ln|way|court|ct|place|pl|parkway|pkwy)\b"
    r"|\bsuite\s+\d+|\bste\.?\s+\d+|\bp\.?\s?o\.?\s?box\s+\d+",
    re.I,
)
UNSUB_RE = re.compile(r"unsubscribe|opt[\s\-]?out|email preferences|manage preferences|update your preferences", re.I)
IMG_RE = re.compile(r"<img\b[^>]*>", re.I)
ANCHOR_RE = re.compile(r"<a\b[^>]*href=[\"']([^\"']+)[\"'][^>]*>(.*?)</a>", re.I | re.S)
URL_RE = re.compile(r"https?://[^\s<>\"')]+|www\.[^\s<>\"')]+", re.I)
TAG_RE = re.compile(r"<[^>]+>")
EMOJI_RE = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]")
VOWELS = "aeiouy"


def strip_html(html):
    text = re.sub(r"<(script|style)\b.*?</\1>", " ", html, flags=re.I | re.S)
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
    text = re.sub(r"</p>", "\n\n", text, flags=re.I)
    text = TAG_RE.sub(" ", text)
    text = re.sub(r"&nbsp;", " ", text)
    text = re.sub(r"&amp;", "&", text)
    text = re.sub(r"&[a-z]+;", " ", text)
    return re.sub(r"[ \t]+", " ", text).strip()


def syllables(word):
    word = re.sub(r"[^a-z]", "", word.lower())
    if not word:
        return 0
    if len(word) <= 3:
        return 1
    word = re.sub(r"(?:[^laeiouy]es|ed|[^laeiouy]e)$", "", word)
    word = re.sub(r"^y", "", word)
    return max(1, len(re.findall(r"[aeiouy]{1,2}", word)))


def flesch(text):
    sentences = max(1, len(re.findall(r"[.!?]+", text)))
    words = re.findall(r"[A-Za-z']+", text)
    if not words:
        return 0.0, 0
    syl = sum(syllables(w) for w in words)
    score = 206.835 - 1.015 * (len(words) / sentences) - 84.6 * (syl / len(words))
    return round(max(0.0, min(100.0, score)), 1), len(words)


def domain_of(url):
    url = re.sub(r"^https?://", "", url.strip().lower())
    url = url.split("/")[0].split("?")[0].split("#")[0]
    if url.startswith("www."):
        url = url[4:]
    return url


def dns_check(domain, selector):
    try:
        import dns.resolver  # type: ignore
    except Exception:
        return None

    out = OrderedDict()
    try:
        spf = [str(r).strip('"') for r in dns.resolver.resolve(domain, "TXT")]
        spf = [s for s in spf if s.lower().startswith("v=spf1")]
        out["spf"] = spf[0] if spf else None
    except Exception:
        out["spf"] = None
    try:
        dmarc = [str(r).strip('"') for r in dns.resolver.resolve("_dmarc." + domain, "TXT")]
        dmarc = [s for s in dmarc if s.lower().startswith("v=dmarc1")]
        out["dmarc"] = dmarc[0] if dmarc else None
    except Exception:
        out["dmarc"] = None
    if selector:
        try:
            dkim = [str(r).strip('"') for r in dns.resolver.resolve(f"{selector}._domainkey.{domain}", "TXT")]
            out["dkim"] = dkim[0] if dkim else None
        except Exception:
            out["dkim"] = None
    else:
        out["dkim"] = None
    return out


def main():
    parser = argparse.ArgumentParser(description="Email Deliverability Preflight")
    parser.add_argument("--subject", default="", help="Subject line")
    parser.add_argument("--body", default="", help="Body copy inline")
    parser.add_argument("--body-file", default="", help="Path to a body file (txt or html)")
    parser.add_argument("--domain", required=True, help="Sending domain, e.g. mail.acme.com")
    parser.add_argument("--dkim-selector", default="", help="DKIM selector, e.g. 'google' or 's1'")
    parser.add_argument("--dns", action="store_true", help="Do live SPF/DMARC/DKIM lookups")
    parser.add_argument("--outdir", default="out", help="Folder for outputs")
    args = parser.parse_args()

    body = args.body
    if args.body_file:
        if not os.path.isfile(args.body_file):
            print(f"ERROR: body file not found: {args.body_file}", file=sys.stderr)
            return 2
        with open(args.body_file, "r", encoding="utf-8-sig") as handle:
            body = handle.read()
    if not body.strip():
        print("ERROR: no body copy. Pass --body or --body-file.", file=sys.stderr)
        return 2

    subject = args.subject.strip()
    domain = domain_of(args.domain)
    is_html = bool(re.search(r"<[a-z][\s\S]*>", body, re.I))
    text = strip_html(body) if is_html else body
    words = re.findall(r"[A-Za-z0-9']+", text)
    word_count = max(1, len(words))
    lower = text.lower()

    findings = []

    def add(area, severity, title, detail, fix):
        points = {"critical": 25, "high": 12, "medium": 6, "low": 2}[severity]
        findings.append(OrderedDict([
            ("area", area), ("severity", severity), ("title", title),
            ("detail", detail), ("fix", fix), ("points", points),
        ]))

    # ---------------- subject line
    if not subject:
        add("subject", "high", "No subject line", "The email has no subject.", "Add a short, specific subject.")
    else:
        if len(subject) > 70:
            add("subject", "high", "Subject too long", f"{len(subject)} characters; mobile clients cut around 45.", "Keep it under 45 characters.")
        elif len(subject) > 45:
            add("subject", "low", "Subject may truncate on mobile", f"{len(subject)} characters.", "Trim to 45 or fewer characters.")
        caps = [w for w in re.findall(r"[A-Za-z]{3,}", subject) if w.isupper()]
        if caps:
            add("subject", "high", "Subject uses ALL CAPS", f"Capitalised words: {', '.join(caps[:5])}.", "Use sentence case.")
        if re.search(r"[!?]{2,}", subject):
            add("subject", "medium", "Repeated punctuation in subject", "Multiple exclamation or question marks.", "Use one or none.")
        if re.match(r"^\s*(re|fwd|fw)\s*:", subject, re.I):
            add("subject", "high", "Fake reply or forward prefix", "Pretending to be an existing thread gets filtered and annoys buyers.", "Remove the fake prefix.")
        emoji = EMOJI_RE.findall(subject)
        if len(emoji) > 1:
            add("subject", "medium", "Too many emoji", f"{len(emoji)} emoji in the subject.", "Use at most one, or none.")

    # ---------------- trigger words
    for phrase in HIGH_RISK:
        if phrase in lower:
            add("copy", "high", "High-risk phrase", f"Found: \"{phrase}\".", f"Remove or replace \"{phrase}\".")
    medium_hits = [p for p in MEDIUM_RISK if p in lower]
    if len(medium_hits) >= 3:
        add("copy", "high", "Cluster of medium-risk words", f"Found: {', '.join(sorted(set(medium_hits))[:6])}.", "Cut most of them; one is fine, a cluster is a pattern.")

    # ---------------- formatting
    loud = [w for w in re.findall(r"\b[A-Z]{3,}\b", text) if w not in {"OK", "CEO", "CTO", "CFO", "ROI", "API", "USA", "GDPR", "CCPA", "CRM", "Q1", "Q2", "Q3", "Q4"}]
    if len(loud) >= 3:
        add("formatting", "high", "Shouting in the body", f"ALL-CAPS words: {', '.join(loud[:6])}.", "Use normal case; bold one phrase instead.")
    if text.count("!") >= 3:
        add("formatting", "medium", "Exclamation overuse", f"{text.count('!')} exclamation marks.", "Keep it to one.")
    if word_count > 400:
        add("formatting", "low", "Long email", f"{word_count} words.", "Cold email works best under 150 words.")

    # ---------------- links
    urls = URL_RE.findall(body)
    anchors = []
    if is_html:
        anchors = [(h, strip_html(a).strip()) for h, a in ANCHOR_RE.findall(body)]
    link_count = max(len(urls), len(anchors))
    ratio = link_count / max(1, word_count / 120.0)
    if link_count == 0:
        add("links", "medium", "No link in the email", "Pure text is fine, but there is no destination for an interested buyer.", "Add one link to the offer or booking page.")
    if link_count > 3:
        add("links", "high", "Too many links", f"{link_count} links in {word_count} words.", "Keep it to one or two links.")
    if link_count >= 2 and ratio > 1.5:
        add("links", "medium", "Link-heavy copy", f"{link_count} links for {word_count} words.", "Add context or cut links.")
    for url in urls:
        host = domain_of(url)
        if host in SHORTENERS:
            add("links", "high", "URL shortener", f"Shortened link: {url}.", "Use your real sending domain.")
        if host in FREE_MAIL:
            add("links", "medium", "Link points to a free mail domain", url, "Link to a real website or booking page.")
    for href, label in anchors:
        href_host = domain_of(href)
        label_host = domain_of(label)
        if label_host and "." in label_host and label_host != href_host and label_host not in ("example.com",):
            add("links", "high", "Link text hides a different domain", f"Text shows {label_host} but leads to {href_host}.", "Make the visible text match the destination.")
        if label_host and label_host == href_host:
            add("links", "low", "Naked URL as link text", f"{label_host} is shown as raw text.", "Use descriptive anchor text.")

    # ---------------- images
    if is_html:
        images = len(IMG_RE.findall(body))
        if images and word_count < 80:
            add("formatting", "high", "Image-heavy email", f"{images} images for {word_count} words.", "Add real text; keep at least 60% text.")
        if images and not text.strip():
            add("formatting", "critical", "Image-only email", "No readable text outside images.", "Add a plain-text version of the message.")

    # ---------------- compliance
    if not UNSUB_RE.search(text) and not UNSUB_RE.search(body):
        add("compliance", "critical", "No unsubscribe link", "Recipients need a working opt-out.", "Add a one-click unsubscribe link.")
    if not ADDRESS_RE.search(text):
        add("compliance", "medium", "No physical mailing address", "CAN-SPAM requires a postal address in commercial email.", "Add your company address in the footer.")
    if not is_html:
        add("compliance", "low", "No HTML version", "Only plain text was provided.", "Send multipart: plain text plus HTML.")

    if domain in FREE_MAIL:
        add("authentication", "critical", "Sending from a free mailbox", f"{domain} is a consumer provider, not a sending domain.", "Send from a domain you own, with SPF, DKIM and DMARC.")

    # ---------------- authentication
    auth = OrderedDict()
    if args.dns:
        live = dns_check(domain, args.dkim_selector)
        if live is None:
            auth["note"] = "dnspython is not installed, so live DNS checks were skipped."
        else:
            auth.update(live)
    else:
        auth["note"] = "Live DNS checks were not requested. Verify each record below."

    spf = auth.get("spf")
    if args.dns and auth.get("spf") is not None:
        if not spf:
            add("authentication", "critical", "No SPF record", f"No v=spf1 TXT record on {domain}.", f"Publish an SPF record for {domain}.")
        elif re.search(r"[+?]all\s*$", spf):
            add("authentication", "high", "Permissive SPF", f"Record ends with +all or ?all: {spf}", "End with -all or ~all.")
        elif spf.count("v=spf1") > 1:
            add("authentication", "high", "Multiple SPF records", "More than one v=spf1 record breaks SPF.", "Merge them into one.")
    dmarc = auth.get("dmarc")
    if args.dns and auth.get("dmarc") is not None:
        if not dmarc:
            add("authentication", "high", "No DMARC record", f"No _dmarc.{domain} TXT record.", "Publish a DMARC record starting at p=none, then move to quarantine.")
        elif "p=none" in dmarc.lower():
            add("authentication", "low", "DMARC is monitor-only", dmarc, "Move to p=quarantine once reports look clean.")

    # ---------------- score
    deductions = sum(f["points"] for f in findings)
    score = max(0, min(100, 100 - deductions))
    if score >= 85:
        verdict = "SEND"
    elif score >= 60:
        verdict = "FIX FIRST"
    else:
        verdict = "DO NOT SEND"

    areas = OrderedDict((a, 0) for a in ("subject", "copy", "formatting", "links", "compliance", "authentication"))
    for f in findings:
        areas[f["area"]] = areas.get(f["area"], 0) + f["points"]

    ease, _ = flesch(text)
    severity_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    findings.sort(key=lambda f: (severity_order[f["severity"]], f["area"]))

    os.makedirs(args.outdir, exist_ok=True)
    report_path = os.path.join(args.outdir, "report.md")
    json_path = os.path.join(args.outdir, "findings.json")

    lines = [
        "# Email Deliverability Preflight",
        "",
        f"**Verdict:** {verdict} - **Score:** {score}/100",
        "",
        f"Sending domain: `{domain}` | Subject length: {len(subject)} | Body: {word_count} words | Links: {link_count}",
        "",
        "## Score breakdown",
        "",
        "| Area | Points deducted |",
        "| --- | --- |",
    ]
    for area, pts in areas.items():
        lines.append(f"| {area.title()} | {pts} |")
    lines += ["", "## Findings", ""]
    if findings:
        lines.append("| Severity | Area | Finding | Fix |")
        lines.append("| --- | --- | --- | --- |")
        for f in findings:
            lines.append(f"| {f['severity'].upper()} | {f['area']} | {f['title']}: {f['detail']} | {f['fix']} |")
    else:
        lines.append("No risk factors found. The copy is clean; deliverability now depends on list quality and domain reputation.")

    lines += ["", "## Authentication checklist", ""]
    if args.dns and auth.get("note"):
        lines.append(f"_{auth['note']}_")
        lines.append("")
    lines += [
        "| Record | Status | What to publish |",
        "| --- | --- | --- |",
    ]
    if args.dns and "note" not in auth:
        lines.append(f"| SPF | {'PASS' if spf else 'FAIL'} | `v=spf1 include:_spf.provider.com -all` |")
        lines.append(f"| DMARC | {'PASS' if dmarc else 'FAIL'} | `v=DMARC1; p=quarantine; rua=mailto:dmarc@yourdomain.com` |")
        lines.append(f"| DKIM | {'PASS' if auth.get('dkim') else 'CHECK'} | Ask your ESP for the selector record |")
    else:
        lines += [
            "| SPF | CHECK | `v=spf1 include:_spf.your-email-provider.com -all` (one record only) |",
            "| DKIM | CHECK | Your provider gives `selector._domainkey.domain` TXT |",
            "| DMARC | CHECK | `v=DMARC1; p=quarantine; rua=mailto:dmarc@yourdomain.com` |",
            "| Return-Path | CHECK | Must align with the visible From domain |",
            "| PTR / rDNS | CHECK | Sending IP resolves to your domain |",
            "| Blocklist | CHECK | Look up the sending IP on a public blocklist |",
        ]

    lines += [
        "",
        "## Readability",
        "",
        f"Flesch reading ease: {ease} (60-70 is plain English; below 30 is hard work).",
        "",
        "## Single biggest win",
        "",
    ]
    if findings:
        top = findings[0]
        lines.append(f"Fix the **{top['severity']}** issue first: {top['title'].lower()} - {top['fix']}")
    else:
        lines.append("Nothing to fix. Test list quality and sending volume next.")
    lines.append("")

    with open(report_path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines))
    with open(json_path, "w", encoding="utf-8") as handle:
        json.dump({"score": score, "verdict": verdict, "findings": findings, "auth": auth}, handle, indent=2)

    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
