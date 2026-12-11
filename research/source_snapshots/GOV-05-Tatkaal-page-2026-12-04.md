# Passport Seva Tatkaal page — retrieval record

- Source: https://www.passportindia.gov.in/psp/Tatkaalpassports
- Issuer: Ministry of External Affairs / Passport Seva
- Retrieved: 4 December 2026, 11:31:11 IST, through local Firecrawl browser; HTTP 200; zero credits
- Snapshot scope: selected page text relevant to the additional-document count and ineligible categories. This is a transcription of the crawler output, not a signed government copy. The archived official PDF is tracked separately under GOV-05.

## Published additional-document count

The page says that applicants **over age 18** submit any three from its 13 acceptable documents and applicants **below age 18** submit any two from items 1–6, alongside address, birth and Non-ECR proofs as applicable. The official 2019 amendment and Passport Manual separately state the adult threshold as age 18 and above. The live portal wording still leaves exactly age 18 unstated; runtime uses the statutory 18+ boundary and preserves the wording discrepancy.

The page says its ineligible-category list is indicative and may change.

## Ineligible categories transcribed from the live page

- Any change in name.
- Present address outside the jurisdiction of the RPO.
- A minor application with Annexure C (examples on the page include minors whose parents are divorced or separated).
- Repatriation from abroad at Government cost.
- Deportation to India or travel on an Emergency Certificate.
- Persons of Naga origin, including minors; persons of Naga origin residing outside Nagaland.
- Persons of Jammu and Kashmir origin, including minors.
- Applicants who attract Passports Act section 6(2)(e) or 6(2)(f).
- Applicants with an adverse police report, on a watch list, habitual passport losers, or who earlier travelled on forged or fake passports.
- **Fresh issue:** citizenship by registration or naturalisation; adopted children; a child born out of wedlock with a single parent; children born through surrogacy; minors with a single parent.
- **Reissue:** lost or stolen passport; short-validity passport; passport damaged beyond recognition; change in sex, appearance or signature; change/correction of date or place of birth; change of father, mother or spouse name.

## Runtime mapping and limits

The engine records direct application facts for name changes, RPO jurisdiction, citizenship basis, parent/spouse-name changes, lost/stolen/short-validity/damaged-beyond-recognition reasons, plus grouped yes/no/unsure screens for travel/legal/police history, origin categories, fresh special categories, reissue particulars changes and minor Annexure C. A positive or unsure screen prevents the additional-document count from appearing and routes to Passport Seva; a missing response remains an intake question. A negative screen is only the applicant’s unverified self-report, not proof of eligibility. The official page is indicative, further conditions may apply, and the Passport Office makes the decision.

Name-change source conflict remains open: this live page broadly says “Any change in name,” while the V3 booklet lists selected name-change rows under Tatkaal. The runtime does not promise eligibility and routes a confirmed name change to the Passport Office.
