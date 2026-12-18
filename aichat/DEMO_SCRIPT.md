# DealMind AI live demo

## Preflight

- Revoke any credentials previously exposed and configure replacement credentials.
- Start Groq and Hindsight services using their documented setup instructions.
- Enable external calls in **Settings** only after replacements are configured.
- Run **Test Groq** and **Test Hindsight** separately. If either fails, describe it as unverified and do not claim that integration works.
- Use a consented, non-sensitive customer fact supplied by the presenter or an approved test tenant. Do not use fabricated service results or real confidential customer data.

## Walkthrough (about 4 minutes)

1. **Problem and product:** “Sales teams often repeat discovery and lose customer context between interactions. DealMind keeps customer records, risk signals, and memory-backed assistance together.”
2. **Customer context:** Open **Customers** and select a suitable customer record. Explain which fields are recorded facts.
3. **Memory retention:** In **Customer Memory**, enter one presenter-approved preference or requirement. Submit it and show the actual result label. Proceed with a Hindsight claim only when the UI confirms **Hindsight**.
4. **Memory recall:** Enter a query about that same fact and use **Recall**. Show the returned text and its source. If the result is **Local fallback**, state that this run did not verify Hindsight retention.
5. **Personalized assistance:** Open **AI Sales Assistant**, keep the same customer selected, and ask a question that depends on the retained fact. Show the actual response and its **Memory context used**.
6. **Deal workflow:** Open **Deal Intelligence** or **Meeting Preparation** to show how recorded customer context informs next steps. Generated content must remain tied to facts actually recorded or retrieved.
7. **Transparency and controls:** Return to **Customer Memory** to show the local activity ledger, retrieval history, and explicit memory deletion control.
8. **Conclusion:** “The value is continuity with visible provenance: the user can see whether context came from Hindsight or local fallback.”

## Do not claim

- Do not describe a local fallback record as Hindsight memory.
- Do not claim Groq or Hindsight is connected unless the corresponding live test succeeded during this demo.
- Do not present an error fallback as an AI-generated response.
- Do not use the customer deletion/reset flow as part of the demo.
