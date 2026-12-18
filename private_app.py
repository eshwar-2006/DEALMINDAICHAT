"""Private local DealMind application; gated from accidental public use."""

import os
import sqlite3
from typing import Any

import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="DealMind AI · Private",
    page_icon=":material/insights:",
    layout="wide",
)

if os.environ.get("DEALMIND_ALLOW_PRIVATE_LOCAL_MODE") != "1":
    st.title("Private local mode is locked")
    st.error(
        "Launch this entry point only from a controlled local environment with "
        "DEALMIND_ALLOW_PRIVATE_LOCAL_MODE=1 set by the operator."
    )
    st.stop()

from hindsight_client import Hindsight

from src.ai_agent import (
    AgentError,
    AgentResponseError,
    get_agent_response,
    sanitize_ai_recommendations,
    verified_customer_evidence_text,
)
from src.config import get_settings, validate_hindsight_settings
from src.customer import SAMPLE_CUSTOMERS
from src.insights import (
    analyze_deal_risks,
    build_follow_up_drafts,
    build_meeting_brief,
)
from src.memory import (
    MemoryConfigurationError,
    MemoryServiceError,
    create_hindsight_client,
    get_bank_id,
    filter_verified_customer_memories,
    recall_customer_memories,
    reflect_on_customer,
    retain_customer_memory,
)
from src.storage import (
    count_ai_suggestions,
    count_interactions,
    list_ai_suggestions,
    list_interactions,
    record_ai_suggestion,
    record_interaction,
    update_memory_status,
)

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

settings = get_settings()


@st.cache_resource(show_spinner=False)
def hindsight_client() -> Hindsight:
    """Create one reusable client only when a user requests a memory operation."""
    return create_hindsight_client()


def memory_client_and_bank() -> tuple[Hindsight, str]:
    return hindsight_client(), get_bank_id()


def try_sync_interaction(
    interaction: dict[str, Any], customer: dict[str, Any]
) -> tuple[bool, str]:
    if interaction.get("source_type") != "user_confirmed":
        return (
            False,
            "This item is not user-confirmed customer evidence and cannot be sent "
            "to Hindsight.",
        )
    if not interaction.get("created") and interaction["memory_status"] == "synced":
        return True, "This interaction was already synced to Hindsight."

    try:
        client, bank_id = memory_client_and_bank()
        retain_customer_memory(
            client,
            bank_id,
            customer,
            interaction["interaction_type"],
            interaction["content"],
            provenance=interaction["source_type"],
        )
    except MemoryConfigurationError as exc:
        update_memory_status(interaction["id"], "pending", str(exc))
        return False, str(exc)
    except MemoryServiceError as exc:
        update_memory_status(interaction["id"], "failed", str(exc))
        return False, str(exc)

    update_memory_status(interaction["id"], "synced")
    return True, "Interaction saved to Hindsight."


def interaction_activity(customer_id: str | None = None, limit: int = 20) -> pd.DataFrame:
    rows = list_interactions(customer_id=customer_id, limit=limit)
    activity_labels = {
        "commitment": "Commitment (owner unspecified)",
        "customer_commitment": "Customer commitment",
    }
    source_labels = {
        "user_confirmed": "User-confirmed customer evidence",
        "verified_crm": "Verified CRM record",
        "unverified": "Unverified · excluded from AI memory",
        "legacy_unverified": "Legacy unverified · excluded from AI memory",
        "ai_generated": "AI-generated recommendation · not customer evidence",
    }
    return pd.DataFrame(
        [
            {
                "Customer ID": row["customer_id"],
                "Activity": activity_labels.get(
                    row["interaction_type"],
                    row["interaction_type"].replace("_", " ").title(),
                ),
                "Recorded": row["created_at"].replace("T", " ").replace("+00:00", " UTC"),
                "Evidence source": source_labels.get(
                    row["source_type"], "Unknown source · excluded from AI memory"
                ),
                "Memory status": (
                    "Legacy · excluded"
                    if row["source_type"] != "user_confirmed"
                    else row["memory_status"].title()
                ),
                "Details": row["content"],
            }
            for row in rows
        ]
    )


