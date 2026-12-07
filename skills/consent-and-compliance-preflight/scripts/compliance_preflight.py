#!/usr/bin/env python3
"""Consent and Compliance Preflight - gap checklist for GDPR, CAN-SPAM and CCPA.

Operational checklist, not legal advice. Exits 2 on unusable input.
"""
import argparse
import json
import os
import sys
from collections import OrderedDict

EEA_UK_CH = {
    "AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR", "DE", "GR", "HU", "IE",
    "IT", "LV", "LT", "LU", "MT", "NL", "PL", "PT", "RO", "SK", "SI", "ES", "SE",
    "IS", "LI", "NO", "GB", "UK", "CH",
    "AUSTRIA", "BELGIUM", "BULGARIA", "CROATIA", "CYPRUS", "CZECHIA", "DENMARK", "ESTONIA",
    "FINLAND", "FRANCE", "GERMANY", "GREECE", "HUNGARY", "IRELAND", "ITALY", "LATVIA",
    "LITHUANIA", "LUXEMBOURG", "MALTA", "NETHERLANDS", "POLAND", "PORTUGAL", "ROMANIA",
    "SLOVAKIA", "SLOVENIA", "SPAIN", "SWEDEN", "ICELAND", "LIECHTENSTEIN", "NORWAY",
    "UNITED KINGDOM", "GREAT BRITAIN", "SWITZERLAND",
}
US_NAMES = {"US", "USA", "UNITED STATES", "UNITED STATES OF AMERICA", "CA-USA"}
CA_NAMES = {"CA", "CALIFORNIA"}

RISK_ORDER = {"blocking": 0, "warning": 1, "ok": 2}


