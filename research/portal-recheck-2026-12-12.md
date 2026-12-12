# Passport Seva portal spot-check — 12 December 2026

This was a bounded, read-only spot-check of four official Passport Seva pages using the Firecrawl Local browser. The calls reported zero credits used. No applicant data was supplied. This note records retrieval evidence; it does not replace the source registry, revalidate every rule branch, or change any passport rule.

| Registry ID | Official page | Retrieval result | Evidence observed |
|---|---|---|---|
| GOV-07 | [Proof of Date of Birth](https://www.passportindia.gov.in/psp/ListDOB) | HTTP 200; page body returned | The current page distinguishes births before 1 October 2023 (one of seven listed categories) from births on or after that date (birth certificate only). It also says documents 3–6 need the precise date of birth. |
| GOV-06 | [Proof of Address](https://www.passportindia.gov.in/psp/ListDocuments) | HTTP 200; page body returned | The current page says present-address proof is required regardless of residence duration, while all places of stay during the preceding year must be declared on the application. It lists 12 address-document categories and conditions. |
| GOV-09 | [Documents Required for Non-ECR](https://www.passportindia.gov.in/psp/onlineHtml/NonEcrDocuments) | Page body returned; local-browser crawl completed | The page currently lists multiple Non-ECR categories and supporting evidence, including education, age, government service, tax, professional, nursing, overseas-stay, seafarer and immigration-visa categories. This broad portal list is not evidence that PatraPilot validates every category. |
| GOV-05 | [Tatkaal Passports](https://www.passportindia.gov.in/psp/TatkaalPassports) | Crawl completed but returned an empty Markdown body | No current page text was verified in this spot-check. The dated official PDF and prior archived portal captures remain the evidence; the live page needs a usable re-capture before any rule refresh. |

The first three page bodies were retrieved on 12 December 2026. Their retrieval does not verify all underlying linked documents, dynamic advisor branches, regional practice, or the completeness of PatraPilot's coverage. GOV-05 was not treated as refreshed. The rule engine and source registry remain unchanged.
