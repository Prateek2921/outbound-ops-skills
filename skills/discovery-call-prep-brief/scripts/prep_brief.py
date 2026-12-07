#!/usr/bin/env python3
"""Discovery Call Prep Brief - structure a call brief from company, contact and offer facts.

No web research. Everything not provided is reported as unknown.
"""
import argparse
import json
import os
import re
import sys

PAINS = {
    "saas": ["churn hides in onboarding, not in the product", "sales and success do not share a definition of activation",
             "pipeline coverage is guessed rather than measured"],
    "logistics": ["stock counts drift between systems", "manual handoffs slow every exception", "warehouse openings outpace process maturity"],
    "retail": ["stock-outs on the best sellers and dead stock everywhere else", "store and ecommerce inventory disagree",
               "promotions create more exceptions for the ops team"],
    "manufacturing": ["production planning runs on stale spreadsheets", "supplier lead times are invisible until they slip",
                      "quality issues are found late"],
    "finance": ["reconciliation is manual and late", "close takes longer than the team admits", "audit prep is a fire drill"],
    "healthcare": ["scheduling gaps waste clinical time", "manual intake creates errors", "compliance reporting is reactive"],
    "agency": ["utilisation is guesswork", "scope creep is absorbed silently", "client reporting is manual"],
}

OBJECTIONS = {
    "price": ("Too expensive", "Reframe against the cost of the current workaround, then ask what budget range they had in mind. Do not discount on the first call."),
    "timing": ("Not now", "Ask what would need to be true to make it a priority this quarter. If nothing, agree a trigger and a follow-up date."),
    "status_quo": ("We already have a process", "Ask how they measure whether the process works, and what the last failure cost."),
    "authority": ("I need to check with my boss", "Ask who else is involved, what they care about, and offer to join the next conversation."),
    "trust": ("We have never heard of you", "Offer a reference in the same industry and size band, and a small, low-risk first step."),
    "build": ("We could build this ourselves", "Ask what else the team would have to stop doing, and when it would ship."),
}

PERSONA = [
    ("economic buyer", ["ceo", "cfo", "coo", "founder", "owner", "president", "chief", "managing director"]),
    ("champion", ["vp", "vice president", "director", "head of"]),
    ("user", ["manager", "specialist", "analyst", "coordinator", "engineer", "lead"]),
]


def infer_persona(title):
    t = (title or "").lower()
    for persona, words in PERSONA:
        if any(w in t for w in words):
            return persona
    return "unknown"


def infer_pains(industry, employees):
    key = (industry or "").lower()
    for name, pains in PAINS.items():
        if name in key:
            return pains
    if employees and employees >= 2000:
        return ["coordination cost grows faster than headcount", "each team optimises locally and the handoffs break",
                "reporting takes days because data lives in several systems"]
    return ["the current process works until volume grows", "the team cannot see where time is lost",
            "fixes are manual and do not stick"]


