import streamlit as st
import plotly.express as px
import pandas as pd
from utils.helpers import get_customers, get_interactions, get_memory_records, get_followups
from services.deal_analyzer import DealAnalyzer

def render():
    st.title("Executive Dashboard")
    st.caption("Pipeline overview based on saved customer records.")
    customers = get_customers()
    interactions = get_interactions()
    memories = get_memory_records()
    followup_records = get_followups()
    analyzer = DealAnalyzer()
    at_risk = sum(
        analyzer.analyze(
            customer,
            [item for item in interactions if item["customer_id"] == customer["id"]],
        )["classification"] == "High"
        for customer in customers
    )
    cols = st.columns(6)
    cards = [
        ("Total Customers", len(customers)),
        ("Active Deals", sum(c["deal_stage"] not in ("Closed Won","Closed Lost") for c in customers)),
        ("Deals at Risk", at_risk),
        ("Follow-ups Pending", sum(not f["completed"] for f in followup_records)),
        ("Total Interactions", len(interactions)),
        ("Memory Records", len(memories)),
    ]
    for col, (label, value) in zip(cols, cards):
        col.metric(label, value)
    left, right = st.columns(2)
    if customers:
        df = pd.DataFrame(customers)
        pipeline = df.groupby("deal_stage", as_index=False)["deal_value"].sum()
        left.plotly_chart(
            px.bar(
                pipeline,
                x="deal_stage",
                y="deal_value",
                title="Sales Pipeline",
                color_discrete_sequence=["#6757D9"],
            ),
            width="stretch",
        )
        right.plotly_chart(
            px.pie(
                df,
                names="deal_stage",
                title="Deal Status Distribution",
                hole=.55,
                color_discrete_sequence=px.colors.sequential.Purples_r,
            ),
            width="stretch",
        )
    a, b = st.columns(2)
    with a:
        st.subheader("Recent customer interactions")
        for item in interactions[:6]:
            customer = next((c for c in customers if c["id"] == item["customer_id"]), None)
            customer_name = customer["company_name"] if customer else f"Customer {item['customer_id']}"
            st.write(f"**{customer_name}** - {item['summary']}")
            st.caption(f"{item['interaction_type']} | {item['occurred_at']} | {item['sentiment']}")
    with b:
        st.subheader("Deals requiring attention")
        for c in [x for x in customers if x["priority"] in ("High","Critical")][:6]:
            st.warning(f"**{c['company_name']}** - {c['deal_stage']} - ${c['deal_value']:,.0f}")
    st.subheader("Recent AI memory activity")
    if memories:
        for memory in memories[:8]:
            customer = next((c for c in customers if c["id"] == memory["customer_id"]), None)
            customer_name = customer["company_name"] if customer else f"Customer {memory['customer_id']}"
            st.info(f"{customer_name}: {memory['text']}  \n**Category:** {memory['category']} | **Source:** {memory['source']} | **Time:** {memory['created_at']}")
    else:
        st.caption("No memory records yet.")
