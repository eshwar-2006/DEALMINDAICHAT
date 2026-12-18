Run the offline unit and Streamlit startup tests from the project root:

```powershell
python -m unittest discover -s tests -v
```

Provider operations are mocked by the offline suite.

The opt-in Hindsight live test is isolated from the Groq test. It creates one
unique synthetic customer/document, checks retention, source metadata, provenance,
tags, scoped recall, and customer isolation, then deletes only that exact
bank-scoped document and verifies its memory units are gone. It never performs
bank-wide cleanup. Run only this test with:

```powershell
$env:DEALMIND_LIVE_TESTS = "1"
python -m unittest tests.test_live_integrations.LiveIntegrationTests.test_hindsight_connection_retention_retrieval_and_isolation -v
Remove-Item Env:\DEALMIND_LIVE_TESTS -ErrorAction SilentlyContinue
```

If cleanup fails, the test reports an error and a synthetic record may remain;
do not attempt broader cleanup.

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
