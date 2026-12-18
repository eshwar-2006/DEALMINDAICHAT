"""Public, session-only DealMind demonstration. No provider or database access."""

from datetime import date
from typing import Any

import pandas as pd
import streamlit as st

from src.customer import SAMPLE_CUSTOMERS

st.set_page_config(
    page_title="DealMind AI · Public Demo",
    page_icon=":material/insights:",
    layout="wide",
)

PUBLIC_DEMO_MODE = True

PAGES = {
    "Executive dashboard": ":material/dashboard:",
    "Customer intelligence": ":material/contacts:",
    "AI sales assistant": ":material/psychology:",
    "Persistent memory": ":material/database:",
    "Deal risk analysis": ":material/warning:",
    "Smart follow-ups": ":material/forward_to_inbox:",
    "Meeting preparation": ":material/event_note:",
    "Settings": ":material/settings:",
}

DEMO_PRIORITY = (
    "Reducing implementation time is the customer's top priority."
)


def _due_follow_up(customer: dict[str, Any]) -> bool:
    follow_up_date = customer.get("suggested_follow_up_date")
    if not follow_up_date:
        return False
    try:
        return date.fromisoformat(follow_up_date) <= date.today()
    except ValueError:
        return False


def _customer_risk_signals(customer: dict[str, Any]) -> list[str]:
    risks = []
    if customer.get("objections"):
        risks.append("Open customer objection")
    if not customer.get("decision_maker_involved", False):
        risks.append("Decision-maker not yet involved")
    days_without_decision = customer.get("days_without_decision")
    if isinstance(days_without_decision, int) and days_without_decision >= 14:
        risks.append("Decision is delayed")
    if _due_follow_up(customer):
        risks.append("Follow-up reminder is due")
    return risks


def _session_memories() -> dict[str, dict[str, str]]:
    return st.session_state.setdefault("public_demo_memories", {})


def _memory_for(customer: dict[str, Any]) -> dict[str, str] | None:
    return _session_memories().get(str(customer["customer_id"]))


def _fictional_notice() -> None:
    st.caption(
        "PUBLIC DEMO · Fictional sample records only · No shared customer data"
    )


def render_dashboard(customers: dict[str, dict[str, Any]]) -> None:
    st.title("Sales overview", icon=PAGES["Executive dashboard"])
    _fictional_notice()
    st.caption(
        "Explore a read-only sample sales pipeline. Public demo interactions stay "
        "in your current browser session."
    )

    customer_records = list(customers.values())
    active_customers = [
        customer
        for customer in customer_records
        if customer.get("deal_status") == "Active"
    ]
    risks_by_customer = {
        customer["contact_name"]: _customer_risk_signals(customer)
        for customer in customer_records
    }
    at_risk = [
        name for name, risks in risks_by_customer.items() if risks
    ]
    due_followups = [
        customer for customer in customer_records if _due_follow_up(customer)
    ]
    pipeline_value = sum(
        int(customer.get("deal_value_amount", 0))
        for customer in active_customers
    )

    with st.grid(4, min_column_width=160, gap="small"):
        st.metric("Total customers", len(customers), border=True)
        st.metric("Active deals", len(active_customers), border=True)
        st.metric("Deals at risk", len(at_risk), border=True)
        st.metric("Follow-ups due", len(due_followups), border=True)
    st.caption(
        "Sample follow-up dates and risks are illustrative, not confirmed meetings."
    )
    with st.container(border=True):
        st.subheader("Start here: try the memory demo")
        st.write(
            "Choose Alex Morgan, open Persistent memory, simulate a fictional "
            "priority confirmation, then recall it in a later interaction."
        )
        st.info(
            "The memory exercise is simulated in this visitor session. It does not "
            "call Hindsight or save customer data."
        )

    chart_col, summary_col = st.columns([1.5, 1])
    with chart_col:
        with st.container(border=True):
            st.subheader("Deal pipeline")
            stage_rows = pd.DataFrame(
                [
                    {"stage": customer["stage"], "deals": 1}
                    for customer in active_customers
                ],
                columns=["stage", "deals"],
            )
            if not stage_rows.empty:
                stage_rows = stage_rows.groupby(
                    "stage", as_index=False
                )["deals"].sum()
            st.echarts_chart(
                {
                    "dataset": {"source": stage_rows},
                    "tooltip": {"trigger": "axis"},
                    "xAxis": {"type": "category"},
                    "yAxis": {"type": "value", "minInterval": 1},
                    "series": [
                        {
                            "type": "bar",
                            "encode": {"x": "stage", "y": "deals"},
                        }
                    ],
                },
                alt="Fictional active deal counts by sales stage",
                height=280,
            )
            st.caption(f"Fictional sample pipeline value: ${pipeline_value:,.0f}")

    with summary_col:
        with st.container(border=True):
            st.subheader("Attention needed")
            for name in at_risk:
                st.markdown(f"**{name} · fictional sample**")
                st.caption(risks_by_customer[name][0])
            if not at_risk:
                st.success("No sample risk signals are currently shown.")
            st.subheader("Next follow-ups")
            if not due_followups:
                st.caption("No sample follow-ups are currently due.")
            for customer in due_followups:
                st.write(
                    f"{customer['contact_name']} · {customer['company']} "
                    f"· sample reminder {customer['suggested_follow_up_date']}"
                )