def render_customer_profile(customer: dict[str, Any]) -> None:
    left, right = st.columns(2)
    with left:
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
    with right:
        with st.container(border=True):
            st.subheader("Customer priorities")
            st.markdown("**Requirements**")
            for item in customer.get("requirements", []):
                st.markdown(f"- {item}")
            st.markdown("**Preferences**")
            for item in customer.get("preferences", []):
                st.markdown(f"- {item}")

    with st.container(border=True):
        st.subheader("Objections, competitors, and commitments")
        objection_col, competitor_col, commitment_col = st.columns(3)
        with objection_col:
            st.markdown("**Open objections**")
            for item in customer.get("objections", []):
                st.markdown(f"- {item}")
            if not customer.get("objections"):
                st.caption("No open objections recorded.")
        with competitor_col:
            st.markdown("**Competitor references**")
            for item in customer.get("competitor_references", []):
                st.markdown(f"- {item}")
            if not customer.get("competitor_references"):
                st.caption("No competitor reference recorded.")
        with commitment_col:
            for label, key, empty_message in (
                (
                    "Customer commitments",
                    "customer_commitments",
                    "No customer commitment recorded.",
                ),
                (
                    "Sales-team commitments",
                    "sales_team_commitments",
                    "No sales-team commitment recorded.",
                ),
                (
                    "Legacy commitments (owner unspecified)",
                    "commitments",
                    "No owner-unspecified legacy commitment recorded.",
                ),
            ):
                commitments = customer.get(key, [])
                if key == "commitments" and not commitments:
                    continue
                st.markdown(f"**{label}**")
                if commitments:
                    for item in commitments:
                        st.markdown(f"- {item}")
                else:
                    st.caption(empty_message)


def render_dashboard(customers: dict[str, dict[str, Any]]) -> None:
    st.title("Sales overview", icon=PAGES["Executive dashboard"])
    st.caption(
        "A live view of the demo pipeline. Seed customer records are fictional."
    )

    risks_by_customer = {
        name: analyze_deal_risks(customer)
        for name, customer in customers.items()
    }
    active_customers = [
        customer
        for customer in customers.values()
        if customer.get("deal_status") == "Active"
    ]
    at_risk = [
        name for name, risks in risks_by_customer.items() if risks
    ]
    due_followups = [
        customer
        for customer in customers.values()
        if any(
            risk["title"] == "Follow-up reminder is due"
            for risk in analyze_deal_risks(customer)
        )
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
        "Follow-up dates are application-generated reminders, not confirmed meetings."
    )
    with st.container(border=True):
        st.subheader("Try the fictional memory demo")
        st.write(
            "Choose Alex Morgan in Customer intelligence, record a new customer-"
            "confirmed priority, then use Persistent memory to retrieve it and ask "
            "the sales assistant for a next step."
        )
        st.caption(
            "Retaining or retrieving Hindsight memories and generating Groq answers "
            "requires a live provider request."
        )

    chart_col, summary_col = st.columns([1.5, 1])
    with chart_col:
        with st.container(border=True):
            st.subheader("Deal pipeline")
            stage_rows = pd.DataFrame(
                [{"stage": customer["stage"], "deals": 1} for customer in active_customers],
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
                alt="Active deal counts by sales stage",
                height=280,
            )
            st.caption(f"Total active pipeline value: ${pipeline_value:,.0f}")

    with summary_col:
        with st.container(border=True):
            st.subheader("Attention needed")
            if not at_risk:
                st.success("No open risk signals in the current demo records.")
            for name in at_risk:
                st.markdown(f"**{name}**")
                st.caption(risks_by_customer[name][0]["title"])
            st.subheader("Next follow-ups")
            if not due_followups:
                st.caption("No follow-ups are currently due.")
            for customer in due_followups:
                st.write(
                    f"{customer['contact_name']} · {customer['company']} "
                    f"· reminder due {customer['suggested_follow_up_date']}"
                )

    st.caption(
        "Risk flags are deterministic signals from the saved CRM fields, not AI conclusions."
    )


