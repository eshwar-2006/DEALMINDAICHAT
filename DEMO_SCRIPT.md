# DealMind AI Public Demo

**Target length:** 3â€“4 minutes
**Mode:** Root `app.py`, public-safe, offline demonstration
**Data:** Fictional sample customers and session-local simulated memory
**Provider calls:** None. Do not claim that Hindsight or Groq is used in this
walkthrough.

## Preflight

- Start `streamlit run app.py` from this project directory.
- Confirm the sidebar shows **PUBLIC DEMO MODE**.
- Explain that all customer and deal information is fictional.
- Keep the operator-only `DEALMIND_ALLOW_PRIVATE_LOCAL_MODE` override unset.

## Walkthrough

1. **Pipeline context (30 seconds).** On Executive dashboard, point out that the
   pipeline, follow-ups, and risk signals are fictional examples.
2. **Customer context (30 seconds).** Open Customer intelligence and show the
   read-only Alex Morgan / TechNova sample profile. Point out that customer
   creation and editing are unavailable.
3. **Simulate learning (45 seconds).** Open Persistent memory. Read the banner
   explaining that this is simulated, then click **Simulate fictional customer
   confirmation**. Explain that Alex â€œconfirmsâ€ reducing implementation time as
   the top priority; this is a scripted example stored only in this visitor's
   Streamlit session.
4. **Recall in a later interaction (45 seconds).** Click **Recall priority in a
   later interaction**. Point out the **SIMULATED RECALL Â· NOT HINDSIGHT** label.
   The displayed priority was read from session state, not from a provider.
5. **Use the session demonstration (30 seconds).** Open AI sales assistant and
   ask how to prepare. The fixed demo response reflects the simulated priority
   and is labeled **SIMULATED RESPONSE Â· NOT GROQ**.
6. **Show boundaries (30 seconds).** Open Settings and point out that Groq,
   Hindsight, and SQLite are disabled. Reopen another browser session or reset
   the demo memory to show that this is not durable customer storage.

## Claims to make

- DealMind illustrates how customer priorities could inform a later interaction.
- The guided memory and assistant results are simulated locally for this public
  demonstration.
- The public entry point does not access the database or call Groq or Hindsight.
- The separate private local application contains provider integrations, but
  those integrations are not invoked in this public demo.

Do not claim live retention, recall, reflection, customer isolation in a real
provider bank, or Groq generation based on this scripted walkthrough.
