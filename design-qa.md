# PatraPilot frontend QA

## One-shot visual revision — 6 December 2026

- Replaced the arrival-only hero state with a complete opening transition: a document folio follows the amber path around the dotted globe; a second line reaches the assistant greeting; the greeting then compresses into the settled chat header above the starter prompts and composer. Added a skip control for the first run and a replay control in the settled state. Reduced-motion preference skips the choreography. Outfit interface copy, Instrument Serif display text, warm paper, deep teal and amber remain the product's visual system.
- The existing [settled arrival frame](docs/visual-qa/welcome-arrival-2026-12-06.png) and [endpoint-in-flight frame](docs/visual-qa/welcome-flight-endpoint-2026-12-06.png) predate the current token-to-chat handoff. They are archival globe/hero captures, not evidence of the current transition. The live preview was replayed at desktop size and visually confirmed through to the settled assistant greeting.
- The live Brave preview's accessibility tree showed the welcome action, preview upload/privacy state, three suggested passport questions, message field and send state. The settled view was inspected at **390 × 844 CSS px**: starter questions wrapped without visible clipping and the composer remained visible. No mobile screenshot artifact was saved. The older 320 × 640 view predates this UI pass and does not verify current behavior.
- A stale case restored from the existing browser tab reproduced an unhelpful “Case could not be found” alert. The UI now explains that the saved case is unavailable and directs the applicant to start a new case; network and unrelated errors keep their own detail. This is a focused visual and copy check, not a physical-device or accessibility pass. Keyboard replay, screen-reader behavior, measured contrast, animation performance on a real phone and independent accessibility review remain open.
- The earlier narrow Edge capture did not establish a 390 CSS-pixel viewport and showed clipping from the capture setup. The artifact was renamed [invalid-mobile-capture-desktop-metrics-2026-12-06.png](docs/visual-qa/invalid-mobile-capture-desktop-metrics-2026-12-06.png) so it cannot be mistaken for mobile proof. The 5 December saved viewport captures document an earlier visual revision only.
- Design references, source links, and the boundaries of the globe animation are in [the current UI/UX brief](docs/uiux-reference-brief.md) and [motion-design research](docs/motion-design-research.md).

## Integrated globe hero and responsive first screen — 5 December 2026

- Reworked the welcome into one chat-first composition: the globe journey, invitation, Start → Compare → Prepare rail, starter prompts, first-step nudge and composer now read in that order. The route label is removed on narrow phones, the replay control remains a 44×44 touch target, and the globe is scaled for phone widths. Short desktop/tablet layouts reduce the globe/hero height so the composer remains on screen.
- The animation is a custom 3.9-second canvas sequence: the globe turns, the amber route is traced, the plane follows it, and the arrival settles. It runs once and has a keyboard-operable replay action. Reduced motion renders the settled frame and hides replay.
- Headless Edge screenshots were recaptured at 1264×713, 820×713, 820×900, 390×844 and 320×640 CSS px. `documentElement.scrollWidth` did not exceed the viewport width; composer bottom positions were 710.9/713, 687.7/713, 808.6/900, 806.8/844 and 602.8/640. At 320×640 the journey rail and extra nudge are collapsed so prompts and composer stay in view.
- Sequential Tab traversal reached Replay route after the skip link, home button, demo action and privacy disclosure. The button had a solid 3px `:focus-visible` outline and measured 44×44px; Enter and Space each restarted the flight. Reduced-motion canvas output remained identical across two reads and replay was `display:none`. This is focused keyboard/motion QA, not a screen-reader, contrast, physical-device performance or full accessibility audit. The precise keyboard tab-order check is recorded in `docs/uiux-reference-brief.md`.
- Design choices and research sources are summarized in [docs/uiux-reference-brief.md](docs/uiux-reference-brief.md); screenshot evidence is in `docs/visual-qa/`.
- A deterministic first-run Non-ECR chat replay showed the question, source-linked answer, and one-tap four-star experience rating together at 1264×713. The answer linked to the official ECR/Non-ECR FAQ and Non-ECR document list. The synthetic case was deleted. This checks one FAQ path and the rating interaction only, not answer accuracy across all passport topics.

