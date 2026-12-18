import streamlit as st
from utils.helpers import get_customers
from services.groq_service import GroqService
from services.memory_manager import MemoryManager

def render():
    st.title("Meeting Preparation")
    customers=get_customers()
    if not customers:
        st.info("Add or load a customer before preparing a meeting.")
        return
    options={c["company_name"]:c["id"] for c in customers}
    name=st.selectbox("Customer",list(options))
    if st.button("Prepare briefing",type="primary"):
        c=next(x for x in customers if x["id"]==options[name])
        manager=MemoryManager()
        memories=manager.recall_context(c["id"],"meeting requirements objections competitors commitments unresolved questions")
        if manager.hindsight.error:
            st.warning(manager.hindsight.error)
        context=manager.format_context(memories)
        prompt=f"""Prepare a meeting briefing for {c['company_name']}.
Deal stage: {c['deal_stage']}
Known objections: {c['known_objections']}
Preferences: {c['preferences']}
Competitors: {c['competitors']}
Notes: {c['notes']}
Historical memory:
{context}
Include: customer overview, requirements, objections, commitments, unresolved questions,
recommended agenda, suggested questions, and negotiation strategy. Separate confirmed facts from hypotheses."""
        answer,error=GroqService().chat("You are a sales meeting preparation assistant.",prompt)
        if error:
            st.error(error)
            st.write("**Confirmed recorded data**")
            st.write(context)
        else:
            st.write(answer)
        with st.expander("Visible historical context"):
            for m in memories:
                st.write(f"- {m['text']} (**{m['source']}**)")
