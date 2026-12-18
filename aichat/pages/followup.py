import streamlit as st

from config.database import get_db
from services.followup_generator import FollowupGenerator
from utils.helpers import get_customers, get_followups, mark_followup_completed


def render():
    st.title("Follow-up Generator")
    customers = get_customers()
    if not customers:
        st.info("Add a customer before generating a follow-up.")
        return

    options = {customer["company_name"]: customer["id"] for customer in customers}
    name = st.selectbox("Customer", list(options))
    kind = st.selectbox(
        "Message type",
        [
            "Professional email",
            "Friendly follow-up",
            "Pricing objection response",
            "Meeting recap",
            "Proposal follow-up",
            "Re-engagement message",
        ],
    )
    customer_id = options[name]
    context_key = (customer_id, kind)
    if st.session_state.get("followup_context") != context_key:
        st.session_state.followup_context = context_key
        st.session_state.followup_message = ""
        st.session_state.followup_memories = []
        st.session_state.followup_record_id = None

    generate_col, regenerate_col = st.columns(2)
    if generate_col.button("Generate", type="primary"):
        customer = next(item for item in customers if item["id"] == customer_id)
        generator = FollowupGenerator()
        (message, error), memories = generator.generate(customer, kind)
        if generator.memory.hindsight.error:
            st.warning(generator.memory.hindsight.error)
        if error:
            st.error(error)
        else:
            st.session_state.followup_message = message
            st.session_state.followup_memories = memories
            st.session_state.followup_record_id = None

    if regenerate_col.button("Regenerate"):
        customer = next(item for item in customers if item["id"] == customer_id)
        generator = FollowupGenerator()
        (message, error), memories = generator.generate(customer, kind)
        if generator.memory.hindsight.error:
            st.warning(generator.memory.hindsight.error)
        if error:
            st.error(error)
        else:
            st.session_state.followup_message = message
            st.session_state.followup_memories = memories
            st.session_state.followup_record_id = None

    message = st.text_area(
        "Editable message",
        value=st.session_state.followup_message,
        height=260,
    )
    st.session_state.followup_message = message

    save_col, download_col = st.columns(2)
    if save_col.button("Save draft", disabled=not message.strip()):
        record_id = st.session_state.followup_record_id
        with get_db() as con:
            if record_id:
                updated = con.execute(
                    "UPDATE followups SET message=?, message_type=? "
                    "WHERE id=? AND customer_id=?",
                    (message, kind, record_id, customer_id),
                ).rowcount
                if not updated:
                    record_id = None
            if not record_id:
                cursor = con.execute(
                    "INSERT INTO followups(customer_id,message,message_type) VALUES (?,?,?)",
                    (customer_id, message, kind),
                )
                record_id = cursor.lastrowid
            con.commit()
        st.session_state.followup_record_id = record_id
        st.success("Draft saved.")

    if message.strip():
        download_col.download_button(
            "Download message",
            message.encode("utf-8"),
            file_name=f"{name.replace(' ', '-').lower()}-{kind.lower().replace(' ', '-')}.txt",
            mime="text/plain",
        )
        st.caption("No email is sent automatically.")

    if st.session_state.followup_memories:
        with st.expander("Memory used"):
            for memory in st.session_state.followup_memories:
                st.write(f"- {memory['text']} (**{memory['source']}**) ")

    st.divider()
    st.subheader("Follow-up history")
    for followup in get_followups(customer_id):
        label = "Completed" if followup["completed"] else "Pending"
        st.write(f"**{followup['message_type']}** - {label} - {followup['created_at']}")
        st.text_area(
            "Saved message",
            value=followup["message"],
            height=180,
            key=f"saved-followup-{followup['id']}",
            disabled=True,
        )
        if not followup["completed"]:
            if st.button("Mark completed", key=f"complete-followup-{followup['id']}"):
                mark_followup_completed(followup["id"], True)
                st.success("Follow-up marked completed.")
                st.rerun()
