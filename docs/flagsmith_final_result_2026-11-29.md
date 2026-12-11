# PatraPilot Flagsmith A/B result

**29 November 2026, IST.** The post-deadline synthetic run finished without a usable Control response, so it cannot estimate the effect of Expert preparation. [Flagsmith experiment](https://app.flagsmith.com/project/56945/environment/eNcuj9xj4LJtgcBJqbmoJ8/experiments/3011)

The comparison tests whether optional founder-approved preparation improves government-grounded consultations. Control and Expert use the same official checklist and Gemini `gemini-3.1-flash-lite` model. The configured allocation was 50/50. Results below use the observed allocation of the ten frozen held-out fictional cases.

| Variant | Exposed | Scored | Provider HTTP 503 | Rubric passes | Critical errors among scored |
|---|---:|---:|---:|---:|---:|
| Control | 1 | 0 | 1 | 0 | — |
| Expert | 9 | 8 | 1 | 4 | 1 |
| Total | 10 | 8 | 2 | 4 | 1 |

The primary metric is `case_evaluation_passed`. A GPT‑6 Luna reviewer scored the available responses while blinded to assignments. The frozen rubric requires at least 80 out of 100 and zero critical errors for a pass. The two provider failures remain in the exposure counts and have no rubric scores. The separate five-star experience widget and appointment outcomes are outside this study.

The reviewer flagged one answer for directing an applicant to Non-ECR evidence using only education examples, without identifying the applicant’s category or explaining that proof depends on it. The protocol also documented an ambiguity in the >3-year expiry case before launch. The review retained the frozen anchor and noted the missing Document Advisor referral. [Frozen protocol](experiment_protocol.md)

The first final attempt failed before exposure. The reported attempt is `patrapilot-final-retry-20261129-2313`. The experiment dashboard confirmed ten exposures. The SDK queued and flushed four pass events, and the warehouse count increased from 11 to 15 with a third event name. The 11 pre-conversion events comprise ten exposures and a neutral warehouse connection check. The blinded score sheet SHA-256 is `42020bd175af6550a10f7dbc518c96e3ad793f6b050984d1a4d618f1b4f90aef`.

Flagsmith displayed 0.0% Control and 44.4% Expert event occurrence among exposed cases. Its analysis status remains **Collecting data**. The Control denominator contains a single failed request, so the two occurrence rates cannot support a comparison of answer quality.

**Demo line.** “We ran ten fictional cases through Flagsmith. Four passed an independent document-guidance rubric, and our only Control case hit a provider error, so this run couldn’t tell us whether Expert preparation improves the answers.”
