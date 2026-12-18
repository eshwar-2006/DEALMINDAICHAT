import streamlit as st
from config.database import init_db
from pages.dashboard import render as dashboard
from pages.assistant import render as assistant
from pages.customers import render as customers
from pages.customer_memory import render as customer_memory
from pages.deal_intelligence import render as deal_intelligence
from pages.meeting_prep import render as meeting_prep
from pages.followup import render as followup
from pages.analytics import render as analytics
from pages.settings import render as settings

def render_app():
    st.markdown("""
<style>
.stApp {background:#F6F7FB;}
[data-testid="stSidebar"] {background:#111827;}
[data-testid="stSidebar"] * {color:#E5E7EB;}
[data-testid="stMetric"] {background:white;border:1px solid #E8EAF2;border-radius:14px;padding:16px;box-shadow:0 4px 14px rgba(20,25,50,.05);}
.stButton>button {border-radius:10px;border:1px solid #6757D9;color:#6757D9;font-weight:600;}
.stButton>button[kind="primary"] {background:#6757D9;color:white;}
h1,h2,h3 {color:#172033;}
.block-container {padding-top:2rem;}
</style>
""",unsafe_allow_html=True)

    init_db()

    with st.sidebar:
        st.markdown("# DealMind AI")
        st.caption("Sales Intelligence Agent")
        page=st.radio("Navigate",[
            "Dashboard","AI Sales Assistant","Customers","Customer Memory",
            "Deal Intelligence","Meeting Preparation","Follow-up Generator","Analytics","Settings"
        ],label_visibility="collapsed")
        st.caption("Sales intelligence workspace")

    renders={
        "Dashboard":dashboard,"AI Sales Assistant":assistant,"Customers":customers,
        "Customer Memory":customer_memory,"Deal Intelligence":deal_intelligence,
        "Meeting Preparation":meeting_prep,"Follow-up Generator":followup,
        "Analytics":analytics,"Settings":settings
    }
    renders[page]()

st.set_page_config(page_title="DealMind AI",page_icon="D",layout="wide")
st.navigation(
    [st.Page(render_app, title="DealMind AI", default=True)],
    position="hidden",
).run()
