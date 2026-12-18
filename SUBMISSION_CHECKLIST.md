# Hackathon Submission Checklist

## Verified offline for the public demo

- [x] Root `app.py` is a public-only Streamlit demo with fictional sample profiles.
- [x] The guided memory experience and assistant response are clearly labeled
  simulations, not Hindsight or Groq results.
- [x] Public actions use session-local state and do not call SQLite, Groq,
  Hindsight, or configuration/secret loading paths, as covered by tests.
- [x] Customer profiles are read-only in the public UI; tests verify seed records
  remain unchanged.
- [x] Separate AppTest sessions do not share simulated memory.
- [x] `private_app.py` preserves local provider/storage functionality behind an
  operator-controlled environment gate.
- [x] README and demo instructions distinguish public demo behavior from private
  local integrations.
- [x] Band runtime integration is not claimed.

## Still pending

- [ ] Obtain and verify the official hackathon brief and scoring/submission rules.
- [ ] Confirm the required Band AI Desktop workflow with organizers and gather
  evidence for any required collaboration activities.
- [x] Run the complete offline test suite, compilation, and repository hygiene
  checks; two live-provider tests remain skipped.
- [ ] If live providers are required for judging, obtain explicit authorization
  and separately verify Groq generation and Hindsight connectivity/retention/
  recall using only a uniquely named synthetic record with guarded cleanup.
- [ ] Record the public demo and ensure every claim matches visible simulated
  behavior.
- [ ] Verify the repository, branch, project path, and `app.py` entry point in
  Streamlit Community Cloud before publishing the fictional demo.
- [ ] Complete any required submission form, article, social post, or video after
  reviewing the official rules.

## Do not do

- Do not deploy `private_app.py` or enable
  `DEALMIND_ALLOW_PRIVATE_LOCAL_MODE` in a public environment.
- Do not use real customer data in the public demo.
- Do not add API keys or database credentials to source, documentation, Git, or
  public Cloud secrets for this demo.
- Do not modify the configured Hindsight bank or delete customer records as part
  of preparation.
- Do not describe simulated memory or responses as live provider results.