def render_customer_intelligence(customer: dict[str, Any]) -> None:
    st.title("Customer intelligence", icon=PAGES["Customer intelligence"])
    st.caption(
        "Review CRM facts and record new customer interactions for persistent memory."
    )
    render_customer_profile(customer)

    st.subheader("Interaction history")
    st.markdown("**Seed history**")
    for item in customer.get("history", []):
        st.markdown(f"- {item}")

    activity = interaction_activity(customer["customer_id"], limit=30)
    if not activity.empty:
        st.dataframe(
            activity[
                ["Activity", "Recorded", "Evidence source", "Memory status", "Details"]
            ],
            hide_index=True,
            alt=f"Recorded DealMind interactions for {customer['contact_name']}",
        )
    else:
        st.caption("No interactions have been recorded in this local app yet.")

    st.subheader("Record a customer interaction")
    with st.form("record_customer_interaction", clear_on_submit=True):
        interaction_type = st.selectbox(
            "Interaction type",
            [
                "meeting_summary",
                "requirement",
                "preference",
                "pricing_objection",
                "competitor_reference",
                "customer_commitment",
                "priority_change",
                "follow_up",
            ],
            format_func=lambda value: value.replace("_", " ").title(),
        )
        content = st.text_area(
            "Interaction notes",
            key="interaction_content",
            placeholder=(
                "Record only information you are authorized to store, such as a "
                "new priority, objection, customer commitment, or meeting summary."
            ),
            max_chars=5000,
        )
        confirmed = st.checkbox(
            "I confirm these notes are based on recorded customer information, "
            "not an AI-generated suggestion.",
            key="interaction_evidence_confirmed",
            help="Unconfirmed notes are not saved or sent to Hindsight.",
        )
        submitted = st.form_submit_button(
            "Save interaction",
            type="primary",
            icon=":material/save:",
            key="save_interaction_submit",
        )

    if submitted:
        if not content.strip():
            st.warning("Add interaction notes before saving.")
        elif not confirmed:
            st.warning(
                "Confirm that these notes are customer evidence before saving. "
                "Unconfirmed information is not stored or sent to Hindsight."
            )
        else:
            try:
                interaction = record_interaction(
                    customer["customer_id"],
                    interaction_type,
                    content,
                    source_type="user_confirmed",
                )
                synced, message = try_sync_interaction(interaction, customer)
            except (OSError, RuntimeError, sqlite3.Error):
                st.error(
                    "DealMind could not confirm the interaction's local storage "
                    "status. Verify it before retrying."
                )
            else:
                if synced:
                    st.success(message)
                else:
                    st.error(
                        f"{message} The interaction remains in local storage and can be "
                        "retried from Persistent memory."
                    )


def render_ai_assistant(customer: dict[str, Any]) -> None:
    st.title("AI sales assistant", icon=PAGES["AI sales assistant"])
    st.caption(
        "Answers use verified CRM data and strictly scoped, provenance-checked "
        "Hindsight memories before asking the configured Groq model."
    )
    st.info(
        "Recorded CRM and memory facts are evidence. The assistant's sales actions "
        "are suggestions, not customer statements."
    )

    chats = st.session_state.setdefault("chat_messages_by_customer", {})
    customer_id = customer["customer_id"]
    if customer_id not in chats:
        messages = []
        for suggestion in reversed(list_ai_suggestions(customer_id, limit=20)):
            messages.extend(
                [
                    {"role": "user", "content": suggestion["question"]},
                    {
                        "role": "assistant",
                        "content": suggestion["recommendation"],
                    },
                ]
            )
        chats[customer_id] = messages
    messages = chats[customer_id]
    for message in messages:
        with st.chat_message(message["role"]):
            if message.get("error"):
                st.error(message["content"])
            else:
                st.markdown(message["content"])
            if message["role"] == "assistant" and not message.get("error"):
                st.caption(
                    "AI-generated recommendation · not customer evidence"
                )

    prompt = st.chat_input(
        f"Ask about {customer['contact_name']}'s deal, risks, or next step"
    )
    if not messages:
        suggestion = st.pills(
                "Try asking",
                [
                    "What should I address next?",
                    "Summarize the customer's open concerns",
                    "How should I prepare for the next meeting?",
                ],
                key=f"assistant_suggestions_{customer['customer_id']}",
                label_visibility="collapsed",
            )
        prompt = prompt or suggestion
    if not prompt:
        return

    messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    status = st.status("Preparing a memory-grounded response", expanded=True)
    try:
        client, bank_id = memory_client_and_bank()
        status.write("Retrieving memories for this customer only.")
        memories = recall_customer_memories(
            client, bank_id, customer, prompt
        )
        status.write(f"Retrieved {len(memories)} verified customer evidence items.")
        status.write(f"Requesting a recommendation from {settings.groq_model}.")
        answer = get_agent_response(prompt, customer, memories)
        status.update(label="Response ready", state="complete")
    except (MemoryConfigurationError, MemoryServiceError, AgentError) as exc:
        status.update(label="Could not prepare a response", state="error")
        st.error(str(exc))
        messages.append(
            {
                "role": "assistant",
                "content": f"Response unavailable: {exc}",
                "error": True,
            }
        )
        return

    with st.chat_message("assistant"):
        st.markdown(answer)
        st.caption(
            "Recorded evidence is copied from verified CRM/Hindsight sources; "
            "recommendations are AI-generated."
        )
    messages.append({"role": "assistant", "content": answer})

    try:
        record_ai_suggestion(customer_id, prompt, answer)
    except (OSError, RuntimeError, sqlite3.Error):
        st.warning(
            "The recommendation is available, but it could not be saved to local "
            "conversation history. Check the local database and try again later."
        )
    else:
        st.caption(
            "Saved locally as an AI-generated recommendation; not sent to Hindsight."
        )


