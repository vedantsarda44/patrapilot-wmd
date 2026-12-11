# Gemini synthetic consultation smoke — 3 December 2026

## What was exercised

- Provider: Google Gemini API, `gemini-3.1-flash-lite`. The official model-list endpoint returned HTTP 200 and included this model.
- Input: one hand-authored fictional DOB mismatch (`2001-04-19` versus `2001-04-20`), a single generic DOB-evidence option, and official source IDs GOV-07/GOV-08. No identity document, founder record, or real applicant data was sent.
- Follow-up request: one short question asking what to do about the mismatch.
- Successful response metadata: 718 input tokens, 98 output tokens, 5.69 seconds, source IDs GOV-07/GOV-08.

## Failure that caused a fix

The first captured answer named a birth certificate and a high-school mark sheet even though neither document option appeared in the supplied case context. The adapter's source-ID allowlist did not catch that factual invention. The system prompt now makes the supplied case data the full evidence record, explains that a source ID is not source content, limits named alternatives to those in the case, and reserves mandatory language for requirements explicitly marked that way. An offline provider-contract test checks that this boundary reaches Gemini and the returned source IDs belong to the case.

The follow-up synthetic answer avoided those unsupported document names and mandatory wording. It advised checking the original records and correcting an incorrect application entry, matching the deterministic finding supplied to the model.

## Limits

This is a single prompt-level smoke, not a reliability or accuracy evaluation. It cannot prove that the model will always obey the prompt, that every generated statement is fully supported, or that Gemini is suitable for real applicant documents. Hosted consultation remains disabled for non-synthetic cases. The source payload should continue to include exact applicable alternatives and qualifiers; uncovered facts must remain unresolved rather than be filled from model memory.
