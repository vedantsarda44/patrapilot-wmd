# PatraPilot UI/UX reference brief

Updated 12 December 2026. This brief records the current chat-first product direction. Earlier globe-and-plane concepts remain archival and are not part of the new welcome motion.

## Product-specific direction

PatraPilot should feel like a focused passport-preparation desk: clear about its service boundary, grounded in official references, and oriented around one useful next action. The interface pairs a warm paper surface with deep teal, ink, and amber. Operational text uses the bundled Outfit family; the welcome headline and artwork use a local-system editorial serif stack, with no remote font request. Its voice distinguishes cited official requirements from separately labeled optional safety-net notes.

The welcome is part of the conversation rather than a landing page that delays it. It offers a Non-ECR prompt and case questions, a visible entry to the fictional sample, and an immediate composer. User uploads are disabled in Vite development and whenever health reports `synthetic_only_uploads: true`, including the default local FastAPI launch. In those modes, copy says to use fictional or public-source material and not to select identity documents. Service health must confirm its storage mode before any message or case submission is enabled. The sample has an explicit Leave sample action, with copy that explains it clears the current tab and does not delete stored server data.

Guidance replies show official source IDs and titles as direct links, with a separate expandable reference note for the locator. The checklist labels official requirements and optional safety-net notes independently. Status is tied to actual API activity; no completion percentage or source-count-as-quality claim is shown.

## Folio-to-chat arrival

The welcome uses a large, original inline SVG: an application sheet and appointment receipt sit on an open folio; a connector draws from a highlighted detail into a question card, then an official-source cue resolves. This ties document comparison to the chat's source-linked answers without implying a live itinerary, applicant location, government system, or passport outcome. The illustration is inside the chat welcome, not a separate landing section. Its short, one-shot sequence completes in about 0.9 seconds. The first action and composer are usable immediately; neither waits for motion. The artwork has no external image dependency or added package.

The sheets settle, then the connector draws, the question card appears, and the source cue resolves. No element loops. `prefers-reduced-motion: reduce` disables the sequence and shows the same complete static illustration. The earlier globe, route, and paper-plane sequence is not reused in the opening or as a reduced-size animation.

## References and decisions

- The recovered UI/UX reference library informed progressive disclosure, hierarchy, readable interaction states and traceable sources. It is a partial discovery aid, not a source of copied components or assets.
- **Beautiful UI for AI Interfaces** informed the provenance and status choices: show what the answer cites, surface current processing state, and keep useful follow-up actions available. The product keeps its own typography, colors and layout rather than copying the reference styling.
- **AICSS** was used only to discover candidate patterns. No component code was copied because its exact source and accessibility behavior were not reviewed.
- The visual direction was adapted to the passport-preparation workflow: clear source provenance, an immediately usable chat, and a short original welcome that respects reduced-motion settings. The earlier globe-and-flight animation is not reused.

The reference archive is a discovery library, not a license. No stock art, remote image, remote font, or unreviewed component is embedded. The app bundles its Outfit and Instrument Serif font assets; the current welcome uses a system serif fallback stack and needs no remote font request.

## Browser evidence and limits

- The integrated welcome was measured in a live browser at **1440 × 900 CSS px** and **390 × 844 CSS px**. Desktop had no horizontal overflow; the artwork measured about **485 × 392 px**, and the composer fit at **y=684–809 px**. At mobile, page width matched the viewport, the **103 × 65 px** artwork stayed above the heading without overlap, and the composer remained visible at **y=692–807 px**. The final mobile screenshot call timed out, so these final phone findings are DOM/layout measurements, not a saved screenshot or physical-device check.
- The stateless sample response was checked in the browser: the answer included official source links and reference-note disclosures, and the general-chat view retained a visible **Open the fictional sample** action. The health-failure state was also checked: message controls remained paused and the retry action was visible.
- Reduced motion was emulated at **390 × 844 CSS px**. All five animated elements reported no active animation; the connector and source cue remained visible in their complete final state. The browser connection did not save a final screenshot. The temporary tab was not marked to persist after QA.
- These are a visual spot-check and responsive-state checks, not release accessibility certification. No screenshot artifact was saved. Screen-reader testing, measured contrast, physical-device performance, complete keyboard navigation and independent accessibility review remain open.

## Keep refining

Keep the arrival short, decorative and independent from the first task. Do not animate case facts, requirements, source claims or personal data. Preserve the mode-specific privacy wording, the explicit fictional-sample exit, and the distinction between official requirements and optional notes. Screen-reader testing, measured contrast, complete keyboard navigation, physical-device performance and independent accessibility review remain release gates.
