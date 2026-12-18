import streamlit as st
import plotly.graph_objects as go
from utils.helpers import get_customers,get_customer,get_interactions
from services.deal_analyzer import DealAnalyzer

def render():
    st.title("Deal Intelligence")
    customers=get_customers()
    if not customers:
        st.info("Add or load a customer before analyzing deal risk.")
        return
    options={c["company_name"]:c["id"] for c in customers}
    name=st.selectbox("Select customer",list(options))
    if name:
        cid=options[name]
        customer=get_customer(cid)
        interactions=get_interactions(cid)
        result=DealAnalyzer().analyze(customer,interactions)
        col1,col2=st.columns([1,2])
        with col1:
            fig=go.Figure(go.Indicator(mode="gauge+number",value=result["score"],title={"text":"Risk score"},gauge={"axis":{"range":[0,100]},"bar":{"color":"#6757D9"},"steps":[{"range":[0,35],"color":"#DCFCE7"},{"range":[35,65],"color":"#FEF3C7"},{"range":[65,100],"color":"#FEE2E2"}]}))
            st.plotly_chart(fig, width="stretch")
            st.metric("Classification",result["classification"])
        with col2:
            st.subheader("Recorded risk reasons")
            for reason in result["reasons"]:
                st.write("- "+reason)
            st.subheader("Recommended next action")
            st.info(result["action"])
            st.subheader("Historical interactions")
            for i in interactions:
                st.caption(f"{i['occurred_at']} | {i['interaction_type']} | {i['sentiment']}")
                st.write(i["summary"])