def render_memory(customer: dict[str, Any]) -> None:
    st.title("Persistent memory", icon=PAGES["Persistent memory"])
    st.caption(
        "Hindsight is the long-term memory layer. DealMind records sync status locally "
        "and retrieves only evidence with verified provenance and strict customer tags."
    )
    current_settings = get_settings()
    try:
        _, _, bank_id = validate_hindsight_settings(current_settings)
        configured = True
    except ValueError:
        bank_id = current_settings.hindsight_bank_id
        configured = False

    status_col, activity_col = st.columns(2)
    with status_col:
        with st.container(border=True):
            st.subheader("Customer memory status")
            st.write(f"**Customer:** {customer['contact_name']} · {customer['company']}")
            st.write(f"**Memory bank:** `{bank_id}`")
            st.write(
                f"**Hindsight connection:** "
                f"{'Configured · not yet checked' if configured else 'Not configured'}"
            )
            st.write(
                f"**User-confirmed interactions:** "
                f"{count_interactions(customer['customer_id'], source_type='user_confirmed')}"
            )
            st.write(
                f"**Local AI recommendations:** "
                f"{count_ai_suggestions(customer['customer_id'])}"
            )
            st.caption(
                "Legacy AI exchanges remain local and are excluded from factual "
                "memory retrieval."
            )
            st.caption(
                "A successful read-only check confirms API access; configuration alone "
                "does not prove connectivity."
            )
            if st.button(
                "Check Hindsight connection",
                key="memory_connection_check",
                icon=":material/sync:",
            ):
                try:
                    client, active_bank_id = memory_client_and_bank()
                    recall_customer_memories(
                        client,
                        active_bank_id,
                        customer,
                        "connection check",
                    )
                    st.session_state["hindsight_probe"] = {
                        "customer_id": customer["customer_id"],
                        "ok": True,
                        "message": "Connected. Customer-scoped memory retrieval succeeded.",
                    }
                except (MemoryConfigurationError, MemoryServiceError) as exc:
                    st.session_state["hindsight_probe"] = {
                        "customer_id": customer["customer_id"],
                        "ok": False,
                        "message": str(exc),
                    }

            probe = st.session_state.get("hindsight_probe")
            if probe and probe["customer_id"] == customer["customer_id"]:
                if probe["ok"]:
                    st.success(probe["message"])
                else:
                    st.error(probe["message"])

    with activity_col:
        with st.container(border=True):
            st.subheader("Memory isolation")
            st.write(
                "Only explicitly user-confirmed interactions are retained as customer "
                "evidence. Each uses a stable customer tag, verified-evidence tag, "
                "and idempotent document ID."
            )
            st.write(
                "Recall and reflect require both tags with `tags_match=\"all_strict\"`; "
                "legacy, untagged, and other-customer memories are excluded."
            )
            st.write(
                "AI-generated suggestions are saved locally and never retained as "
                "customer evidence."
            )

    st.subheader("Retrieve customer memories")
    with st.form("memory_recall_form"):
        recall_query = st.text_input(
            "What should Hindsight remember about this customer?",
            key="memory_recall_query",
            value=f"requirements, objections, preferences, and recent updates for {customer['contact_name']}",
        )
        recall_submitted = st.form_submit_button(
            "Recall memories",
            icon=":material/search:",
            key="memory_recall_submit",
        )
    if recall_submitted:
        st.session_state.pop("memory_recall_customer_id", None)
        st.session_state.pop("memory_recall_results", None)
        if not recall_query.strip():
            st.warning("Enter a search question before recalling memories.")
        else:
            try:
                client, active_bank_id = memory_client_and_bank()
                results = recall_customer_memories(
                    client, active_bank_id, customer, recall_query
                )
                st.session_state["memory_recall_customer_id"] = customer["customer_id"]
                st.session_state["memory_recall_results"] = results
            except (MemoryConfigurationError, MemoryServiceError) as exc:
                st.error(str(exc))
    if st.session_state.get("memory_recall_customer_id") == customer["customer_id"]:
        results = st.session_state.get("memory_recall_results", [])
        if not results:
            st.info(
                "Not recorded in verified customer evidence, or no matching "
                "verified memory was found."
            )
        for result in results:
            with st.container(border=True):
                provenance = (getattr(result, "metadata", None) or {}).get(
                    "provenance", "verified"
                )
                provenance_label = {
                    "user_confirmed": "User-confirmed historical interaction",
                    "verified_crm": "Verified CRM record",
                }.get(provenance, provenance.replace("_", " ").title())
                st.badge(
                    f"{provenance_label} · "
                    f"{getattr(result, 'type', 'historical interaction')}",
                    icon=":material/bookmark:",
                )
                st.text(getattr(result, "text", str(result)))
                if getattr(result, "context", None):
                    st.caption(f"Context: {result.context}")

    st.subheader("Reflect with Hindsight")
    with st.form("memory_reflect_form"):
        reflect_query = st.text_input(
            "Question for Hindsight reflect",
            key="memory_reflect_query",
            placeholder="What changed in the customer's priorities?",
        )
        reflect_submitted = st.form_submit_button(
            "Reflect on memories",
            icon=":material/auto_awesome:",
            key="memory_reflect_submit",
        )
    if reflect_submitted:
        st.session_state.pop("memory_reflect_customer_id", None)
        st.session_state.pop("memory_reflection", None)
        if not reflect_query.strip():
            st.warning("Enter a question before asking Hindsight to reflect.")
        else:
            try:
                client, active_bank_id = memory_client_and_bank()
                reflection = reflect_on_customer(
                    client, active_bank_id, customer, reflect_query
                )
                sources = filter_verified_customer_memories(
                    list(
                        getattr(
                            getattr(reflection, "based_on", None), "memories", []
                        )
                        or []
                    ),
                    customer,
                )
                if not sources:
                    raise AgentResponseError(
                        "Hindsight returned no cited verified source memories. "
                        "No reflection was shown; the requested fact is not recorded."
                    )
                reflection_text = getattr(reflection, "text", None)
                if not isinstance(reflection_text, str) or not reflection_text.strip():
                    raise AgentResponseError(
                        "Hindsight returned no usable reflection text."
                    )
                safe_reflection = sanitize_ai_recommendations(
                    reflection_text,
                    verified_customer_evidence_text(customer, sources),
                    str(customer.get("contact_name", "")),
                )
                st.session_state["memory_reflect_customer_id"] = customer["customer_id"]
                st.session_state["memory_reflection"] = reflection
                st.session_state["memory_reflection_text"] = safe_reflection
                st.session_state["memory_reflection_sources"] = sources
                st.session_state.pop("memory_reflection_error", None)
            except (
                MemoryConfigurationError,
                MemoryServiceError,
                AgentResponseError,
            ) as exc:
                st.session_state["memory_reflect_customer_id"] = customer["customer_id"]
                st.session_state["memory_reflection_error"] = str(exc)
                st.session_state.pop("memory_reflection", None)
    if (
        st.session_state.get("memory_reflect_customer_id") == customer["customer_id"]
        and st.session_state.get("memory_reflection_error")
    ):
        st.error(st.session_state["memory_reflection_error"])
    if st.session_state.get("memory_reflect_customer_id") == customer["customer_id"]:
        reflection = st.session_state.get("memory_reflection")
        if reflection:
            with st.container(border=True):
                st.markdown("**Hindsight synthesis**")
                st.markdown(
                    st.session_state.get("memory_reflection_text", reflection.text)
                )
                st.caption(
                    "AI-generated synthesis from verified evidence; it is not a "
                    "verbatim customer statement. Proposed dates are not confirmations."
                )
                sources = st.session_state.get("memory_reflection_sources", [])
                if sources:
                    st.markdown("**Verified historical evidence used**")
                    for source in sources:
                        st.text(getattr(source, "text", str(source)))
                else:
                    st.caption(
                        "No cited verified Hindsight evidence was returned; "
                        "customer-specific facts are not recorded."
                    )

    st.subheader("Recent memory activity")
    activity = interaction_activity(customer["customer_id"], limit=20)
    if activity.empty:
        st.caption("No customer interactions have been recorded yet.")
    else:
        st.dataframe(
            activity[
                ["Activity", "Recorded", "Evidence source", "Memory status", "Details"]
            ],
            hide_index=True,
            alt=f"Recent DealMind memory activity for {customer['contact_name']}",
        )

    pending = list_interactions(
        customer_id=customer["customer_id"],
        status="pending",
        source_type="user_confirmed",
        limit=100,
    ) + list_interactions(
        customer_id=customer["customer_id"],
        status="failed",
        source_type="user_confirmed",
        limit=100,
    )
    if pending:
        st.subheader("Retry unsynced interactions")
        st.caption(
            "Retries use the same Hindsight document IDs, so a successful retry "
            "does not create duplicate memories."
        )
        if st.button(
            f"Retry {len(pending)} unsynced interaction(s)",
            key="retry_unsynced_memories",
            type="primary",
            icon=":material/replay:",
        ):
            synced_count = 0
            for interaction in pending:
                synced, message = try_sync_interaction(interaction, customer)
                if synced:
                    synced_count += 1
                else:
                    st.error(message)
            if synced_count:
                st.success(f"Synced {synced_count} interaction(s) to Hindsight.")
            st.rerun()


