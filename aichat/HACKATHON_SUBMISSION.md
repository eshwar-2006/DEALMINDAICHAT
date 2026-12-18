# DealMind AI — submission brief

## Problem

Sales teams must repeatedly reconstruct customer preferences, requirements, objections, commitments, and deal context. Missing context makes follow-ups less relevant and can cause commitments to be overlooked.

## Solution

DealMind is a customer-scoped sales workspace. It combines structured SQLite records and deal-risk analysis with AI-assisted sales tasks. When authorized and available, it retrieves long-term context from Hindsight before asking Groq to generate an answer or draft.

## Technical approach

- **UI:** Streamlit pages for dashboard, assistant, customer management, memory activity, deal intelligence, meeting preparation, follow-ups, analytics, and settings.
- **Structured records:** SQLite stores customer records, interactions, follow-ups, retrieval history, and a local memory activity ledger.
- **LLM:** Groq service abstraction with a configurable model. Current default: `openai/gpt-oss-20b`.
- **Long-term memory:** Official Hindsight SDK calls use one bank per customer ID. Failed or disabled Hindsight operations are labeled and handled as SQLite local fallback, not represented as successful Hindsight writes.
- **Privacy controls:** External calls are disabled by default; settings require explicit opt-in. Customer facts are manually entered or explicitly opted in from an interaction.

## Innovation

The demonstration emphasizes memory provenance rather than a canned “AI remembers” claim. A presenter can retain a supplied fact, inspect the actual source, recall it, and ask the assistant to use that retrieved context. Local fallback, provider errors, and unverified integrations remain visible.

## Verification status

- Offline unit tests: **16 passed** in the latest run.
- Python syntax check: **23 source files parsed**.
- Groq live request: **NOT VERIFIED**; no API call was made.
- Hindsight connectivity: **NOT VERIFIED**; no API call was made.
- Production deployment: **PARTIALLY COMPLETE**; authentication, multi-tenant authorization, and production database operations are not implemented.

## Submission checklist

- [ ] Revoke and replace any previously exposed API credentials.
- [ ] Configure the replacement credentials without committing them.
- [ ] Run separate live Groq and Hindsight checks with explicit authorization.
- [ ] Rehearse the walkthrough in [DEMO_SCRIPT.md](./DEMO_SCRIPT.md).
- [ ] Confirm the Hindsight result label is genuine before presenting persistent memory.
- [ ] Avoid real confidential customer information in public demos.
- [ ] Disclose the single-user/local SQLite and no-auth limitations.
