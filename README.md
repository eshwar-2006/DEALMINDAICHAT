# DealMind AI

DealMind AI is a Streamlit sales-intelligence demo that combines a local customer
record with **Hindsight persistent memory** and **Groq** recommendations. The
included customer profiles are fictional.

## What is implemented

- Executive dashboard with active pipeline, deal-risk, and follow-up indicators.
- Customer profiles with requirements, preferences, objections, competitor
  references, separately attributed customer and sales-team commitments, and
  interaction history.
- Groq sales assistant using the configured `GROQ_MODEL` (default:
  `openai/gpt-oss-120b`).
- Customer-specific Hindsight retain, recall, and reflect workflows.
- SQLite customer-interaction history, separate AI recommendation history,
  idempotent memory retries, and per-interaction sync status.
- Rule-based deal risk explanations, reviewable follow-up drafts, and meeting briefs.
- Settings page with explicit, user-triggered Groq and Hindsight connection checks.

The app does not send emails, schedule meetings, create Hindsight banks, or silently
substitute mock AI responses. An unavailable provider is shown as an error.

## Requirements and setup

- Windows 11 and Python 3.13 (Python 3.12+ should also work).
- Streamlit 1.68 or newer (the application uses APIs available in the tested version).
- Internet access and API credentials for live Groq/Hindsight operations.
- An existing Hindsight Cloud bank. The default bank ID is `dealmind-customers`.

From the `DealMind-AI` folder in PowerShell:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
if (Test-Path -LiteralPath .env -PathType Leaf) {
    Write-Host "Keeping the existing .env file."
} elseif (Test-Path -LiteralPath .env) {
    throw "A path named .env exists but is not a file; inspect it before continuing."
} else {
    Copy-Item -LiteralPath .env.example -Destination .env
}
```

Edit `.env` locally and provide `GROQ_API_KEY` and `HINDSIGHT_API_KEY`. The
`HINDSIGHT_BASE_URL` and `HINDSIGHT_BANK_ID` defaults are already set in
`.env.example`; change them only if your Hindsight deployment uses different
values. Never share or commit `.env`.

Run the app:

```powershell
streamlit run app.py
```

The starter project already includes a local `.env`; keep its values private.
If you change credentials or provider settings while Streamlit is running, restart
the app.

## Architecture and memory workflow

```text
Streamlit UI
  ├─ sample CRM profiles (src/customer.py)
  ├─ SQLite interaction and AI-suggestion history (data/dealmind.sqlite3)
  ├─ Hindsight client 1.3.2 (src/memory.py)
  │    ├─ retain: explicitly user-confirmed evidence only
  │    ├─ recall: provenance-checked evidence for this customer
  │    └─ reflect: cited synthesis from verified memories only
  └─ Groq client (src/ai_agent.py)
       └─ configured model + CRM facts + verified customer memories