def render_customer_intelligence(customer: dict[str, Any]) -> None:
    st.title("Customer intelligence", icon=PAGES["Customer intelligence"])
    _fictional_notice()
    st.info("This is a read-only fictional sample profile.")

    profile_col, priorities_col = st.columns(2)
    with profile_col:
        with st.container(border=True):
            st.subheader("Company profile")
            st.write(
                {
                    "Company": customer["company"],
                    "Contact": customer["contact_name"],
                    "Role": customer["role"],
                    "Industry": customer["industry"],
                    "Deal stage": customer["stage"],
                    "Deal value": customer["deal_value"],
                }
            )
    with priorities_col:
        with st.container(border=True):
            st.subheader("Customer priorities")
            for label, field in (
                ("Requirements", "requirements"),
                ("Preferences", "preferences"),
            ):
                st.markdown(f"**{label}**")
                for item in customer.get(field, []):
                    st.markdown(f"- {item}")

    with st.container(border=True):
        st.subheader("Objections, competitors, and commitments")
        for label, field in (
            ("Open objections", "objections"),
            ("Competitor references", "competitor_references"),
            ("Customer commitments", "customer_commitments"),
            ("Sales-team commitments", "sales_team_commitments"),
        ):
            st.markdown(f"**{label}**")
            values = customer.get(field, [])
            if values:
                for item in values:
                    st.markdown(f"- {item}")
            else:
                st.caption("None in this fictional seed profile.")

    st.subheader("Sample interaction history")
    for item in customer.get("history", []):
        st.markdown(f"- {item}")
    st.caption("Public demo mode does not provide customer editing or creation.")


def render_memory_demo(customer: dict[str, Any]) -> None:
    st.title("Persistent memory", icon=PAGES["Persistent memory"])
    _fictional_notice()
    st.warning(
        "SIMULATED MEMORY DEMO — this is not a Hindsight API response and nothing "
        "is retained by Hindsight."
    )
    st.write(
        "The exercise uses only session state belonging to this visitor. It resets "
        "when the session ends and never reads or writes SQLite."
    )

    customer_id = str(customer["customer_id"])
    memories = _session_memories()
    memory = memories.get(customer_id)
    with st.container(border=True):
        st.subheader(f"Learning exercise: {customer['contact_name']}")
        if not memory:
            st.info(
                "Before the simulated interaction, this visitor's demo memory has "
                "no recorded priority."
            )
            if st.button(
                "Simulate fictional customer confirmation",
                key=f"public_demo_learn_{customer_id}",
                type="primary",
                icon=":material/psychology:",
            ):
                memories[customer_id] = {
                    "text": DEMO_PRIORITY,
                    "label": "Fictional customer confirmation · simulated",
                }
                st.session_state.pop("public_demo_recall", None)
                st.rerun()
        else:
            st.badge("SIMULATED · SESSION-ONLY", icon=":material/science:")
            st.write(
                f"Fictional interaction: {customer['contact_name']} confirms "
                f"that {DEMO_PRIORITY[0].lower()}{DEMO_PRIORITY[1:]}"
            )
            if st.button(
                "Recall priority in a later interaction",
                key=f"public_demo_recall_button_{customer_id}",
                icon=":material/search:",
            ):
                st.session_state["public_demo_recall"] = {
                    "customer_id": customer_id,
                    "text": memory["text"],
                }
            if st.button(
                "Reset this session's simulated memory",
                key=f"public_demo_reset_{customer_id}",
                icon=":material/delete:",
            ):
                memories.pop(customer_id, None)
                st.session_state.pop("public_demo_recall", None)
                st.rerun()

    recalled = st.session_state.get("public_demo_recall")
    if recalled and recalled.get("customer_id") == customer_id:
        with st.container(border=True):
            st.success("SIMULATED RECALL · NOT HINDSIGHT")
            st.badge(
                "SIMULATED RECALL · NOT HINDSIGHT",
                icon=":material/science:",
            )
            st.write(f"Demo memory: {recalled['text']}")
            st.caption(
                "This result was read from this visitor's in-memory demo session; "
                "it is not evidence of provider storage or retrieval."
            )


