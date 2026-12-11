# DigiLocker integration research

**Checked:** 5 December 2026 against the official DigiLocker implementation, security-architecture, and data-exchange pages. Each crawled page states **Last Updated: 23 November 2026**.

## Finding

DigiLocker access is technically possible for approved requester partners, but the public materials do not describe an unrestricted consumer API that any website may call. The current implementation page says requesters join through the Partner Organisation Portal, undergo registration and vetting, authenticate authorized personnel, provide digital-signature information, and sign required agreements. It describes committee/CEO approval, technical onboarding, testing and go-live. The current security page describes authorized requesters accessing through the API Setu Partner Gateway, with OAuth 2.0/OpenID and explicit user-consent controls; the data-exchange page describes API Setu registration, governance, authentication and traffic controls. These public overviews are not the partner API specification and do not prove PatraPilot is eligible. Which document issuers and types an approved PatraPilot requester could access must be confirmed during onboarding.

This means a “Connect DigiLocker” feature is a plausible future direction, but it cannot be switched on by adding a login button or asking users for their DigiLocker credentials. PatraPilot has no requester account, approved API credentials, redirect/callback setup, consent flow, or integration code today.

## Safe integration shape, subject to approval

1. Register the organization as a DigiLocker requester through the current partner process and receive written approval, current API specifications, allowed use, callback requirements, and data-handling terms.
2. Confirm which issuers and document types are available for the passport-preparation use case. Do not promise that a birth record, mark sheet, address proof, or any other specific document can be fetched until the approved catalogue confirms it.
3. Use the official authorization redirect and current OAuth/consent protocol. The applicant authenticates with DigiLocker directly; PatraPilot must never request or store the DigiLocker password or OTP. Verify state, redirect, token lifetime, consent scope, revocation, and callback rules against the issued specification before coding.
4. Fetch only the applicant-selected documents and only for the stated preparation purpose. Prefer transient processing into PatraPilot’s encrypted case fields; retain source/issuer and signature-verification metadata needed for a user to review the result. Do not store full fetched PDFs unless counsel and the partner terms allow it and a documented need exists.
5. Make access visible in the case timeline, support consent withdrawal and case deletion, and test issuer signature validation, expired tokens, denial, revocation, duplicate records, unavailable issuers, and malicious document payloads.
6. Complete legal/privacy and security reviews, a vendor data-flow review, and partner acceptance tests before enabling the connector.

## Primary official references

- [DigiLocker implementation model and partner onboarding](https://www.digilocker.gov.in/web/implementation-model): describes verified requester/issuer partners, vetting, agreements, approval, technical onboarding, testing, and go-live.
- [DigiLocker security architecture](https://www.digilocker.gov.in/web/security-architecture): describes requesters, partner gateway, OAuth/OpenID references, explicit consent, and access logging. This overview is not a substitute for the partner API specification.
- [DigiLocker data exchange and API Setu](https://www.digilocker.gov.in/web/data-exchange): describes requester/publisher roles, API Setu registration and access controls.
- [Official DigiLocker onboarding FAQ](https://www.digilocker.gov.in/assets/FAQ%20DL%20EL_onboarding.pdf): says requester registration is through API Setu and points partners to the current API specification.

**Decision:** keep manual upload and user-confirmed extraction as the current path. Revisit integration only after PatraPilot has an eligible organization, formal partner approval, and verified document availability for this use case.

## Official-page recheck — 5 December 2026

The three current DigiLocker overview pages listed above were rendered with the pinned local Crawl4AI runtime after the local Firecrawl renderer could not execute the JavaScript page. The rendered pages were reachable and report a 23 November 2026 last-updated date. They continue to support the conclusion above. No application was submitted and no credentials were requested or used. The remaining blockers are organizational eligibility, formal requester approval, the partner-issued API specification and allowed document catalogue, and legal/security review—not a missing consumer login button.
