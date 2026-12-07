#!/usr/bin/env python3
"""Outbound Performance Diagnoser - find the broken stage in a sequence and prescribe the next test.

Stdlib only. Exits 2 on unusable input.
"""
import argparse
import csv
import os
import re
import sys
from collections import OrderedDict

ALIASES = {
    "sent": ["sent", "sends", "emails sent", "total sent", "volume", "delivered?"],
    "delivered": ["delivered", "deliveries", "inbox", "delivered count"],
    "opened": ["opened", "opens", "unique opens", "open"],
    "clicked": ["clicked", "clicks", "unique clicks"],
    "replied": ["replied", "replies", "reply", "responses", "total replies"],
    "positive_replies": ["positive_replies", "positive replies", "positive", "interested", "positive response"],
    "meetings": ["meetings", "meetings booked", "booked", "demos", "calls booked", "appointments"],
    "step": ["step", "name", "sequence step", "email", "subject", "variant"],
}

BENCHMARKS = OrderedDict([
    ("delivery", (0.95, 1.00, "Delivery rate")),
    ("open", (0.40, 0.60, "Open rate")),
    ("reply", (0.03, 0.08, "Reply rate")),
    ("positive", (0.40, 0.80, "Positive share of replies")),
    ("meeting", (0.01, 0.02, "Meeting rate")),
])

CAUSES = {
    "delivery": [
        "List quality: invalid or role addresses, recently bought data, or no verification step.",
        "Authentication: missing or misaligned SPF, DKIM or DMARC on the sending domain.",
        "Volume and reputation: new domain, sudden ramp, or too many sends per inbox.",
        "Content filtering: shortener links, attachments, image-only mail, or heavy trigger words.",
    ],
    "open": [
        "Subject line does not name a problem the buyer recognises.",
        "Sender name looks like a vendor, so the email is never opened.",
        "Deliverability is quietly routing mail to spam or the promotions tab.",
        "Open tracking is unreliable; confirm with replies before acting.",
    ],
    "reply": [
        "Targeting: the list does not match the problem the offer solves.",
        "Opening line: generic praise or a company fact that any vendor could write.",
        "Offer: the ask is about your product, not a problem they already feel.",
        "Length: the email requires scrolling to find the point.",
    ],
    "positive": [
        "The ask is too large for a first touch (demo or 30 minutes).",
        "The offer attracts the wrong role, so replies are mostly 'not me'.",
        "Qualification is missing, so unqualified interest looks positive.",
    ],
    "meeting": [
        "CTA is a question, not a choice of two times.",
        "Calendar friction: booking link broken, timezone wrong, or no link at all.",
        "No follow-up after a positive reply, so interest goes cold.",
        "Sales handoff is slow; replies are answered days later.",
    ],
}

TESTS = {
    "delivery": ("Verify and suppress the bad addresses, then re-check SPF/DKIM/DMARC and cut daily volume by half.", "Delivery rate above 95%"),
    "open": ("Rewrite the subject as a specific problem plus a concrete noun; test 3 variants on the same list.", "Open rate above 40%, confirmed by reply rate"),
    "reply": ("Replace the opening line with one researched observation and restate the problem in the buyer's words; cut the email to under 90 words.", "Reply rate above 3% of delivered"),
    "positive": ("Make the ask smaller: one question instead of a demo, and add one qualifier sentence.", "Positive replies above 40% of replies"),
    "meeting": ("Offer two specific times in the email and include a booking link with the timezone shown.", "Meeting rate above 1% of delivered"),
}

def compact(text):
    return re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()


def clean(value):
    return re.sub(r"\s+", " ", str(value or "").replace("\u00a0", " ")).strip()


def to_int(value):
    text = clean(value).replace(",", "").replace("%", "")
    match = re.search(r"-?\d+(?:\.\d+)?", text)
    if not match:
        return 0
    number = float(match.group(0))
    return int(round(number))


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


def rate(numerator, denominator):
    return numerator / denominator if denominator else 0.0