## Adoption intake addition — 5 December 2026

- Added a route question for adopted minors with three explicit choices: adopted by Indian parents, adopted by foreign parents, and unsure. The app now shows the narrow Indian-parent checklist only after route and consent are explicit; foreign-parent selection shows a sourced conflict notice without a merged checklist.
- Added human-readable labels for the two accepted adoption-evidence upload types. These labels do not imply that uploaded records are legally valid or accepted by the Passport Office.
- The React production build and 15 frontend logic tests pass. A post-change visual/browser replay remains unavailable because the computer-use bridge timed out earlier; no new screenshot or accessibility sign-off is claimed for this update.

## First-run conversation refinement — 5 December 2026

- The previous desktop/mobile welcome screenshots showed three suggested questions attached to the bottom composer, leaving them separated from the route globe and welcome. They now sit directly below the welcome inside the conversation; the composer remains clear for typing or attaching a document.
- Updated the welcome wording to make the two valid entry paths explicit: applicants who have already applied can add their form or appointment receipt; people still preparing can ask what to check next. The public preview still gates real uploads and offers the fictional case.
- The recovered UI/UX library and Taste skill were used as critique inputs. The RNG thought exercise selected a centered hero, Geist, three component motifs and two reveal motions. I kept the existing Fraunces/DM Sans system and globe flight because they are already integrated and bundled; a testimonial carousel, remote stock art, and scroll-pinned marketing sections would add noise to this secure task flow. The change uses the library workflow's progressive-disclosure and task-first principles without copying a reference screen or adding a dependency.
- The browser replay that was unavailable when this section was first written was captured later and is recorded in “Integrated globe hero and responsive first screen” above: the Non-ECR question, cited answer, and one-tap star rating are visible together at 1264 × 713. The synthetic case was deleted. That later replay supersedes the earlier “not captured” status for this chat path; the adoption-intake flow still has no post-change replay.

## Appointment-day summary — 5 December 2026

- Added a case-rail summary with the official checklist, open checks, appointment guidance, optional preparation, and source links, plus browser-local text download and summary-only print/Save-as-PDF. Possible evidence remains explicitly unverified.
- The download excludes profile values and raw field differences by default. An explicit switch may include the active case's profile; the choice is scoped to that case. The notice says the copy leaves case encryption.
- A fictional-case browser replay confirmed the summary rail and preview, and revealed that a long optional note was clipped. The limit and text-cleaning callback were fixed; regressions now cover complete long text and case-scoped opt-in. The patched render was not re-captured, and no print-preview, full keyboard, or screen-reader review has been done for this addition.
- Frontend tests pass **15/15** and the production build passes (4,573 modules; JS 336.02 kB / 102.94 kB gzip; CSS 53.70 kB / 12.43 kB gzip).

## Chat attachment affordance and responsive replay — 5 December 2026

- Added a visible **Add files** label to the composer’s paperclip control. In the hosted preview, selecting the action displays a plain-language explanation, points to the fictional example or a general question, and warns against sharing identity numbers in chat. It does not open a file picker while uploads are gated off.
- The route globe label now uses the bundled DM Sans face. The checklist scroll uses automatic positioning when reduced motion is requested and smooth positioning otherwise. Existing globe behavior already renders its final state under reduced motion.
- Replayed in the local browser at 390 × 844 and 320 × 640 CSS px. At both sizes, `documentElement.scrollWidth` matched the viewport; the send control remained inside the right edge; the attachment label remained visible. At 390 px, send ended at x=365.6; at 320 px, x=295.6.
- Clicked the upload control in preview mode and confirmed it produced the explanatory notice without opening a picker. Keyboard Tab moved from the control to the message field; Shift+Tab returned to the control, whose focus ring was visible.
- This was a focused layout and composer interaction check. No files were selected and no case was created. Screen-reader behavior, contrast measurement, reduced-motion OS emulation, case-state interactions, real-device behavior, and a complete keyboard journey remain open. The historical screenshot artifacts below predate the new composer label.

## Responsive visual check — 5 December 2026