def main():
    parser = argparse.ArgumentParser(description="Discovery Call Prep Brief")
    parser.add_argument("--input", required=True, help="Call context JSON")
    parser.add_argument("--outdir", default="out", help="Output folder")
    args = parser.parse_args()

    if not os.path.isfile(args.input):
        print(f"ERROR: file not found: {args.input}", file=sys.stderr)
        return 2
    try:
        with open(args.input, "r", encoding="utf-8-sig") as handle:
            data = json.load(handle)
    except (ValueError, OSError) as exc:
        print(f"ERROR: could not read JSON: {exc}", file=sys.stderr)
        return 2

    company = data.get("company", {}) or {}
    contact = data.get("contact", {}) or {}
    offer = data.get("offer", {}) or {}
    call = data.get("call", {}) or {}

    if not company.get("name") and not contact.get("name"):
        print("ERROR: give at least a company name or a contact name.", file=sys.stderr)
        return 2

    employees = company.get("employees")
    try:
        employees = int(employees) if employees is not None else None
    except (TypeError, ValueError):
        employees = None

    persona = infer_persona(contact.get("title"))
    pains = infer_pains(company.get("industry"), employees)

    known = []
    unknown = []
    for label, value in [
        ("Company", company.get("name")), ("Website", company.get("domain")),
        ("Industry", company.get("industry")), ("Employees", employees),
        ("Description", company.get("description")), ("Contact", contact.get("name")),
        ("Title", contact.get("title")), ("Problem", offer.get("problem")),
        ("Outcome", offer.get("outcome")), ("Proof", offer.get("proof")),
        ("Call purpose", call.get("purpose")),
    ]:
        (known if value else unknown).append(label)

    questions = [
        ("Context", "What changed recently that made this worth a conversation now?"),
        ("Problem", "Walk me through how you handle this today, and where it breaks first."),
        ("Impact", "When that breaks, what does it cost in time, money or customer trust?"),
        ("Priority", "What else is competing for the same budget and attention this quarter?"),
        ("Next step", "If this looks worth pursuing, who else needs to be in the next conversation?"),
    ]
    if persona == "user":
        questions[3] = ("Priority", "Who owns the budget for fixing this, and how do they judge whether it worked?")
        questions[4] = ("Next step", "Could we include your manager in a short follow-up so we are solving for the same thing?")
    questions.append(("Disqualify", "What would make you decide this is not worth doing at all?"))
    questions = questions[:5] + [questions[-1]]

    objections = []
    offer_text = " ".join(str(v).lower() for v in offer.values())
    objections.append(("price",) + OBJECTIONS["price"])
    if "replace" in offer_text or "switch" in offer_text or "migrate" in offer_text:
        objections.append(("status quo",) + OBJECTIONS["status_quo"])
    if persona in ("champion", "user"):
        objections.append(("authority",) + OBJECTIONS["authority"])
    else:
        objections.append(("trust",) + OBJECTIONS["trust"])
    if not offer.get("proof"):
        objections.append(("trust", "No proof point given", "Prepare one reference or number before the call; without it, this objection lands."))

    agenda = [
        ("0-2", "Frame the call and confirm the time"),
        ("2-7", "Their context: what changed and what they have tried"),
        ("7-15", "Problems and impact, in their numbers"),
        ("15-22", "Fit: where you help and where you do not"),
        ("22-27", "Next step and who else is involved"),
        ("27-30", "Confirm actions and send a summary"),
    ]

    lines = [
        f"# Discovery Brief - {company.get('name') or contact.get('name')}",
        "",
        f"**Call:** {call.get('purpose', 'discovery')} · {call.get('date', 'date not set')}",
        "",
        "## Snapshot",
        "",
        "| Field | Value |",
        "| --- | --- |",
        f"| Company | {company.get('name') or 'UNKNOWN'} |",
        f"| Website | {company.get('domain') or 'UNKNOWN'} |",
        f"| Industry | {company.get('industry') or 'UNKNOWN'} |",
        f"| Employees | {employees if employees else 'UNKNOWN'} |",
        f"| Contact | {contact.get('name') or 'UNKNOWN'} |",
        f"| Title | {contact.get('title') or 'UNKNOWN'} |",
        f"| Likely role in deal | {persona} (inferred from title) |",
        f"| What they do | {company.get('description') or 'UNKNOWN'} |",
        "",
        "## Hypotheses (not facts)",
        "",
    ]
    for index, pain in enumerate(pains, start=1):
        lines.append(f"{index}. **{pain}.** Prove or kill it with the problem question; do not lead with it.")
    lines += ["", "**Why now:** " + ("check the recent news below for a trigger." if company.get("recent_news") else "unknown - ask what changed."), ""]
    if company.get("recent_news"):
        lines += ["**Recent signals given by the user:**", ""]
        for item in company["recent_news"]:
            lines.append(f"- {item}")
        lines.append("")

    lines += ["## Five questions", "", "| Slot | Question | Listen for |", "| --- | --- | --- |"]
    listens = {
        "Context": "a trigger with a date",
        "Problem": "a specific broken step, not a generality",
        "Impact": "a number, or the workaround they built",
        "Priority": "a competing project or a named owner",
        "Next step": "names and a date",
        "Disqualify": "a reason to stop, which saves you the quarter",
    }
    for slot, question in questions:
        lines.append(f"| {slot} | {question} | {listens.get(slot, '')} |")

    lines += ["", "## Likely objections", "", "| Objection | Response frame |", "| --- | --- |"]
    for _, label, response in objections[:3]:
        lines.append(f"| {label} | {response} |")

    lines += ["", "## 30-minute agenda", "", "| Minutes | Block |", "| --- | --- |"]
    for minutes, block in agenda:
        lines.append(f"| {minutes} | {block} |")

    lines += ["", "## Confirm on the call", ""]
    for item in unknown:
        lines.append(f"- {item}")
    if not unknown:
        lines.append("Nothing major missing; spend the time on impact and next step.")

    lines += ["", "## Pre-call checklist", "",
              "- [ ] Read the snapshot aloud once; note the one thing you still do not know.",
              "- [ ] Pick the hypothesis you will test first.",
              "- [ ] Have one proof point ready for the segment.",
              "- [ ] Know the next step you will ask for.",
              "- [ ] Check the invite, timezone and attendees.",
              ""]

    os.makedirs(args.outdir, exist_ok=True)
    path = os.path.join(args.outdir, "brief.md")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines))
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
