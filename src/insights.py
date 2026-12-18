from datetime import date
from typing import Any

from src.memory import filter_verified_customer_memories


def analyze_deal_risks(
    customer: dict[str, Any], today: date | None = None
) -> list[dict[str, str]]:
    """Explain transparent risk signals from the saved CRM record."""
    current_date = today or date.today()
    risks: list[dict[str, str]] = []

    objections = customer.get("objections", [])
    budget_objections = [
        objection
        for objection in objections
        if any(term in objection.lower() for term in ("budget", "price", "pricing", "cost"))
    ]
    other_objections = [
        objection for objection in objections if objection not in budget_objections
    ]
    if budget_objections:
        risks.append(
            {
                "severity": "High",
                "title": "Budget concern",
                "evidence": "; ".join(budget_objections),
                "action": "Confirm the budget range and connect price to the customer's stated value criteria.",
            }
        )

    if other_objections:
        risks.append(
            {
                "severity": "High" if len(other_objections) > 1 else "Medium",
                "title": "Unresolved customer objections",
                "evidence": "; ".join(other_objections),
                "action": "Address the objection directly and agree how success will be measured.",
            }
        )

    if not customer.get("decision_maker_involved", False):
        risks.append(
            {
                "severity": "High",
                "title": "Decision-maker not yet involved",
                "evidence": "The CRM record does not show the decision-maker as engaged.",
                "action": "Ask the contact to identify the approver and invite them to the next discussion.",
            }
        )

    days_without_decision = customer.get("days_without_decision")
    if isinstance(days_without_decision, int) and days_without_decision >= 14:
        risks.append(
            {
                "severity": "Medium",
                "title": "Decision is delayed",
                "evidence": (
                    f"No decision has been recorded for "
                    f"{days_without_decision} days."
                ),
                "action": "Confirm the decision timeline, approval steps, and any blocker.",
            }
        )

    due_text = customer.get("suggested_follow_up_date")
    if due_text:
        try:
            due_date = date.fromisoformat(due_text)
        except ValueError:
            due_date = None
        if due_date is not None and due_date <= current_date:
            risks.append(
                {
                    "severity": "Medium",
                    "title": "Follow-up reminder is due",
                    "evidence": (
                        f"Application-generated follow-up reminder date: "
                        f"{due_date.isoformat()}; this is not a confirmed meeting."
                    ),
                    "action": "Send a brief, relevant check-in and agree a next date.",
                }
            )

    has_next_step_commitment = any(
        customer.get(field)
        for field in (
            "customer_commitments",
            "sales_team_commitments",
            "commitments",
        )
    )
    if customer.get("stage") == "Negotiation" and not has_next_step_commitment:
        risks.append(
            {
                "severity": "Medium",
                "title": "No recorded next-step commitment",
                "evidence": "The deal is in negotiation, but no commitment is recorded.",
                "action": "Confirm the decision process, owner, and target date.",
            }
        )
    return risks


def build_meeting_brief(
    customer: dict[str, Any], memories: list[Any] | None = None
) -> str:
    """Create a meeting brief with recorded facts and suggestions separated."""
    requirements = "\n".join(f"- {x}" for x in customer.get("requirements", []))
    objections = "\n".join(f"- {x}" for x in customer.get("objections", []))
    history = "\n".join(f"- {x}" for x in customer.get("history", []))
    customer_commitments = "\n".join(
        f"- {x}" for x in customer.get("customer_commitments", [])
    )
    sales_team_commitments = "\n".join(
        f"- {x}" for x in customer.get("sales_team_commitments", [])
    )
    legacy_commitments = "\n".join(
        f"- {x}" for x in customer.get("commitments", [])
    )
    verified_memories = filter_verified_customer_memories(memories or [], customer)
    remembered = "\n".join(
        f"- [{getattr(memory, 'metadata', {}).get('provenance', 'verified').replace('_', ' ').title()} historical evidence] "
        f"{getattr(memory, 'text', '')}"
        for memory in verified_memories
    ) or "- No verified customer-specific Hindsight facts are recorded."

    return (
        f"**Customer:** {customer.get('contact_name', 'Unknown')} — "
        f"{customer.get('company', 'Unknown company')}\n\n"
        f"**Deal stage:** {customer.get('stage', 'Unknown')} · "
        f"**Estimated value:** {customer.get('deal_value', 'Unknown')}\n\n"
        f"**Recorded requirements**\n{requirements or '- None recorded'}\n\n"
        f"**Recorded objections**\n{objections or '- None recorded'}\n\n"
        "**Customer commitments (CRM record)**\n"
        f"{customer_commitments or '- None recorded'}\n\n"
        "**Sales-team commitments (CRM record; not customer commitments)**\n"
        f"{sales_team_commitments or '- None recorded'}\n\n"
        "**Legacy commitments (owner unspecified; do not infer owner)**\n"
        f"{legacy_commitments or '- None recorded'}\n\n"
        f"**Interaction history (CRM)**\n{history or '- None recorded'}\n\n"
        f"**Verified historical evidence (Hindsight)**\n{remembered}\n\n"
        "**Suggested agenda**\n"
        "1. Confirm which requirement is the highest priority.\n"
        "2. Resolve the most important open objection using evidence.\n"
        "3. Confirm who approves the decision and what the next step is.\n\n"
        "**Suggestions are not customer statements.**"
    )


def build_follow_up_drafts(customer: dict[str, Any]) -> tuple[str, str]:
    """Draft reviewable messages based only on the saved customer profile."""
    name = customer.get("contact_name", "there")
    company = customer.get("company", "your team")
    focus = customer.get("priorities") or customer.get("requirements") or []
    focus_text = focus[0] if focus else "your current priorities"
    objection = customer.get("objections", [])
    objection_line = (
        f"\n\nI also noted the open question about {objection[0].lower()}. "
        "I can bring relevant detail to help assess it."
        if objection
        else ""
    )

    email = (
        f"Subject: Next steps for {company}\n\n"
        f"Hi {name.split()[0]},\n\n"
        f"I'm following up on your interest in {focus_text}. "
        f"Would a short conversation this week be useful to confirm the best next step?"
        f"{objection_line}\n\n"
        "If another time works better, please let me know.\n\n"
        "Best,\nYour sales team"
    )
    whatsapp = (
        f"Hi {name.split()[0]} — checking in on {focus_text.lower()} at {company}. "
        "Would a short follow-up this week be useful? Happy to work around your schedule."
    )
    return email, whatsapp
