import streamlit as st
import pandas as pd
import re
from datetime import datetime
from utils.helpers import get_customers, get_customer, save_customer, delete_customer, add_interaction
from services.memory_manager import MemoryManager
from services.hindsight_service import HindsightService

FIELDS = ["company_name","contact_person","email","industry","company_size","deal_value","deal_stage","priority","rep","last_interaction","next_followup","preferences","known_objections","competitors","notes"]

def is_valid_date(value):
    try:
        parsed = datetime.strptime(value, "%Y-%m-%d")
        return parsed.strftime("%Y-%m-%d") == value
    except ValueError:
        return False

def is_valid_email(value):
    return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value.strip()))

def render():
    st.title("Customers")
    search = st.text_input("Search")
    customers = get_customers()
    industries = [""] + sorted({c["industry"] for c in customers if c["industry"]})
    stages = [""] + sorted({c["deal_stage"] for c in customers if c["deal_stage"]})
    c1,c2 = st.columns(2)
    industry = c1.selectbox("Industry", industries)
    stage = c2.selectbox("Deal stage", stages)
    sort_by = st.selectbox("Sort", ["Company name","Deal value (high)","Deal value (low)","Next follow-up","Priority"])
    filtered = get_customers(search, industry, stage, sort_by)
    if filtered:
        st.download_button(
            "Download customer CSV",
            pd.DataFrame(filtered).to_csv(index=False).encode("utf-8"),
            file_name="dealmind-customers.csv",
            mime="text/csv",
        )
    for c in filtered:
        with st.expander(f"{c['company_name']} - {c['deal_stage']} - ${c['deal_value']:,.0f}", expanded=False):
            st.write(f"**Contact:** {c['contact_person']} ({c['email']})")
            st.write(f"**Industry:** {c['industry']} | **Priority:** {c['priority']} | **Rep:** {c['rep']}")
            st.write(f"**Objections:** {c['known_objections'] or 'None recorded'}")
            st.write(f"**Competitors:** {c['competitors'] or 'None recorded'}")
            col1,col2=st.columns(2)
            if col1.button("Edit", key=f"edit{c['id']}"):
                st.session_state.edit_customer_id=c["id"]
                st.rerun()
            if col2.button("Delete", key=f"del{c['id']}"):
                st.session_state.confirm_delete_customer=c["id"]
                st.rerun()

    confirm_id = st.session_state.get("confirm_delete_customer")
    if confirm_id:
        confirm_customer = get_customer(confirm_id)
        if confirm_customer:
            st.warning(
                f"Delete {confirm_customer['company_name']} and its local interactions, memories, "
                "and follow-ups? Hindsight memory deletion also requires an authorized Hindsight connection."
            )
            yes,no = st.columns(2)
            if yes.button("Confirm delete", type="primary", key="confirm_delete"):
                memory_result = HindsightService().delete_customer_memories(confirm_id)
                if not memory_result["deleted"]:
                    st.error(memory_result["error"])
                else:
                    delete_customer(confirm_id)
                    st.session_state.pop("confirm_delete_customer", None)
                    st.session_state.pop("edit_customer_id", None)
                    st.success("Customer deleted.")
                    st.rerun()
            if no.button("Cancel", key="cancel_delete"):
                st.session_state.pop("confirm_delete_customer", None)
                st.rerun()

    edit_id = st.session_state.get("edit_customer_id")
    existing = get_customer(edit_id) if edit_id else None
    with st.expander("Add / edit customer", expanded=bool(edit_id)):
        with st.form("customer_form"):
            values = existing or {f:"" for f in FIELDS}
            company_name = st.text_input("Company name*", value=values.get("company_name",""))
            contact_person = st.text_input("Contact person", value=values.get("contact_person",""))
            email = st.text_input("Email", value=values.get("email",""))
            industry = st.text_input("Industry", value=values.get("industry",""))
            company_size = st.text_input("Company size", value=values.get("company_size",""))
            deal_value = st.number_input("Deal value", min_value=0.0, value=float(values.get("deal_value") or 0))
            deal_stage = st.selectbox("Deal stage", ["Prospect","Discovery","Qualification","Negotiation","Proposal","Trial","Contract Review","Closed Won","Closed Lost"], index=max(0,["Prospect","Discovery","Qualification","Negotiation","Proposal","Trial","Contract Review","Closed Won","Closed Lost"].index(values.get("deal_stage","Prospect")) if values.get("deal_stage") in ["Prospect","Discovery","Qualification","Negotiation","Proposal","Trial","Contract Review","Closed Won","Closed Lost"] else 0))
            priority = st.selectbox("Priority", ["Low","Medium","High","Critical"], index=["Low","Medium","High","Critical"].index(values.get("priority","Medium")) if values.get("priority") in ["Low","Medium","High","Critical"] else 1)
            rep = st.text_input("Assigned representative", value=values.get("rep",""))
            last_interaction = st.text_input("Last interaction (YYYY-MM-DD)", value=values.get("last_interaction",""))
            next_followup = st.text_input("Next follow-up (YYYY-MM-DD)", value=values.get("next_followup",""))
            preferences = st.text_area("Preferences", value=values.get("preferences",""))
            known_objections = st.text_area("Known objections", value=values.get("known_objections",""))
            competitors = st.text_area("Competitors mentioned", value=values.get("competitors",""))
            notes = st.text_area("Notes", value=values.get("notes",""))
            submitted = st.form_submit_button("Save customer")
            if submitted:
                if not company_name.strip():
                    st.error("Company name is required.")
                elif email and not is_valid_email(email):
                    st.error("Enter a valid email address.")
                elif last_interaction and not is_valid_date(last_interaction):
                    st.error("Last interaction must use YYYY-MM-DD.")
                elif next_followup and not is_valid_date(next_followup):
                    st.error("Next follow-up must use YYYY-MM-DD.")
                else:
                    data = dict(company_name=company_name,contact_person=contact_person,email=email,industry=industry,company_size=company_size,deal_value=deal_value,deal_stage=deal_stage,priority=priority,rep=rep,last_interaction=last_interaction,next_followup=next_followup,preferences=preferences,known_objections=known_objections,competitors=competitors,notes=notes)
                    save_customer(data, edit_id)
                    st.session_state.pop("edit_customer_id", None)
                    st.success("Customer saved.")
                    st.rerun()
            if edit_id and st.form_submit_button("Cancel edit"):
                st.session_state.pop("edit_customer_id", None)
                st.rerun()

    if edit_id:
        with st.expander("Add customer interaction", expanded=True):
            with st.form("interaction_form"):
                summary = st.text_area("Interaction summary")
                interaction_type = st.selectbox("Interaction type", ["Conversation","Meeting","Email","Call","Trial","Technical","Proposal"])
                sentiment = st.selectbox("Sentiment", ["Positive","Neutral","Concerned","Negative"])
                retain_memory = st.checkbox("Retain this interaction in long-term memory", value=False)
                submitted = st.form_submit_button("Save interaction")
                if submitted:
                    if not summary.strip():
                        st.error("Interaction summary is required.")
                    else:
                        add_interaction(edit_id, summary.strip(), interaction_type, sentiment)
                        if retain_memory:
                            result = MemoryManager().retain_interaction(
                                edit_id,
                                f"{interaction_type}: {summary.strip()}",
                                "Interaction",
                            )
                            if result["retained"]:
                                st.success("Interaction saved; its facts were retained by Hindsight.")
                            else:
                                st.warning("Interaction saved; its memory was saved only to the Local fallback.")
                            if result.get("error"):
                                st.caption(result["error"])
                        else:
                            st.success("Interaction saved. No long-term memory was retained.")
