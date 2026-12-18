import streamlit as st

from services.memory_manager import MemoryManager
from utils.helpers import get_customers, get_retrieval_history


def render():
    st.title("Customer Memory")
    st.caption(
        "Retain only facts you explicitly provide. Hindsight writes and local fallback records "
        "are labeled separately."
    )
    manager = MemoryManager()
    status = manager.hindsight.status()
    if status["connected"]:
        st.success("Hindsight connectivity verified during this session.")
    elif status["enabled"]:
        st.info("External calls are authorized; Hindsight connectivity has not been tested yet.")
    else:
        st.warning(status["error"] or "Hindsight is unavailable; local fallback is in use.")

    customers = get_customers()
    if not customers:
        st.info("Add a customer before managing customer-specific memory.")
        return

    options = {c["company_name"]: c["id"] for c in customers}
    name = st.selectbox("Customer", ["All"] + list(options))
    customer_id = None if name == "All" else options[name]

    st.subheader("Retain a customer fact")
    st.caption("Enter a durable preference, requirement, objection, or commitment. Avoid sensitive personal data.")
    with st.form("retain_customer_memory"):
        category = st.selectbox(
            "Fact type",
            ["Preference", "Requirement", "Objection", "Commitment", "Interaction", "Other"],
        )
        fact = st.text_area("Fact to retain", placeholder="Enter a fact from a real customer interaction.")
        submitted = st.form_submit_button("Retain fact")
        if submitted:
            if customer_id is None:
                st.error("Select a specific customer before retaining a fact.")
            elif not fact.strip():
                st.error("Enter a fact to retain.")
            else:
                result = manager.retain_interaction(customer_id, fact.strip(), category)
                if result.get("already_retained"):
                    st.info("This fact is already recorded as retained by Hindsight; no new API request was made.")
                elif result["retained"]:
                    st.success("Fact retained by Hindsight.")
                else:
                    st.warning("Fact saved only to the Local fallback; Hindsight retention was not confirmed.")
                if result.get("error"):
                    st.caption(result["error"])

    st.subheader("Recall customer memory")
    with st.form("recall_customer_memory"):
        query = st.text_input("What should be recalled?", placeholder="What are this customer's requirements?")
        recall_submitted = st.form_submit_button("Recall")
        if recall_submitted:
            if customer_id is None:
                st.error("Select a specific customer before recalling customer memory.")
            elif not query.strip():
                st.error("Enter a recall query.")
            else:
                recalled = manager.recall_context(customer_id, query.strip())
                if recalled:
                    if manager.hindsight.error:
                        st.warning(manager.hindsight.error)
                    st.caption("These are the results actually returned by the selected memory source.")
                    for memory in recalled:
                        st.info(f"{memory['text']}  \n**Source:** {memory['source']}")
                elif manager.hindsight.error:
                    st.warning(manager.hindsight.error)
                else:
                    st.caption("No matching memories were returned.")

    st.subheader("Memory activity ledger")
    st.caption("This locally indexed ledger records facts submitted to Hindsight or saved as local fallback.")
    categories = [""] + sorted(
        {
            memory["category"]
            for memory in manager.hindsight.list_memories(customer_id)
            if memory["category"]
        }
    )
    selected_category = st.selectbox("Memory category", categories)
    memories = manager.hindsight.list_memories(customer_id, selected_category or None)
    if memories:
        for memory in memories:
            details = (
                f"**Category:** {memory['category']} | **Source:** {memory['source']} "
                f"| **Recorded:** {memory['created_at']}"
            )
            if memory["source"] == "Hindsight":
                st.success(f"{memory['text']}\n\n{details}")
            else:
                st.info(f"{memory['text']}\n\n{details}")
    else:
        st.caption("No memory activity is recorded for this selection.")

    st.subheader("Memory retrieval history")
    retrievals = get_retrieval_history(customer_id)
    if retrievals:
        for item in retrievals[:20]:
            st.caption(
                f"{item['created_at']} | {item['source']} | "
                f"{item['result_count']} memories returned"
            )
            st.write(item["query"])
    else:
        st.caption("No memory retrievals recorded for this selection yet.")

    if customer_id is not None:
        st.divider()
        st.subheader("Delete customer memory")
        confirmed = st.checkbox(
            f"I understand this deletes {name}'s Hindsight memory bank and local memory history.",
            key=f"confirm-memory-delete-{customer_id}",
        )
        if st.button("Delete this customer's memory", disabled=not confirmed):
            result = manager.hindsight.delete_customer_memories(customer_id)
            if result["deleted"]:
                st.success("Customer memory and retrieval history deleted.")
                st.rerun()
            else:
                st.error(result["error"])

    st.caption("Use AI Sales Assistant with the same customer to generate a response from recalled context.")
