import streamlit as st
import plotly.express as px
import pandas as pd
from utils.helpers import get_customers,get_interactions,get_memory_records,get_followups

def render():
    st.title("Analytics")
    customers=get_customers()
    interactions=get_interactions()
    memories=get_memory_records()
    followups=get_followups()
    if not customers:
        st.info("Load demo data from Settings.")
        return
    df=pd.DataFrame(customers)
    c1,c2,c3=st.columns(3)
    c1.metric("Customer interactions",len(interactions))
    c2.metric("Pipeline value",f"${df['deal_value'].sum():,.0f}")
    c3.metric("Average deal",f"${df['deal_value'].mean():,.0f}")
    a,b,c=st.columns(3)
    a.metric("Memory records",len(memories))
    b.metric("Pending follow-ups",sum(not f["completed"] for f in followups))
    completion=(sum(bool(f["completed"]) for f in followups)/len(followups)*100) if followups else 0
    c.metric("Follow-up completion",f"{completion:.0f}%")
    left,right=st.columns(2)
    left.plotly_chart(
        px.bar(
            df,
            x="company_name",
            y="deal_value",
            color="deal_stage",
            title="Deal value by customer and stage",
        ),
        width="stretch",
    )
    risk=df["priority"].value_counts().rename_axis("Priority").reset_index(name="Count")
    right.plotly_chart(
        px.pie(
            risk,
            names="Priority",
            values="Count",
            title="Customer priority distribution",
            hole=.55,
        ),
        width="stretch",
    )
    if interactions:
        idf=pd.DataFrame(interactions)
        sent=idf.groupby("sentiment").size().reset_index(name="Interactions")
        st.plotly_chart(
            px.bar(
                sent,
                x="sentiment",
                y="Interactions",
                title="Customer sentiment from recorded interactions",
                color="sentiment",
            ),
            width="stretch",
        )
    st.subheader("Common recorded objections")
    for c in customers:
        if c["known_objections"]:
            st.write(f"**{c['company_name']}:** {c['known_objections']}")
    st.subheader("Frequently mentioned competitors")
    competitors=[c["competitors"] for c in customers if c["competitors"]]
    st.write(" | ".join(competitors))