def main():
    parser = argparse.ArgumentParser(description="Outbound Performance Diagnoser")
    parser.add_argument("--input", required=True, help="Metrics CSV")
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
        rows = [r for r in csv.reader(handle, dialect) if any((c or "").strip() for c in r)]
    if len(rows) < 2:
        print("ERROR: no data rows found.", file=sys.stderr)
        return 2

    headers = [clean(h) for h in rows[0]]
    cols = map_headers(headers)
    required = [f for f in ("sent",) if f not in cols]
    if required:
        print(f"ERROR: missing required column(s): {', '.join(required)}. Columns seen: {', '.join(headers)}", file=sys.stderr)
        return 2

    def val(row, field):
        idx = cols.get(field)
        if idx is None or idx >= len(row):
            return 0
        return to_int(row[idx])

    steps = []
    for offset, row in enumerate(rows[1:]):
        label = clean(row[cols["step"]]) if "step" in cols and cols["step"] < len(row) else f"Step {offset + 1}"
        sent = val(row, "sent")
        delivered = val(row, "delivered") or sent
        opened = val(row, "opened")
        replied = val(row, "replied")
        positive = val(row, "positive_replies")
        meetings = val(row, "meetings")
        steps.append({"label": label or f"Step {offset + 1}", "sent": sent, "delivered": delivered,
                      "opened": opened, "replied": replied, "positive": positive, "meetings": meetings})

    total = {k: sum(s[k] for s in steps) for k in ("sent", "delivered", "opened", "replied", "positive", "meetings")}
    observed = {
        "delivery": rate(total["delivered"], total["sent"]),
        "open": rate(total["opened"], total["delivered"]),
        "reply": rate(total["replied"], total["delivered"]),
        "positive": rate(total["positive"], total["replied"]),
        "meeting": rate(total["meetings"], total["delivered"]),
    }

    shortfall = OrderedDict()
    for stage, (low, high, _) in BENCHMARKS.items():
        shortfall[stage] = max(0.0, (low - observed[stage]) / low) if low else 0.0
    # walk the funnel in order: an upstream stage caps everything below it
    bottleneck = None
    for stage in ("delivery", "reply", "positive", "meeting"):
        if shortfall[stage] > 0.10:
            bottleneck = stage
            break
    if bottleneck is None and shortfall["open"] > 0.10:
        bottleneck = "open"

    small_sample = total["sent"] < 200
    lines = [
        "# Outbound Performance Diagnosis",
        "",
    ]
    if small_sample:
        lines += [f"**Small sample warning:** {total['sent']} sends is too few to diagnose. Collect at least 200 before changing the sequence.", ""]

    if bottleneck:
        lost = (BENCHMARKS[bottleneck][0] - observed[bottleneck]) * total["delivered"]
        lines += [
            f"**Verdict:** the bottleneck is **{BENCHMARKS[bottleneck][2].lower()}** at {observed[bottleneck]*100:.1f}% "
            f"against a {BENCHMARKS[bottleneck][0]*100:.0f}% floor. Closing the gap is worth about {max(0, int(lost))} more replies or down-funnel actions per {total['delivered']} delivered.",
            "",
        ]
    else:
        lines += ["**Verdict:** no stage is clearly below benchmark. The sequence is working; the limit is volume or list size, not copy.", ""]

    lines += [
        "## Funnel",
        "",
        "| Stage | Count | Rate | Benchmark | Gap |",
        "| --- | --- | --- | --- | --- |",
    ]
    for stage, (low, high, label) in BENCHMARKS.items():
        count = {"delivery": total["delivered"], "open": total["opened"], "reply": total["replied"],
                 "positive": total["positive"], "meeting": total["meetings"]}[stage]
        gap = observed[stage] - low
        flag = "below" if gap < 0 else "ok"
        lines.append(f"| {label} | {count} | {observed[stage]*100:.1f}% | {low*100:.0f}-{high*100:.0f}% | {flag} ({gap*100:+.1f} pts) |")

    lines += ["", "## Per step", "", "| Step | Sent | Delivered | Replied | Meetings | Reply rate |", "| --- | --- | --- | --- | --- | --- |"]
    for s in steps:
        lines.append(f"| {s['label']} | {s['sent']} | {s['delivered']} | {s['replied']} | {s['meetings']} | {rate(s['replied'], s['delivered'])*100:.1f}% |")

    if bottleneck:
        lines += ["", "## Likely causes", ""]
        for cause in CAUSES[bottleneck]:
            lines.append(f"- {cause}")
        lines += ["", "## Next test", "", f"{TESTS[bottleneck][0]}", "", f"**Target:** {TESTS[bottleneck][1]}.", ""]
        lines += ["## Do not test yet", ""]
        for stage in ("delivery", "open", "reply", "positive", "meeting"):
            if stage != bottleneck and shortfall[stage] <= 0.10:
                continue
            if stage != bottleneck:
                lines.append(f"- **{BENCHMARKS[stage][2]}** is also below benchmark ({observed[stage]*100:.1f}%). Fix {BENCHMARKS[bottleneck][2].lower()} first; changing two stages at once hides which one worked.")
        if len(lines) and lines[-1] == "":
            lines.pop()
    else:
        lines += ["", "## Next test", "", "Scale the list or volume by 25% and watch whether rates hold. If reply rate drops as volume rises, the problem is list quality, not copy.", ""]

    lines += ["", "## Notes", "",
              "- Opens are indicative only: privacy proxies and image blocking distort them.",
              "- Rates are computed from raw counts, not from any rate column in the file.",
              "- Benchmarks are general cold-outbound ranges, not industry benchmarks.", ""]

    os.makedirs(args.outdir, exist_ok=True)
    report_path = os.path.join(args.outdir, "report.md")
    with open(report_path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines))
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