def render_risk_analysis(customer: dict[str, Any]) -> None:
    st.title("Deal risk analysis", icon=PAGES["Deal risk analysis"])
    st.caption(
        "Risk signals are rules based on the saved customer record; they are not "
        "predictions or model-generated facts."
    )
    risks = analyze_deal_risks(customer)
    if not risks:
        st.success("No open risk signals were found in this CRM record.")
        return
    for risk in risks:
        with st.container(border=True):
            st.badge(
                f"{risk['severity']} risk",
                color="red" if risk["severity"] == "High" else "orange",
                icon=":material/priority_high:",
            )
            st.subheader(risk["title"])
            st.write(f"**Evidence from CRM:** {risk['evidence']}")
            st.write(f"**Recommended action:** {risk['action']}")


def render_follow_ups(customer: dict[str, Any]) -> None:
    st.title("Smart follow-ups", icon=PAGES["Smart follow-ups"])
    st.caption(
        "Review and personalize these drafts before sending. DealMind does not send "
        "messages or schedule meetings."
    )
    email, whatsapp = build_follow_up_drafts(customer)
    email_col, whatsapp_col = st.columns(2)
    with email_col:
        with st.container(border=True):
            st.subheader("Email draft")
            st.code(email, language=None, wrap_lines=True)
    with whatsapp_col:
        with st.container(border=True):
            st.subheader("WhatsApp draft")
            st.code(whatsapp, language=None, wrap_lines=True)
    st.subheader("Suggested next action")
    st.write(
        f"Follow up with {customer['contact_name']} about "
        f"{(customer.get('priorities') or customer.get('requirements') or ['their priorities'])[0]}."
    )
    st.caption(
        "Suggested follow-up reminder date (not a confirmed meeting): "
        f"{customer.get('suggested_follow_up_date', 'Not set')}"
    )


