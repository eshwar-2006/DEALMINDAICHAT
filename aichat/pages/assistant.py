import streamlit as st

from services.sales_agent import SalesAgent
from utils.helpers import get_customers


def render():
    st.title("AI Sales Assistant")
    customers = get_customers()
    if not customers:
        st.info("Add a customer before using the assistant.")
        return

    options = {customer["company_name"]: customer["id"] for customer in customers}
    name = st.selectbox("Customer context", ["All customers"] + list(options))
    customer_id = options.get(name)
    conversation_key = str(customer_id if customer_id is not None else "all")
    conversations = st.session_state.setdefault("sales_conversations", {})
    history = conversations.setdefault(conversation_key, [])

    st.subheader("Conversation")
    if not history:
        st.caption("No messages in this session yet.")
    for index, turn in enumerate(history):
        with st.chat_message(turn["role"]):
            st.write(turn["content"])
            if turn.get("memory_error"):
                st.warning(turn["memory_error"])
            if turn.get("memories"):
                with st.expander("Memory context used"):
                    for memory in turn["memories"]:
                        customer = memory.get("customer_name")
                        label = f"{customer}: " if customer else ""
                        st.write(f"- {label}{memory['text']} (**{memory['source']}**)")

    question = st.text_area(
        "Ask DealMind",
        placeholder="What did this customer say about pricing?",
        key=f"assistant-question-{conversation_key}",
    )
    ask_col, clear_col = st.columns(2)
    if ask_col.button("Ask assistant", type="primary"):
        if not question.strip():
            st.error("Enter a question.")
        else:
            customer_name = name
            with st.spinner("Recalling relevant memory and generating a response..."):
                answer, memories, error, memory_error = SalesAgent().answer(
                    customer_id,
                    customer_name,
                    question.strip(),
                    history=history,
                    customers=customers,
                )
            if memory_error:
                st.warning(memory_error)
            if error:
                st.error(error)
            else:
                history.extend(
                    [
                        {"role": "user", "content": question.strip()},
                        {
                            "role": "assistant",
                            "content": answer,
                            "memories": memories,
                            "memory_error": memory_error,
                        },
                    ]
                )
                st.rerun()

    if clear_col.button("Clear this conversation"):
        conversations[conversation_key] = []
        st.rerun()
