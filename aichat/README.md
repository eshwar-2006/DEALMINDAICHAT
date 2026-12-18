# DealMind AI

DealMind AI is a Streamlit sales workspace that combines customer records, deal analysis, AI-assisted sales writing, and customer-scoped long-term memory.

## What it does

- Maintains customer, interaction, and follow-up records in SQLite.
- Analyzes recorded deal risks and presents pipeline analytics.
- Retrieves customer-specific memory before assistant and follow-up requests.
- Uses Groq for generated responses when credentials are configured and external calls are explicitly enabled.
- Uses the official Hindsight Python client for long-term memory when available and authorized.
- Provides a clearly labeled SQLite local fallback when Hindsight is unavailable.
- Keeps short conversation history in the current Streamlit session; it is not a permanent transcript.

The app does not seed customer records. Add real, consented customer information from **Customers**. Existing database records are left in place.

## Architecture

```text
Streamlit UI (app.py, pages/)
  ├─ SQLite: customers, interactions, memory activity ledger, follow-ups
  └─ Services
       ├─ SalesAgent → customer-scoped Hindsight recall → Groq response
       ├─ FollowupGenerator → customer-scoped Hindsight recall → Groq draft
       ├─ DealAnalyzer → deterministic scoring from recorded data
       └─ HindsightService → official Hindsight SDK, or explicitly labeled SQLite fallback
```

Each customer uses a separate Hindsight bank derived from the customer ID. SQLite holds the app's local records and a local activity ledger; a ledger row is not itself proof of Hindsight retention. The UI reports successful Hindsight retention only after the SDK call succeeds. Local fallback recall results are always labeled **Local fallback**.

This starter does not implement authentication or multi-tenant authorization. Customer IDs are data separation within this local app, not an access-control boundary. Do not deploy it for multiple users or sensitive production data without adding authentication, authorization, tenant isolation, and appropriate privacy controls.

## Requirements

- Windows 10/11
- Python 3.11+
- Streamlit 1.50+
- Groq credentials for AI generation
- A running Hindsight server or Hindsight Cloud account for actual long-term memory

## Install and run

From PowerShell in the project directory:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
py -3 -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
py -3 -m streamlit run app.py
```

The app creates the SQLite schema on startup. It does not create or reset customer records. Do not copy `.env.example` over an existing `.env`.

## Configuration and secrets

Configure these values in `.env` or the Git-ignored `.env.local` file:

```text
GROQ_API_KEY=your_replacement_key
GROQ_MODEL=openai/gpt-oss-20b
HINDSIGHT_API_KEY=your_replacement_key
HINDSIGHT_BASE_URL=http://localhost:8888
HINDSIGHT_BANK_ID=dealmind-sales
ALLOW_EXTERNAL_API_CALLS=false
```

The default `ALLOW_EXTERNAL_API_CALLS=false` prevents outbound Groq and Hindsight requests. Revoke any previously exposed credentials, configure replacements, then explicitly enable external calls in **Settings**. Use **Test Groq** and **Test Hindsight** to check each service separately. These actions make real network requests; offline tests do not.

The Settings form writes to `.env.local`, not `.env`. Both files are excluded by `.gitignore`. Never commit credentials or paste them into logs, screenshots, issue trackers, or source code.

## Groq integration

The default configured model is `openai/gpt-oss-20b`. Set `GROQ_MODEL` explicitly if using another model available to your account. Groq calls are made only from Python services and require both a configured key and the external-call opt-in. Provider errors are converted to safe user-facing messages; raw exception text and credentials are not displayed.

## Hindsight memory

Install and operate Hindsight according to the official server deployment instructions. Set `HINDSIGHT_BASE_URL` to its API URL and set `HINDSIGHT_API_KEY` when required by that deployment. The app uses `hindsight-client` 1.3.2 or newer and performs retain/recall calls only when external calls are enabled.

In **Customer Memory**, enter an actual, appropriate customer fact to retain and use Recall to inspect returned context. A successful operation is labeled **Hindsight**; if the request fails or the integration is disabled, the app may save the fact to SQLite and labels it **Local fallback**. The Customer Memory page is a local activity ledger, not a live dump of the Hindsight bank.

Customer memory deletion removes the Hindsight bank when that bank has locally recorded Hindsight entries and the authorized service is reachable. If remote deletion fails, local memory records are kept. Deleting a customer also requires Hindsight cleanup when applicable.

## Main workflows

1. Add a customer and record interactions in **Customers**.
2. Explicitly opt a meaningful interaction into long-term memory, or enter a fact in **Customer Memory**.
3. Use **Recall** to verify the source and returned facts.
4. Ask a customer-specific question in **AI Sales Assistant**. The app retrieves customer memory before calling Groq.
5. Prepare a meeting or generate a follow-up; inspect memory provenance and edit/save the draft.
6. Use **Deal Intelligence**, **Dashboard**, and **Analytics** for recorded data.

Follow-up messages are not sent automatically. AI answers and live memory behavior require working external services; the app does not substitute canned AI responses when a service fails.

## Tests

```powershell
py -3 -m pip install pytest
py -3 -m pytest -q
```

The offline suite uses temporary SQLite databases and mocks external SDK calls. It does not validate live credentials, model availability, Hindsight server connectivity, or deployment behavior.

## Deployment and known limitations

- Local SQLite storage is intended for a single-user demonstration, not concurrent production use.
- No authentication, role management, or tenant-level authorization is implemented.
- Conversation history is session-only and is cleared when the Streamlit session ends.
- There is no streaming response implementation.
- Live Groq and Hindsight connectivity must be tested with replacement credentials and an available service before a demo.
- Hindsight outage fallback is local SQLite and is not equivalent to Hindsight memory.

See [DEMO_SCRIPT.md](./DEMO_SCRIPT.md) for a truthful live walkthrough and [HACKATHON_SUBMISSION.md](./HACKATHON_SUBMISSION.md) for the submission checklist and current verification boundaries.