def render_meeting_prep(customer: dict[str, Any]) -> None:
    st.title("Meeting preparation", icon=PAGES["Meeting preparation"])
    st.caption(
        "The brief labels CRM history and Hindsight memories separately from suggested questions."
    )
    if st.button(
        "Load Hindsight context for this brief",
        key="meeting_memory_load",
        icon=":material/database_search:",
    ):
        st.session_state.pop("meeting_memories_customer_id", None)
        st.session_state.pop("meeting_memories", None)
        try:
            client, bank_id = memory_client_and_bank()
            memories = recall_customer_memories(
                client,
                bank_id,
                customer,
                "meeting preparation, previous objections, customer requirements, "
                "commitments, and changes in priorities",
            )
            st.session_state["meeting_memories_customer_id"] = customer["customer_id"]
            st.session_state["meeting_memories"] = memories
        except (MemoryConfigurationError, MemoryServiceError) as exc:
            st.error(str(exc))

    memories = []
    if st.session_state.get("meeting_memories_customer_id") == customer["customer_id"]:
        memories = st.session_state.get("meeting_memories", [])
    with st.container(border=True):
        st.markdown(build_meeting_brief(customer, memories))


def render_settings() -> None:
    st.title("Settings", icon=PAGES["Settings"])
    st.caption("Connection status never displays or logs credential values.")
    current_settings = get_settings()
    groq_col, hindsight_col = st.columns(2)
    with groq_col:
        with st.container(border=True):
            st.subheader("Groq")
            st.write(
                f"**API key:** {'Configured' if current_settings.groq_configured else 'Missing'}"
            )
            st.write(f"**Model:** `{current_settings.groq_model}`")
            if st.button(
                "Test Groq connection",
                key="settings_groq_test",
                icon=":material/network_check:",
            ):
                try:
                    answer = get_agent_response(
                        "Reply with a short connection-check confirmation.",
                        {"company": "Connection check", "customer_id": "connection-check"},
                    )
                    st.session_state["groq_test_result"] = answer
                    st.session_state.pop("groq_test_error", None)
                except AgentError as exc:
                    st.session_state["groq_test_error"] = str(exc)
                    st.session_state.pop("groq_test_result", None)
            if "groq_test_result" in st.session_state:
                st.success("Groq returned a response.")
            if "groq_test_error" in st.session_state:
                st.error(st.session_state["groq_test_error"])

    with hindsight_col:
        with st.container(border=True):
            st.subheader("Hindsight")
            try:
                _, _, bank_id = validate_hindsight_settings(current_settings)
                memory_configured = True
            except ValueError:
                bank_id = current_settings.hindsight_bank_id
                memory_configured = False
            st.write(
                f"**Credentials and base URL:** "
                f"{'Configured' if memory_configured else 'Missing or invalid'}"
            )
            st.write(f"**Memory bank:** `{bank_id}`")
            st.write("**SDK:** `hindsight-client 1.3.2`")
            if st.button(
                "Test Hindsight connection",
                key="settings_hindsight_test",
                icon=":material/network_check:",
            ):
                try:
                    client, active_bank_id = memory_client_and_bank()
                    recall_customer_memories(
                        client,
                        active_bank_id,
                        next(iter(SAMPLE_CUSTOMERS.values())),
                        "connection check",
                    )
                    st.session_state["settings_hindsight_test"] = (
                        "Connected. Customer-scoped recall succeeded."
                    )
                    st.session_state.pop("settings_hindsight_error", None)
                except (MemoryConfigurationError, MemoryServiceError) as exc:
                    st.session_state["settings_hindsight_error"] = str(exc)
                    st.session_state.pop("settings_hindsight_test", None)
            if "settings_hindsight_test" in st.session_state:
                st.success(st.session_state["settings_hindsight_test"])
            if "settings_hindsight_error" in st.session_state:
                st.error(st.session_state["settings_hindsight_error"])

    st.subheader("Local data and privacy")
    st.write(
        "Interaction history and sync status are stored in "
        "`data/dealmind.sqlite3`. Hindsight retains only interactions explicitly "
        "recorded or completed in the assistant. Use fictional data for demos and "
        "only store customer information you are authorized to process."
    )