- Captured the static welcome state in an isolated Edge profile: [desktop 1264 × 713](docs/visual-qa/welcome-desktop-1264x713-2026-12-05.png) and [mobile 390 × 844](docs/visual-qa/welcome-mobile-390x844-2026-12-05.png). No case or personal document was created or uploaded.
- Measured layout at 320, 360, 390, 760, 761, 1024 and 1264 CSS pixels using Edge DevTools mobile emulation. The document width never exceeded the viewport, the send control stayed within the viewport, and the hero eyebrow no longer intersects the globe. The 320–390 px layout uses the smaller, low-opacity globe so the short eyebrow remains readable.
- This covers static layout geometry only. Keyboard-only use, screen-reader behavior, contrast, reduced-motion interaction, case-state screens, real-device rendering, and assistive-technology review remain open.

## Upload progress follow-up — 5 December 2026

- The chat now changes its progress guidance after 8 and 20 seconds. It names the next step immediately, explains that scans can outlast text PDFs, tells the applicant not to upload the same file again, and recommends waiting for a result or error before retrying. The page does not imply percentage completion.
- The new helper has four focused text tests; the full frontend suite passes **7/7**. The production build passes (4,571 modules; JavaScript 323.82 kB / 99.52 kB gzip; CSS 52.06 kB / 12.11 kB gzip).
- A live-browser replay was retried with the local API running in deterministic mode against a temporary database; `GET /api/health` returned 200. The in-app browser showed stale local tabs, and creating a fresh tab to the healthy loopback app timed out after 60 seconds. That attempt created no case, document, or screenshot; the API was stopped. The isolated Edge replay above later supplied static responsive-layout evidence.
- No new assistive-technology review was possible in this pass. The existing visual-review limitations below remain.

## Latest verification — 5 December 2026

- Frontend prompt tests pass **3/3**. The production build transforms 4,570 modules and outputs JavaScript 323.14 kB / 99.27 kB gzip and CSS 52.00 kB / 12.10 kB gzip.
- The most recent successful visual replay used the fictional case at a 1264 × 713 desktop viewport and covered the integrated route globe/welcome, DOB mismatch comparison, Non-ECR answers and sources, plus the star-rating UI. A fresh attempt to inspect the current local tab timed out; it produced no new screenshot or accessibility evidence.
- The isolated Edge viewport matrix above verifies current static layout geometry only. Name/Reissue route states, keyboard-only flow, screen-reader behavior, contrast, reduced-motion interaction, real-device behavior, and human accessibility review remain open.

## Resumed one-shot review — 5 December 2026

- The recovered UI/UX library skill was applied. I read its `README.md` and the December bookmark index, then shortlisted the Motion library for restrained transitions, Obsidian UI for agent-interface state ideas, and Magic UI/React Bits as motion catalogs. These are discovery references only: the underlying components were not verified for this product's accessibility or reuse terms, so none was installed or copied. The archive is partial (116 deduplicated entries from 803 supplied records).
- Product-specific direction: keep the distinctive passport-route globe inside the welcome composition; pair DM Sans for operational copy with Fraunces for a clear editorial headline; use progressive disclosure for checklist details; show actual parse/status/source state inline; reserve motion for the welcome journey and real task progress, and preserve reduced-motion behavior. Current colors and components remain the local PatraPilot system, not a library clone.
- The latest frontend build passed after the new source-linked name-change route UI was added. A fresh browser replay of those cards could not be completed: the in-app browser was unavailable and the Windows Computer Use guard stopped when it could not identify the Edge URL confidently. Earlier 5 December replay observations predate the new cards. No complete keyboard, screen-reader, reduced-motion, contrast, or independent device sign-off is claimed.

**Checked:** 3 December 2026 (IST)

**Preview:** local loopback API, deterministic consultation, knowledge `2026-12-03.1`, 18 verified sources, experiments unconfigured.

**Browser surface:** Codex in-app browser, compact viewport about 490 × 460 CSS pixels. This is a visual smoke check, not a phone certification.

## Verified in the browser