```

### Isolation and deduplication

DealMind keeps the configured bank ID (`dealmind-customers`) and assigns each
customer a stable tag such as `customer:technova-alex-morgan`. A fact enters
Hindsight only after the user confirms that it reflects recorded customer
information. Retain calls add both the customer tag and `evidence:verified`, plus
metadata for `customer_id`, `provenance`, and `evidence_status`. Recall and reflect
require both tags with `tags_match="all_strict"` and then validate the returned
metadata in application code. Customer identity is also checked after retrieval;
prompt text is not the isolation boundary.

Customer commitments are distinct from sales-team commitments in the seed CRM,
profile, AI context, and meeting brief. Sales-team obligations are labeled as such
and are not used as evidence that the customer made a commitment. Older generic
`commitments` fields, if present, are labeled owner-unspecified rather than
reclassified.

Each interaction uses a stable, content-derived Hindsight `document_id`. Retrying
an identical interaction replaces the same document rather than creating duplicate
memory entries. The local SQLite store tracks whether each user-confirmed item is
pending, synced, or failed. Unconfirmed notes are not saved or sent to Hindsight.
A failed Hindsight write remains available locally for a user-triggered retry.

Groq answers display two sections: **Recorded Customer Evidence**, rendered from
the CRM record and provenance-checked Hindsight results, and **AI-Generated
Recommendations**, sanitized before display. Unsupported dates, confirmed-meeting
claims, pricing deadlines, and customer commitments are removed from
recommendations without discarding the verified evidence or other safe
recommendations. Application-generated follow-up reminders are labeled as
suggestions and excluded from verified evidence. AI recommendations are saved in
the separate local `ai_suggestions` table, not in Hindsight. They cannot be
retrieved or reflected as customer facts.

Local interaction data is stored in `data/dealmind.sqlite3` and excluded by
`.gitignore`. Only record customer data you are authorized to process. Hindsight
and Groq receive the relevant customer context when their operations are invoked.

### Legacy-memory quarantine and safe reinitialization

Memories already in the configured bank without `evidence:verified` and trusted
provenance metadata are excluded from recall and reflect. Existing records are
left untouched; this avoids deleting unrelated customer data. Old local
`assistant_exchange` rows are migrated as `ai_generated`, copied to local
suggestion history, and retained in place for auditability.

To run a clean demo without deleting or modifying the existing bank:

1. In Hindsight Cloud, create a separate empty bank, for example
   `dealmind-customers-v2`.
2. Back up `data/dealmind.sqlite3` if you want to preserve local demo history.
3. Set `HINDSIGHT_BANK_ID=dealmind-customers-v2` in the local `.env`.
4. Restart Streamlit and confirm the new bank ID on Persistent memory.

The original bank and its unverified/legacy records remain intact. Do not bulk
delete memories from a shared bank. The optional `test_hindsight.py` uses a unique
`evidence:test` tag and marks its synthetic record unverified, so the app will not
use it as customer evidence.

## Tests

Run the offline test suite:

```powershell
python -m unittest discover -s tests -v
```

Tests use mocks for Hindsight and Groq, so they do not make paid provider calls or
write to the configured cloud memory bank. The Settings page offers explicit
connection checks when you want to test the live credentials.

Optional provider tests are separate. The Hindsight test uses one unique synthetic
customer/document, validates its source metadata, provenance, tags, customer-scoped
recall, and isolation, then deletes only that exact bank-scoped document and
verifies that its memory units are gone. It does not perform bank-wide cleanup. If
the test fails during cleanup, the synthetic record may remain; inspect the
failure before taking any cleanup action.

```powershell
$env:DEALMIND_LIVE_TESTS = "1"
python -m unittest tests.test_live_integrations.LiveIntegrationTests.test_hindsight_connection_retention_retrieval_and_isolation -v
Remove-Item Env:\DEALMIND_LIVE_TESTS -ErrorAction SilentlyContinue
```

This command calls Hindsight only; it does not call Groq. To run the separate Groq
connectivity test, use its specific test name:

```powershell
$env:DEALMIND_LIVE_TESTS = "1"
python -m unittest tests.test_live_integrations.LiveIntegrationTests.test_groq_connectivity -v
Remove-Item Env:\DEALMIND_LIVE_TESTS -ErrorAction SilentlyContinue
```

`test_hindsight.py` is a separate live smoke test. It retains and recalls a
uniquely tagged, unverified synthetic record but does **not** delete it. The record
may remain in the configured bank. Run it only if you intend to create that
persistent test record:

```powershell
python test_hindsight.py
```

## Demo walkthrough

1. Start the app and point out that the sample customer profiles are fictional.
2. On Executive dashboard, review total customers, active deals, risks, follow-ups,
   and the stage pipeline.
3. Open Customer intelligence, select Alex Morgan, and show CRM requirements,
   objections, commitments, and interaction history.
4. Record a meaningful new event such as: “Alex confirmed that proving staff-time
   savings is now the top priority.” Confirm the source checkbox, save it, and
   show the Hindsight sync status.
5. Open Persistent memory, check the Hindsight connection, recall the new priority,
   and run reflect with “What changed in Alex's priorities?” Show the source facts
   when returned.
6. Open AI sales assistant and ask “How should I prepare for the next meeting?”
   Point out the customer-specific memory retrieval step, the Groq response, and
   the distinction between recorded evidence and suggestions.
7. Switch to Priya Shah and show that the memory page, assistant query, and result
   are customer-scoped.
8. Finish with Deal risk analysis, Smart follow-ups, Meeting preparation, and
   Settings. Explain that drafts require human review and no message is sent.

Live provider calls require network access and valid credentials; Hindsight writes
and Groq requests are only triggered by the corresponding user action.

## Hackathon brief and Band AI Desktop

No original hackathon problem-statement document was included in this project
folder, so the exact Band AI Desktop workflow and any organizer-specific submission
rules could not be verified. The starter README says Band AI Desktop is required,
but this app currently runs as a single Groq-backed sales assistant with Hindsight
memory; it has **no Band runtime collaboration integration**. The official BAND
website describes a runtime collaboration platform, but that does not establish
which desktop workflow this particular hackathon expects.

Do not claim the Band requirement is complete. Before submission, obtain the
organizer's brief, install/sign in to the required Band AI Desktop app, execute the
specified workflow, and capture evidence (for example, a demo recording or
screenshots). Update this section only after that workflow has been verified.

## Remaining submission work

- Verify the original challenge brief and Band AI Desktop workflow with organizers.
- Run the live Hindsight and Groq connection checks before the demo.
- Record a demo video and complete any required article/social-media deliverables.
- Review deployment, data-retention, and consent requirements before using real
  customer data or publishing a hosted instance.

## Known limitations

- The included CRM profiles are seed records; customer creation and editing are
  not implemented.
- Deal risk signals use transparent CRM rules, not a predictive model.
- Follow-up drafts are templates and are not sent or scheduled.
- Customer interactions and AI recommendations are stored separately in local
  SQLite. AI recommendations are never factual memory; the assistant transcript
  can be reloaded from local suggestion history.
- Live network behavior was not run as part of the offline test suite.