def render_ai_assistant(customer: dict[str, Any]) -> None:
    st.title("AI sales assistant", icon=PAGES["AI sales assistant"])
    _fictional_notice()
    st.info(
        "This public demo uses a fixed local response template. Groq is not called."
    )

    customer_id = str(customer["customer_id"])
    histories = st.session_state.setdefault("public_demo_chat_by_customer", {})
    messages = histories.setdefault(customer_id, [])
    suggestions = None
    if not messages:
        suggestions = st.pills(
            "Try a sample question",
            [
                "What is the customer's top priority?",
                "How should I prepare for the next meeting?",
            ],
            key=f"public_demo_prompts_{customer_id}",
            label_visibility="collapsed",
        )
    prompt = st.chat_input(
        "Ask about this fictional sample deal",
        key=f"public_demo_chat_input_{customer_id}",
    )
    prompt = prompt or suggestions
    if prompt:
        memory = _memory_for(customer)
        if memory:
            response = (
                "Simulated response: In this fictional example, the session-only "
                f"demo memory says {memory['text']} Prepare a short implementation "
                "plan that addresses that priority."
            )
        else:
            response = (
                "Simulated response: this visitor has not recorded a demo memory "
                "yet. Open Persistent memory to try the guided exercise."
            )
        messages.extend(
            [
                {"role": "user", "content": prompt},
                {"role": "assistant", "content": response},
            ]
        )

    for message in messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if message["role"] == "assistant":
                st.caption("SIMULATED RESPONSE · NOT GROQ")


def render_risk_analysis(customer: dict[str, Any]) -> None:
    st.title("Deal risk analysis", icon=PAGES["Deal risk analysis"])
    _fictional_notice()
    st.caption("Illustrative rules based only on the fictional sample profile.")
    risks = _customer_risk_signals(customer)
    if not risks:
        st.success("No sample risk signals were found.")
        return
    for risk in risks:
        with st.container(border=True):
            st.badge("Sample signal", color="orange", icon=":material/priority_high:")
            st.subheader(risk)
            st.write("**Source:** Fictional sample CRM fields.")
            st.write("**Suggested next step:** Review the sample record with a human.")


def render_follow_ups(customer: dict[str, Any]) -> None:
    st.title("Smart follow-ups", icon=PAGES["Smart follow-ups"])
    _fictional_notice()
    st.info("These are local draft templates. No message is sent or saved.")
    focus = customer.get("priorities") or customer.get("requirements") or []
    focus_text = focus[0] if focus else "your current priorities"
    name = customer["contact_name"].split()[0]
    with st.container(border=True):
        st.subheader("Fictional email draft")
        st.code(
            f"Hi {name},\\n\\nI am following up on {focus_text.lower()}. "
            "Would a short conversation to confirm next steps be useful?\\n\\n"
            "Best,\\nYour sales team",
            language=None,
            wrap_lines=True,
        )
    with st.container(border=True):
        st.subheader("Fictional short-message draft")
        st.code(
            f"Hi {name} — checking in on {focus_text.lower()}. "
            "Would a short follow-up be useful?",
            language=None,
            wrap_lines=True,
        )


def render_meeting_prep(customer: dict[str, Any]) -> None:
    st.title("Meeting preparation", icon=PAGES["Meeting preparation"])
    _fictional_notice()
    st.caption("A static sample brief; no Hindsight context is loaded.")
    with st.container(border=True):
        st.markdown(f"**Customer:** {customer['contact_name']} · {customer['company']}")
        st.markdown(f"**Deal stage:** {customer['stage']} · {customer['deal_value']}")
        st.markdown("**Sample requirements**")
        for requirement in customer.get("requirements", []):
            st.markdown(f"- {requirement}")
        st.markdown("**Suggested agenda**")
        st.markdown("1. Confirm the top requirement.")
        st.markdown("2. Discuss the open objection.")
        st.markdown("3. Agree on a next step.")
        memory = _memory_for(customer)
        if memory:
            st.info(
                f"Session-only simulated memory (not Hindsight): {memory['text']}"
            )


def render_settings() -> None:
    st.title("Settings", icon=PAGES["Settings"])
    _fictional_notice()
    st.success("Public Demo Mode is active.")
    st.write("Groq requests: **disabled**")
    st.write("Hindsight retain, recall, reflect, and delete: **disabled**")
    st.write("SQLite access: **disabled**")
    st.caption(
        "This entry point does not read API secrets or provide a switch to private mode."
    )


with st.sidebar:
    st.title("DealMind AI", icon=":material/insights:")
    st.badge("PUBLIC DEMO MODE", color="green", icon=":material/public:")
    st.caption("Fictional sales intelligence · session-only demo")
    page_name = st.selectbox("Workspace", list(PAGES), key="workspace_page")
    customer_name = st.selectbox(
        "Selected customer", list(SAMPLE_CUSTOMERS), key="selected_customer"
    )
    st.caption("Sample records are fictional and read-only.")
    st.caption("Demo memory is isolated to your current session.")

selected_customer = SAMPLE_CUSTOMERS[customer_name]

if page_name == "Executive dashboard":
    render_dashboard(SAMPLE_CUSTOMERS)
elif page_name == "Customer intelligence":
    render_customer_intelligence(selected_customer)
elif page_name == "AI sales assistant":
    render_ai_assistant(selected_customer)
elif page_name == "Persistent memory":
    render_memory_demo(selected_customer)
elif page_name == "Deal risk analysis":
    render_risk_analysis(selected_customer)
elif page_name == "Smart follow-ups":
    render_follow_ups(selected_customer)
elif page_name == "Meeting preparation":
    render_meeting_prep(selected_customer)
else:
    render_settings()

st.caption(
    "DealMind AI · Public Demo Mode · No database or provider calls"
)
