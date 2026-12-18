import streamlit as st
from dotenv import set_key
from pathlib import Path
from config.settings import settings
from services.groq_service import GroqService
from services.hindsight_service import HindsightService

def save_local_settings(values):
    env_path = Path(".env.local")
    for key, value in values.items():
        set_key(str(env_path), key, value, quote_mode="always")

def render():
    st.title("Settings")
    st.subheader("Integration status")
    st.write(
        "**Groq:** "
        + ("Configured; not verified" if settings.groq_api_key else "Not configured")
    )
    st.write("**Groq model:** " + settings.groq_model)
    st.write("**Hindsight URL:** " + ("Set; not verified" if settings.hindsight_base_url else "Not configured"))
    st.write("**Hindsight bank:** " + settings.hindsight_bank_id)
    st.write("**External API calls:** " + ("Enabled" if settings.allow_external_api_calls else "Disabled"))
    if not settings.allow_external_api_calls:
        st.info("External API calls are blocked until you explicitly enable them after replacing any exposed credentials.")
    with st.form("settings_form"):
        groq_key = st.text_input(
            "Replacement Groq API key",
            value="",
            type="password",
            help="Leave blank to keep the currently configured key. Saved credentials are never displayed.",
        )
        groq_model = st.text_input("Groq model", value=settings.groq_model)
        hindsight_key = st.text_input(
            "Replacement Hindsight API key",
            value="",
            type="password",
            help="Leave blank to keep the currently configured key. Saved credentials are never displayed.",
        )
        hindsight_url = st.text_input("Hindsight base URL", value=settings.hindsight_base_url)
        hindsight_bank = st.text_input("Hindsight bank ID", value=settings.hindsight_bank_id)
        allow_external = st.checkbox(
            "I have replaced any exposed credentials and authorize external API calls",
            value=settings.allow_external_api_calls,
        )
        save = st.form_submit_button("Save integration settings")
        if save:
            values = {
                "GROQ_MODEL": groq_model.strip() or "openai/gpt-oss-20b",
                "HINDSIGHT_BASE_URL": hindsight_url.strip() or "http://localhost:8888",
                "HINDSIGHT_BANK_ID": hindsight_bank.strip() or "dealmind-sales",
                "ALLOW_EXTERNAL_API_CALLS": "true" if allow_external else "false",
            }
            if groq_key.strip():
                values["GROQ_API_KEY"] = groq_key.strip()
            if hindsight_key.strip():
                values["HINDSIGHT_API_KEY"] = hindsight_key.strip()
            if any("\n" in value or "\r" in value for value in values.values()):
                st.error("Settings values must not contain line breaks.")
            else:
                save_local_settings(values)
                settings.groq_model = values["GROQ_MODEL"]
                settings.hindsight_base_url = values["HINDSIGHT_BASE_URL"]
                settings.hindsight_bank_id = values["HINDSIGHT_BANK_ID"]
                settings.allow_external_api_calls = allow_external
                if groq_key.strip():
                    settings.groq_api_key = groq_key.strip()
                if hindsight_key.strip():
                    settings.hindsight_api_key = hindsight_key.strip()
                st.success("Settings saved to the Git-ignored .env.local file. The existing .env was not changed.")

    test_col1,test_col2=st.columns(2)
    if test_col1.button("Test Groq"):
        groq=GroqService()
        if not groq.enabled:
            st.error("Groq test not run. Configure a key and explicitly enable external API calls first.")
        else:
            with st.spinner("Testing Groq connection..."):
                answer,error=groq.chat(
                    "Respond with exactly: Connected",
                    "Connection test",
                    temperature=0,
                    max_tokens=10,
                )
            if error:
                st.error(error)
            else:
                st.success("Groq connection successful.")
    if test_col2.button("Test Hindsight"):
        hindsight=HindsightService()
        result = hindsight.check_connection()
        if result["connected"]:
            st.success("Hindsight connectivity verified.")
        else:
            st.error(result["error"] or "Hindsight connectivity could not be verified.")
    st.divider()
    st.subheader("Customer data")
    st.info("Customer records are never seeded or reset automatically. Add real customer information from the Customers page.")
    st.divider()
    st.subheader("API setup")
    st.code(
        "GROQ_API_KEY=your_replacement_key\n"
        "GROQ_MODEL=openai/gpt-oss-20b\n"
        "HINDSIGHT_API_KEY=your_replacement_key\n"
        "HINDSIGHT_BASE_URL=http://localhost:8888\n"
        "HINDSIGHT_BANK_ID=dealmind-sales\n"
        "ALLOW_EXTERNAL_API_CALLS=false"
    )
    st.info("Set credentials in .env or this form. Keys remain server-side and are never displayed.")