with st.sidebar:
    st.title("DealMind AI", icon=":material/insights:")
    st.caption("Sales intelligence with persistent memory")
    page_name = st.selectbox("Workspace", list(PAGES), key="workspace_page")
    customer_name = st.selectbox(
        "Selected customer", list(SAMPLE_CUSTOMERS), key="selected_customer"
    )
    st.caption(
        f"Groq · {'configured' if settings.groq_configured else 'not configured'}"
    )
    st.caption(
        f"Hindsight · {'configured' if settings.hindsight_configured else 'not configured'}"
    )
    st.caption("Demo records are fictional")

selected_customer = SAMPLE_CUSTOMERS[customer_name]

if page_name == "Executive dashboard":
    render_dashboard(SAMPLE_CUSTOMERS)
elif page_name == "Customer intelligence":
    render_customer_intelligence(selected_customer)
elif page_name == "AI sales assistant":
    render_ai_assistant(selected_customer)
elif page_name == "Persistent memory":
    render_memory(selected_customer)
elif page_name == "Deal risk analysis":
    render_risk_analysis(selected_customer)
elif page_name == "Smart follow-ups":
    render_follow_ups(selected_customer)
elif page_name == "Meeting preparation":
    render_meeting_prep(selected_customer)
else:
    render_settings()

st.caption(
    "DealMind AI · Customer-specific Hindsight memory · AI recommendations are suggestions"
)
