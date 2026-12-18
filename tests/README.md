Run the offline unit, mock-based integration, and Streamlit AppTest checks from the
project root:

```powershell
python -m unittest discover -s tests -v
```

The root `app.py` tests cover the public-only demo: fictional sample data,
session-isolated simulated memory, no private integrations, and a fail-closed
gate on `private_app.py`. The public-demo tests do not require provider
credentials.

Provider operations are mocked by the offline suite. It does not call Groq or
Hindsight and does not modify the configured Hindsight bank.

The opt-in Hindsight live test is isolated from the Groq test. It creates one
unique synthetic customer/document, checks retention, source metadata, provenance,
tags, scoped recall, and customer isolation, then deletes only that exact
bank-scoped document and verifies its memory units are gone. The test refuses to
overwrite a pre-existing document ID and registers cleanup before attempting
retention. Cleanup verifies the exact document ID, full source text, customer ID,
provenance, evidence status, and required tags; if any check fails, it does not
delete. It never performs bank-wide cleanup. Run only this test with:

```powershell
$env:DEALMIND_LIVE_TESTS = "1"
python -m unittest tests.test_live_integrations.LiveIntegrationTests.test_hindsight_connection_retention_retrieval_and_isolation -v
Remove-Item Env:\DEALMIND_LIVE_TESTS -ErrorAction SilentlyContinue
```

If cleanup verification fails, the test reports an error and the synthetic record
may remain; do not attempt broader cleanup or delete customer records.

The separate Groq connectivity test makes a live provider request:

```powershell
$env:DEALMIND_LIVE_TESTS = "1"
python -m unittest tests.test_live_integrations.LiveIntegrationTests.test_groq_connectivity -v
Remove-Item Env:\DEALMIND_LIVE_TESTS -ErrorAction SilentlyContinue
```

`python test_hindsight.py` is a standalone live smoke test. It writes and recalls
a uniquely tagged, unverified synthetic record but does not delete it, so that
record may remain in the configured bank. Do not run it as part of routine
offline verification.