- The welcome screen presents a single chat-first journey, a route globe integrated into the hero, starter questions, and the case-file rail.
- **Try the fictional case** loads two watermarked sample documents and a date-of-birth mismatch. After creation, the case rail stays collapsed and the comparison plus next action remain in the conversation.
- The preset “What does Non-ECR status mean?” returns the plain-language definition, distinguishes passport notation from personal eligibility, reflects the case’s recorded answer with a clear caveat, and shows links to the Passport Seva FAQ and Non-ECR document table.
- The optional 1–5 star rating saved successfully; the UI showed “Rating saved” and “Saved rating: 5 out of 5 stars.”
- The compact conversation kept the assistant response and composer readable without horizontal overflow in the observed chat state. The welcome and transcript use an internal scroll at this unusually short viewport; no fixed phone viewport override or full device matrix was run.
- The December UI/UX reference-library index was reviewed for chat, progressive disclosure, component accessibility, and motion references. It is a partial discovery index (116 deduplicated links from a supplied 803-record export); references were treated as ideas, not as adopted packages or assets. The current route-globe and chat composition remain custom; this review alone is not a design-system or accessibility sign-off.
- The production build completed with Vite 8.4.0 (4,569 modules transformed; JavaScript 314.38 kB, 97.08 kB gzip; CSS 46.19 kB, 11.02 kB gzip).

## Safety and test boundaries

- This browser pass used only the built-in fictional case. It did not upload any founder or applicant documents.
- UI upload controls now wait for the API health/privacy state. The public production preview disables upload controls, and the backend rejects upload request bodies before parsing until both production upload gates are enabled. The local development preview used for this browser check allows local file uploads; those bytes go to the configured PatraPilot API host.
- The API’s synthetic document stress run is recorded separately in `docs/stress_harness_log.md`. It exercises generated watermarked fixtures, not real identity records or real passport-office decisions.
- No hosted model, Flagsmith event, live deployment, legal review, accessibility audit, actual phone matrix, or real-document user study was part of this check. The implementation is not certified compliant or ready for public real-document handling.

## Follow-up build verification — 3 December 2026

- Added context-specific minor questions for Annexure D / parent attendance and the two-photo-ID issue. The updated Vite production build passed at 314.53 kB JavaScript (97.18 kB gzip) and 46.19 kB CSS (11.02 kB gzip).
- These new prompts have not yet had a separate browser interaction or screen-reader check. The earlier viewport observations above remain the latest manual browser evidence.

## Reissue conflict coverage warning — 3 December 2026

- The runtime now marks the exact unchanged-address / Normal / Adult / Others / “Validity Due to Expire” profile partial and links GOV-02 and GOV-24. It preserves the existing conditional address-proof requirement and asks the applicant to verify the conflicting advisor output with the jurisdictional office.
- Backend regression and production build pass. The warning was not separately opened in the browser or reviewed with assistive technology; no visual or accessibility claim is made for this state.

## Chat-first welcome and mobile replay — 3 December 2026

- Reviewed the live local preview at **320 × 460**, **390 × 844**, and **1440 × 900** CSS pixels using only the built-in fictional case and general questions. At 320 × 460, the welcome hero and transcript use internal scrolling while the message field, attachment affordance, final-decision note, and case-delete control remain reachable without outer horizontal overflow. The short-height view keeps the question shelf compact.
- Tightened the empty welcome state with a three-stop guide (“Start with a question,” “Check what matches,” “Take a clear next step”). At standard mobile width, all three starter questions wrap into visible rows instead of requiring horizontal discovery. Desktop keeps the journey in one compact row beneath the hero.
- From the welcome screen, “What does Non-ECR status mean?” opened a case, returned the distinction between the passport’s ECR marking and category-based Non-ECR eligibility, linked both Passport Seva pages, and asked whether the application is fresh or a reissue. In the fictional case, the follow-up about Non-ECR evidence gave category-specific guidance and retained official links. A five-star rating saved and displayed “Saved rating: 5 out of 5 stars.”
- Fixed a mobile cascade defect where an older absolute-position rule pushed the globe canvas outside its zero-height wrapper. The final phone layout places the textured globe in the free upper-right of the hero. At 320 × 460 it reduces the decoration and hides the step rail. No phone keyboard, screen reader, color-contrast tool, offline case, or full device matrix was tested; these checks are not an accessibility sign-off.
- Final production Vite build after the welcome and globe changes: 4,569 modules transformed; JavaScript 315.13 kB (97.24 kB gzip), CSS 50.17 kB (11.72 kB gzip). Backend suite: **170 passed**, with the existing two dependency deprecation warnings. The official source audit passed with 19 IDs, 8 archive hashes, 12 verified-but-unarchived entries, and zero errors; `pip check` found no broken requirements. The 10,000-profile rule matrix and 500-case generated-document run are the previously recorded engine evidence and were not repeated for this CSS/markup-only change.