def main():
    parser = argparse.ArgumentParser(description="Consent and Compliance Preflight")
    parser.add_argument("--intake", required=True, help="Intake JSON file")
    parser.add_argument("--outdir", default="out", help="Output folder")
    args = parser.parse_args()

    if not os.path.isfile(args.intake):
        print(f"ERROR: file not found: {args.intake}", file=sys.stderr)
        return 2
    try:
        with open(args.intake, "r", encoding="utf-8-sig") as handle:
            data = json.load(handle)
    except (ValueError, OSError) as exc:
        print(f"ERROR: could not read intake JSON: {exc}", file=sys.stderr)
        return 2
    if not isinstance(data, dict):
        print("ERROR: the intake file must be a JSON object.", file=sys.stderr)
        return 2

    countries = [str(c).strip().upper() for c in data.get("countries", [])]
    gdpr = any(c in EEA_UK_CH for c in countries)
    us = any(c in US_NAMES or c.startswith("US-") for c in countries) or not countries
    ccpa = any(c in CA_NAMES for c in countries)

    findings = []

    def add(framework, item, status, rule, fix):
        findings.append(OrderedDict([("framework", framework), ("item", item),
                                     ("status", status), ("rule", rule), ("fix", fix)]))

    # ---------------- shared facts
    source = str(data.get("list_source", "unknown")).lower()
    basis = str(data.get("consent_basis", "unknown")).lower()
    email_type = str(data.get("email_type", "cold_outreach")).lower()
    collected = [str(f).lower() for f in data.get("data_collected", [])]
    marketing = email_type in ("cold_outreach", "marketing", "newsletter")

    # ---------------- GDPR
    if gdpr:
        if basis in ("opt_in", "legitimate_interest", "contract", "opt_out"):
            add("GDPR", "Lawful basis recorded", "ok", "Art. 6", "Keep the documented basis on file.")
        else:
            add("GDPR", "Lawful basis recorded", "blocking", "Art. 6 requires a lawful basis",
                "Choose legitimate interest for B2B outreach and write a short legitimate-interest assessment (LIA), or switch to an opt-in list.")

        if source in ("inbound", "referral", "event", "partner"):
            add("GDPR", "Data source known", "ok", "Art. 14 transparency", "Record the source and date for each record.")
        elif source == "public_directory":
            add("GDPR", "Data source known", "warning", "Art. 14 transparency",
                "Public directory data still needs a sourced record and a privacy notice reference.")
        else:
            add("GDPR", "Data source known", "blocking", "Art. 14 transparency",
                "Purchased or scraped data without a recorded source cannot support a lawful basis. Get the supplier's source and provenance, or do not send.")

        if data.get("has_unsubscribe") and data.get("honours_opt_outs"):
            add("GDPR", "Opt-out in every message", "ok", "Art. 21 right to object", "Keep the opt-out one-click and unconditional.")
        else:
            add("GDPR", "Opt-out in every message", "blocking", "Art. 21 right to object",
                "Add a working opt-out to every email and suppress it across all systems, not just the sending tool.")

        if collected and set(collected) <= {"email", "company", "title", "name", "phone", "domain"}:
            add("GDPR", "Data minimisation", "ok", "Art. 5(1)(c)", "Keep collecting only contact fields needed for outreach.")
        else:
            add("GDPR", "Data minimisation", "warning", "Art. 5(1)(c)",
                f"Fields collected: {', '.join(collected) or 'none listed'}. Justify each one or drop it.")

        retention = data.get("retention_months")
        if isinstance(retention, (int, float)) and retention <= 24:
            add("GDPR", "Retention period", "ok", "Art. 5(1)(e)", "Enforce the deletion job, not just the policy.")
        else:
            add("GDPR", "Retention period", "warning", "Art. 5(1)(e)",
                "Set a retention period (12-24 months is common for B2B contact data) and automate deletion.")

        if data.get("transfers_outside_eu"):
            add("GDPR", "International transfers", "warning", "Chapter V",
                "Confirm a transfer mechanism (SCCs or adequacy) with every tool that stores the data outside the EEA.")
        else:
            add("GDPR", "International transfers", "ok", "Chapter V", "No transfer declared; confirm your tools' hosting regions.")

        if data.get("third_party_vendor"):
            add("GDPR", "Processor agreements", "warning", "Art. 28",
                "Have a DPA with the sending tool, enrichment vendor and CRM.")
        if data.get("special_category_data"):
            add("GDPR", "Special-category data", "blocking", "Art. 9",
                "Remove special-category data from an outreach list; consent is not a workable basis here.")
        if data.get("targets_minors"):
            add("GDPR", "Minors", "blocking", "Art. 8",
                "Do not run B2B outreach to minors; remove those records.")
        if data.get("existing_relationship") and basis == "legitimate_interest":
            add("GDPR", "Existing relationship", "ok", "ePrivacy soft opt-in",
                "Existing customers may receive related offers; still include the opt-out.")

    # ---------------- CAN-SPAM
    if us and marketing:
        add("CAN-SPAM", "Accurate header and subject", "warning", "15 U.S.C. 7704(a)(1)-(2)",
            "Use a real From name and a subject that matches the body; no fake Re: or Fwd:.")
        if data.get("has_postal_address"):
            add("CAN-SPAM", "Physical postal address", "ok", "15 U.S.C. 7704(a)(5)",
                "Keep the address current in every template.")
        else:
            add("CAN-SPAM", "Physical postal address", "blocking", "15 U.S.C. 7704(a)(5)",
                "Add a valid physical postal address to the footer of every commercial email.")
        if data.get("has_unsubscribe"):
            add("CAN-SPAM", "Clear opt-out mechanism", "ok", "15 U.S.C. 7704(a)(3)",
                "Keep the opt-out visible and do not require a login.")
        else:
            add("CAN-SPAM", "Clear opt-out mechanism", "blocking", "15 U.S.C. 7704(a)(3)",
                "Add a clear opt-out; a reply-to-opt-out is allowed but weak.")
        if data.get("honours_opt_outs"):
            add("CAN-SPAM", "Opt-outs honoured in 10 business days", "ok", "15 U.S.C. 7704(a)(4)",
                "Keep suppression synced across every sending system.")
        else:
            add("CAN-SPAM", "Opt-outs honoured in 10 business days", "blocking", "15 U.S.C. 7704(a)(4)",
                "Process opt-outs within 10 business days and suppress globally.")
        if source in ("scraped",) or (source == "purchased" and basis == "none"):
            add("CAN-SPAM", "No harvested or generated addresses", "warning", "15 U.S.C. 7704(b)(1)",
                "Confirm the list was not built by an automated harvester or address generator; get the supplier's warranty in writing.")
        if email_type == "cold_outreach":
            add("CAN-SPAM", "B2B exemption note", "ok", "CAN-SPAM applies to B2B too",
                "B2B messages are covered; keep the same footer and opt-out rules.")

    # ---------------- CCPA
    if ccpa:
        add("CCPA", "Notice at collection", "warning", "Cal. Civ. Code 1798.100",
            "B2B contact data has a limited exemption, but publish a notice and honour requests anyway.")
        if data.get("sells_data"):
            add("CCPA", "Opt-out of sale or sharing", "blocking", "1798.120 / 1798.135",
                "Provide a Do Not Sell or Share link and honour it; do not sell outreach lists.")
        else:
            add("CCPA", "No sale of personal information", "ok", "1798.120",
                "Keep it that way, and disclose any future sharing in the privacy policy.")
        add("CCPA", "Source and purpose on request", "warning", "1798.110",
            "Be able to answer what you hold, where it came from and why within 45 days.")

    if not findings:
        print("ERROR: no framework applied. Add the recipient countries to the intake file.", file=sys.stderr)
        return 2

    blocking = [f for f in findings if f["status"] == "blocking"]
    warnings = [f for f in findings if f["status"] == "warning"]
    passed = [f for f in findings if f["status"] == "ok"]

    if blocking:
        verdict = "DO NOT SEND"
        reason = f"{len(blocking)} blocking gap(s) must be fixed first."
    elif len(warnings) >= 4:
        verdict = "FIX BEFORE SENDING"
        reason = f"{len(warnings)} items need confirmation, but none are automatically blocking."
    else:
        verdict = "CLEAR TO SEND"
        reason = "No blocking gaps found in the items checked."

    frameworks = sorted({f["framework"] for f in findings})
    findings.sort(key=lambda f: RISK_ORDER[f["status"]])

    lines = [
        "# Consent and Compliance Preflight",
        "",
        f"**Verdict: {verdict}** - {reason}",
        "",
        f"Frameworks applied: {', '.join(frameworks)} (based on countries: {', '.join(countries) or 'unspecified'}).",
        "",
        "> This is an operational checklist, not legal advice. Have a lawyer review high-risk or large-scale sends.",
        "",
        "## Blocking gaps",
        "",
    ]
    if blocking:
        lines += ["| Framework | Item | Rule | Fix |", "| --- | --- | --- | --- |"]
        for f in blocking:
            lines.append(f"| {f['framework']} | {f['item']} | {f['rule']} | {f['fix']} |")
    else:
        lines.append("None found.")

    lines += ["", "## Confirm these", ""]
    if warnings:
        lines += ["| Framework | Item | Why it matters | Action |", "| --- | --- | --- | --- |"]
        for f in warnings:
            lines.append(f"| {f['framework']} | {f['item']} | {f['rule']} | {f['fix']} |")
    else:
        lines.append("Nothing outstanding.")

    lines += ["", "## Already covered", ""]
    if passed:
        for f in passed:
            lines.append(f"- {f['framework']}: {f['item']}")
    else:
        lines.append("None yet.")

    lines += [
        "",
        "## Record keeping",
        "",
        "- Keep the intake file and this report with the campaign.",
        "- For legitimate interest, keep the assessment: who you contact, why, and how you balance their rights.",
        "- Keep evidence of where the list came from and the date it was obtained.",
        "- Keep a suppression log showing opt-outs were honoured and when.",
        "",
        "> A clear report means no blocking gaps in the items checked. It does not make the campaign compliant.",
        "",
    ]

    os.makedirs(args.outdir, exist_ok=True)
    path = os.path.join(args.outdir, "checklist.md")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines))
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
