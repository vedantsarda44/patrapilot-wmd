# PatraPilot UI/UX reference brief

Updated 6 December 2026. This is the current chat-first direction; earlier hackathon screens remain archival.

## Product-specific direction

PatraPilot should feel like a composed passport-preparation desk: reassuring at first glance, clear about what it knows, and focused on the next useful action. The interface uses an Outfit variable sans for operational text and an Instrument Serif display face for the welcome headline. Warm paper frames a deep teal/navy hero; amber marks the route, primary action, and attention cues. The app's own design system remains in place; references are inputs, not a template to copy.

The first screen uses one composition rather than a detached animation section. The invitation and action share a dark teal hero with the globe and route; a Start → Compare → Prepare sequence anchors the lower edge. Suggested questions follow, and the composer stays visible as the next action. The copy distinguishes official requirements from optional preparation and does not imply that an optional document changes eligibility or guarantees acceptance.

## Motion concept and implementation

The custom canvas illustration uses a dotted globe, graticule and orbit, a traced amber route, and a paper-plane marker that follows the curve. It is a decorative, fixed illustration, **not** a live itinerary, applicant-location signal, government map, or promise of passport issuance.

The paper plane traces the globe route for 2.6 seconds. A curved connector then draws from the landing point into a brief assistant greeting; that greeting settles into the chat header with a compact still globe, so the motif stays attached to the conversation after the flight. The user can skip the arrival on first run or replay it later. The first task prompts and composer remain usable without waiting. Reduced-motion preference lands directly on the settled chat without replay. The globe uses the existing React/canvas stack and Natural Earth-derived land dots; GSAP only animates the small chat handoff. `requestAnimationFrame` stops at the route endpoint and on unmount.

## How references shaped the work

- The recovered UI/UX reference library was used to review task hierarchy, progressive disclosure, visible source/status cues and motion purpose. It is a partial discovery collection: 116 deduplicated archive-derived references from a supplied 803-record X export that stopped at a pagination guard. It does not represent the full source account.
- The `gpt-taste` critique was used to test an asymmetric type-and-globe composition and Outfit as the interface face. Randomly surfaced testimonial-carousel and scroll-pinning ideas were rejected as a poor fit for an appointment-preparation workflow; the interface has no invented testimonials, data-driven motion, or scroll trap.
- Online motion references informed the curved-route metaphor, route drawing, timing and reduced-motion treatment. The canvas flight now leaves a still globe in the settled assistant greeting, connecting the hero to the live chat; the animation is one-shot and decorative, and chat actions do not wait for it.
- The independent motion review and source links are in [motion-design research](motion-design-research.md).

The recovered reference archive is a discovery library, not a license. No reference screen, unverified component, stock art, or remote font is embedded in the product. The chosen typefaces are bundled locally.

## Visual evidence and limits

- [Settled arrival, 1440 × 1000](visual-qa/welcome-arrival-2026-12-06.png) and [endpoint during the route, 1440 × 1000](visual-qa/welcome-flight-endpoint-2026-12-06.png) show the earlier integrated hero/globe states; they predate the current token-to-chat handoff and should be read as archived visual evidence, not screenshots of the final transition.
- [Earlier in-flight frame, 1440 × 1000](visual-qa/globe-flight-midway-2026-12-06.png) — captured about 1.8 seconds into the route sequence, before the persistent endpoint-label refinement.
- [Globe flight mid-animation, prior capture](visual-qa/globe-flight-midway-desktop.png)
- [First-run Non-ECR conversation, prior capture](visual-qa/chat-non-ecr-desktop.png)

The desktop artifacts are static screenshots from a local, deterministic, upload-disabled preview. They predate the persistent settled-globe refinement. The revised animation and compact globe were inspected in the live local browser at 1280 × 800 and 390 × 844 CSS px; layout metrics were also checked at 320 × 640. The document width matched the viewport and the composer remained within the view at all three sizes. No current screenshot artifact was saved for this live pass. Screen-reader behavior, measured contrast, physical-device performance, complete keyboard navigation and independent accessibility review remain open.

## Keep refining

Keep the landing motion short, interruptible by navigation, and decorative. The first meaningful task and composer must remain available without waiting for the animation. Do not animate case facts, requirements, source claims or personal data. The responsive visual spot-check is complete; review physical-device behavior, accessibility and motion performance before calling release QA complete.