## Tatkaal screening controls and final UI evidence — 4 December 2026

- The chat now collects five grouped yes/no/unsure answers for the listed Tatkaal exclusion families: legal/travel/police, origin, fresh special category, reissue personal change, and minor Annexure C. The groups request no narrative details. An unanswered group keeps the screen pending; yes/unsure does not expose the additional-document count; a clear screen shows only that Tatkaal-specific count and retains the eligibility caveat.
- This is a consequential form change, so it is not visually signed off: two attempts to inspect the current app through the computer-use service timed out before the new controls were replayed. The last manual browser evidence remains the 3 December replay above. No keyboard, screen-reader, reduced-motion, contrast, or fresh phone-width pass is claimed for the new screen.
- The production Vite build passed after these UI changes (4,569 modules; JavaScript 315.72 kB / 97.39 kB gzip; CSS 50.17 kB / 11.72 kB gzip). Backend regression coverage passed 185 tests; the 10,000-profile deterministic matrix passed its selected screen invariants. These build and rule checks do not establish visual usability or passport approval accuracy.
- The recovered UI/UX index was treated as a partial research library (116 deduplicated references from 803 supplied records). Relevant task and chat patterns informed progressive disclosure, hierarchy, and clear status/source cues. The route globe remains integrated with the hero, not an unrelated animation block. No reference site, asset, animation package, or component system is claimed as copied or adopted. The newer founder-curated resource pack has not yet been received.

## Objection notice review cue — 4 December 2026

- Added an in-thread cue that shows a detected `OBJnn` code beside an objection notice, reminds the applicant to verify it against the original, and opens a source-backed chat answer. The case rail also lists the limited official guidance and its source links. If no clear code is read, the UI offers a review action and a safe question that does not attach or quote notice contents.
- Vite production build passed after this markup/style change. No browser replay, keyboard run, screen-reader pass, or mobile-specific visual review was performed for the new cue; the previous 3 December replay and Tatkaal limitation remain the latest manual evidence.

## Source-backed FAQ prompts — 4 December 2026

- Added context-specific next questions after the birth-date cutoff, recent-move/address-history, and Tatkaal/name-change answers. They map directly to deterministic, source-cited responses and do not add a fourth starter question to the empty welcome screen.
- The prompt selection is based on the assistant's visible answer. This markup-only change has a successful production build but no fresh browser, keyboard, screen-reader, or phone replay; the limitations above remain in force.

## Upload acknowledgement and final welcome replay — 4 December 2026

- Replayed the local frontend with a deterministic API and synthetic-only case database. No applicant or founder documents were used. At the 1264 × 793 screenshot surface, the welcome headline, both primary actions, privacy disclosure, three journey steps, starter questions, and composer were visible; the integrated globe destination label fit inside its canvas. The status banner occupied its own row and did not cover the transcript.
- In the document dialog and chat attachment flow, the acknowledgement began unchecked and sending was unavailable. After checking it, the generated PDF upload completed and the case updated. The parser labelled this fixture “Other document”; this pass validates the acknowledgement and upload interaction, not document-classification or field-extraction accuracy.
- The case workspace at 390 × 844 remained usable in the earlier narrow replay; the final CSS adjustment in this follow-up targeted desktop welcome sizing and was not a new full phone-matrix pass. Keyboard review confirmed that the initial focus stop is “Skip to content.” No complete keyboard path, screen-reader, reduced-motion, automated contrast, or assistive-technology audit was performed.
- The acknowledgement is client-side only; the API does not authenticate an applicant, assert the checkbox, or keep a consent receipt. It is not legal consent or a production approval. The temporary preview and API were stopped. The generated QA directory remains because the shell safety policy refused its removal; `BUILD_STATUS.md` records its exact path and contents.
