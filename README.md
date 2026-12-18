# DealMind AI

DealMind AI demonstrates sales intelligence with a guided memory-learning
experience. The root `app.py` is a **public-safe, fictional demo**: it uses
read-only sample profiles, visitor-local Streamlit session state, and canned
responses. It does not read `.env` or Streamlit secrets, access SQLite, or call
Groq or Hindsight.

The previous full integration UI is preserved in `private_app.py`. It is a
controlled local workbench, not the public demo or a multi-tenant application.
The tracked `aichat/` folder is a separate legacy implementation.

Companion materials: [hackathon readiness](HACKATHON_READINESS.md),
[Band AI status](BAND_AI_INTEGRATION.md), [public demo script](DEMO_SCRIPT.md),
and [submission checklist](SUBMISSION_CHECKLIST.md).

## Run the public demo

The demo needs no API credentials and makes no provider requests. From this
directory, using Python 3.13 (the locally verified version):

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
streamlit run app.py
```

The dashboard, customer profiles, deal risks, follow-up drafts, and meeting brief
are fictional examples. The Persistent memory page lets a visitor simulate Alex
Morgan confirming that reducing implementation time is the top priority, then
recall that detail in a later interaction. The simulated memory exists only in
that Streamlit session, is labeled as simulated, and is not a Hindsight result.
The assistant uses fixed demonstration responses and labels them as not Groq.

The public entry point contains no private-mode selector, does not use URL
parameters to enable private mode, and imports none of the storage, configuration,
Groq, or Hindsight modules. Customer creation, editing, and persistent writes are
not available in this demo.

## Deploy the public demo to Streamlit Community Cloud

1. Push/deploy only after reviewing the repository and confirming the intended
   GitHub branch contains this project.
2. In Community Cloud, select root `app.py` as the entry point (or the path to
   this file if the project is in a repository subdirectory).
3. Use Python 3.13 to match the locally verified Python 3.13.2 environment.
4. Community Cloud installs dependencies from this directory's
   `requirements.txt`. The root `.streamlit/config.toml` provides the theme.
5. **Do not add API keys or database credentials to Cloud Secrets for this
   public demo.** It starts without them and has no provider integrations to
   configure.

No deployment was performed as part of this work. The exact repository path and
branch must be checked in the Cloud deployment form before publishing.

### Public-demo boundary

This is a public demonstration, not production software or a multi-tenant CRM.
The sample profiles are fictional. Session state is isolated per active Streamlit
session and is transient; it resets when that session ends. The application has
no user accounts, authentication, durable storage, external CRM, or real
Hindsight memory. Do not enter real customer information or add private
credentials to this public deployment.

## Private local integrations (operator-controlled)

`private_app.py` preserves the earlier application with the Groq assistant,
Hindsight retain/recall/reflect flows, and local SQLite interaction history. It
stops before importing provider or storage modules unless the operator sets
`DEALMIND_ALLOW_PRIVATE_LOCAL_MODE=1` in the local process:

```powershell
$env:DEALMIND_ALLOW_PRIVATE_LOCAL_MODE = "1"
streamlit run private_app.py
Remove-Item Env:\DEALMIND_ALLOW_PRIVATE_LOCAL_MODE
```

Never set this override in Streamlit Community Cloud or another public
environment. Private-mode credentials may be supplied through local environment
variables, a local `.env`, or Streamlit secrets. `.env` and
`.streamlit/secrets.toml` are Git-ignored; do not copy credentials into source,
documentation, or logs. The example secrets file contains blank placeholders.
Provider calls occur only when an operator explicitly invokes the corresponding
private-mode action.

The private app is not protected by authentication or tenant authorization.
Customer tags in Hindsight scope records within the configured bank; they do not
isolate public visitors. Its SQLite history is local and is not durable storage
on Community Cloud. Keep `private_app.py` for controlled local use only.

Private-mode architecture:

```text
private_app.py (guarded local UI)
  ├─ src/storage.py       local SQLite history and AI suggestions
  ├─ src/memory.py        Hindsight SDK retain, recall, reflect and validation
  ├─ src/ai_agent.py      Groq generation using customer evidence and memory
  └─ src/insights.py      rule-based risks and reviewable drafts
```

The memory integration requires explicit confirmation before retaining customer
evidence. Recall and reflect require customer tags and validate customer identity,
provenance, evidence status, and required tags. AI suggestions remain separate
from customer evidence. This describes the private implementation; none of these
provider or persistence operations are used by root `app.py`.

## Tests and verification

Run the full offline suite from the project directory:

```powershell
python -m unittest discover -s tests -v
```

Offline tests use mocks for provider code and exercise the public UI with
Streamlit AppTest. They do not call Groq or Hindsight. Live integration tests are
opt-in and can call external providers or create synthetic Hindsight data; do not
run them without explicit authorization. See [tests/README.md](tests/README.md)
for test boundaries and live-test precautions.

## Band AI Desktop and hackathon status

Band AI Desktop is not an application-runtime dependency. Development/review
collaboration and runtime integration are separate claims; see
[BAND_AI_INTEGRATION.md](BAND_AI_INTEGRATION.md) for what has and has not been
verified. Confirm the official challenge brief and required Band workflow before
submission. Do not describe Band agents as part of the deployed app.

## Known limitations and remaining work

- The public app is a simulated demo, not live Hindsight or Groq integration.
- There are no real customer accounts, user authentication, tenant boundaries,
  persistent visitor data, CRM synchronization, email sending, or calendar
  scheduling.
- The private local app remains unverified against live providers unless its
  separately authorized live tests are run.
- Public deployment should use only the root `app.py` entry point and fictional
  data. Do not deploy the private local app or add secrets to the public demo.
- Confirm organizer rules, required Band evidence, demo recording, and any
  submission form or publication requirements before the hackathon submission.
