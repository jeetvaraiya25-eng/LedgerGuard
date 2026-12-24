# LedgerGuard landing page audit · 23 December 2026

Reference point: the unmodified export on 921af62. All paths below are relative to frontend. Review priorities reflect what blocks access to content, affects the accuracy of a claim or consumes resources before interaction. No critical defect was established in this public-page review.

## A. Bugs and compatibility

| Priority | Section and source | Observation | Recommended change and benefit | Risk |
| --- | --- | --- | --- | --- |
| High | Navigation · components/layout/site-header.tsx | At 320 px the menu ends at x=332 even though the document overflow test passes. | Compact the brand spacing and CTA below 375 px. Check the actual button bounds so all actions stay reachable. | Low |
| High | Workflow, safety, resilience · app/globals.css | The first inspection missed global 80 px scroll padding. Benchmarks added another 64 px. A 320 px WebKit phone test intermittently stopped before Resilience, even after waiting for menu close. | Use one 72 px offset. Jump directly on mobile and let the section reveal in place. | Low |
| High | Resilience and benchmarks · failover-terraces.tsx, benchmark-blades.tsx | Each custom radio is a Tab stop and has only a click handler. | Use one Tab stop per group, wrapping arrows and Home/End. Preserve the replay selection on keyboard input. | Low |
| High | Hero · landing-hero.tsx, sculpture.tsx | The intro function always returns its animated props, including delayed opacity and blur. The canvas samples reduced motion only on setup. Short screens can hide the hero before the following section covers its 600 px minimum. | Bypass the intro on reduced motion, disconnect pointer lighting when preferences change and measure actual stage height. | Low |
| Medium | Workflow and closing · workflow-journey.tsx, closing-horizon.tsx | Unresolved cases are described as always reaching two agents or waiting for acceptance. The coordinator has budgets and fallback, and human review can reject. | Distinguish eligible investigations and human review from guaranteed acceptance. | Low |
| High | Engine · reconciliation-engine.tsx | Phone case clicks reset a ref but the timer kept incrementing an older local value. | Read and update one elapsed time so a tap survives the next animation frame. | Low |

## B. Performance and engineering

| Priority | Section and source | Observation | Recommended change and benefit | Risk |
| --- | --- | --- | --- | --- |
| High | Workflow through footer · landing section TSX files | Chrome at 1440 px requested all 15 renders before scrolling, 1,324,628 encoded image bytes. | Lazy-load distant renders with async decoding. Keep both hero bases and nearby engine eager to protect the initial handoff. | Low, check fast scrolling |
| Medium | Benchmarks · benchmark-blades.tsx | 25 cases each mount both overlay images. The counter runs a reverse comparison on initial mount outside the viewport. | Render only possible overlays and skip initial counting. Reduce clipped layers without changing the render assets. | Low |
| Medium | All sections · engine/use-section-motion.ts | Multiple scroll subscriptions per group update state even in reduced mode. | Skip disabled updates, keep the existing springs and reversible thresholds. | Low |

## C. Minor visual refinements

| Priority | Section and source | Observation | Recommended change and benefit | Risk |
| --- | --- | --- | --- | --- |
| High | Hero and all section CSS modules | Pale inactive controls and gray text (#8f9393 on #f6f7f7) have only about 2.9 to 1 contrast. Hover also fades controls. | Deepen text tones, retain the two-tone headings and use darker hover feedback. | Low |
| Medium | Hero · landing-hero.tsx | At 320 × 568 the scroll prompt hits the bottom edge. At 1440 the message waits 1.2 seconds before starting to appear. | Fit the stage to short screens, tighten the cascade and retain the curved blur reveal. | Low |

## D. Approval required

| Priority | Section and source | Evidence | Proposed experiment and benefit | Risk |
| --- | --- | --- | --- | --- |
| Medium | Mobile hero · hero-dashboard.module.css | At 320 px the dashboard's base em is just 6.1 px. | Prototype a distinct phone dashboard showing one invoice and its three source totals for legibility. | High, changes the approved composition |
| Medium | Engine and workflow · engine.module.css, workflow-journey.tsx | The pinned engine spans 270svh and the narrow workflow occupies over 2,200 px at 320 px. | Compare a shorter replay with direct step selection to reduce travel. Keep all cases and evidence. | High, changes pacing and interaction |
| Low | Shared animation system · engine/use-section-motion.ts and section components | Separate position observers, springs and clocks are distributed across the sections. | Profile a shared timeline against real mobile frame traces before considering a rewrite. | High, could disrupt reverse scroll and restored positions |

Design references reviewed: [Synex by Awsmd](https://dribbble.com/shots/27265126-Synex-AI-Fintech-Website), [Numeric](https://www.numeric.io/), [Modern Treasury](https://www.moderntreasury.com/products/ledgers), [Motion](https://github.com/motiondivision/motion) and [react-spring](https://github.com/pmndrs/react-spring). Preserve the glass and steel, use the actual record and verdict as the visual focus, and keep one motion library. No third-party artwork or example code was imported.

## Outcome and measurements

Implemented A–C with the original 15 WebPs. D remains a proposal. The mobile navigation fix uses native fragment navigation without long-distance smoothing below 1280 px. Manual scrolling remains native. After the menu-close timing experiment still failed under load, the simpler CSS fix passed the full suite and five additional WebKit repeats.

Chrome on localhost, production build, fresh browser contexts, 1440 × 900, fine pointer, no network throttling. Resource Timing was sampled about 3.2 seconds after load, before scrolling. The export was sampled once and the revised build three times.

| Measure | Export | Revised |
| --- | ---: | ---: |
| Landing artwork requests | 15 | 6 |
| Encoded artwork bytes | 1,324,628 | 575,388 |
| Encoded JS resource bytes | 350,579 | 350,979 |
| Initial cumulative layout shift | 0 | 0 in each sample |
| LCP in ms | 884 | 352, 104, 80 |
| Right edge of menu at 320 px | 332 px | 308 px |
| Clipped benchmark image layers | 50 | 25 |

The image difference is 749,240 bytes deferred (56.6%). Scrolling still loads the remaining artwork. The overlay count describes DOM elements, not unique image downloads. No bundle reduction was observed. Local LCP varied widely, including a 952 ms intermediate run. Delayed content can be excluded from a paint candidate, so these measurements cannot establish a production speedup. Contrast against #f6f7f7 increased from 2.89 to 3.84 for large muted headings and to 5.41 for secondary text using the new muted token. These checks do not certify contrast across all animated states.

Reproduced the synthetic deterministic run with the local harness. Scenario accuracy was 22/25, allocation precision 76/76, recall 76/79 and F1 152/155. The committed exact-match comparator is 4/25. Scores refer to the development sample only. The four integrity checks returned PASS, FAIL, CONFLICTING_EVIDENCE and INSUFFICIENT_EVIDENCE as expected. Agent and failover illustrations remain distinct from live provider results.

A separate browser script scrolled by one eighteenth of a viewport per animation frame, jumped rapidly across sections, then visited every section in reverse with 1.25 seconds to settle. Both engines returned visible headings with no visible unloaded images or page errors at the sampled positions. At 1440 × 900 and 390 × 844 respectively, Chrome's median/p95 animation frame intervals were 17/17 and 17/17 ms. WebKit recorded 17/22 and 17/19 ms. These are local callback intervals over 193 and 232 intervals per run. They do not measure GPU presentation, physical phone memory, field interaction latency or native Safari performance.

See [testing status](testing-status.md) for browser, auth and provider boundaries.

## Approved follow-up

The owner subsequently approved the mobile preview and shorter replay in D. The phone preview now compares the bank, ledger and invoice for one case at a time. The [Numeric reconciliation guide](https://www.numeric.io/blog/bank-reconciliation-automation) informed the emphasis on transaction matching and exception review. All examples come from LedgerGuard. The original sculptures remain unchanged.

At 1440 × 900 the engine section measured 967 px between section starts, down from 2,430 px. The stage no longer pins. The visitor can switch, pause and replay without changing scroll position. The source amounts remain visible beside the selected decision. The earlier performance measurements above predate this follow-up. The shared timeline rewrite remains deferred.

## AI workflow follow-up

The workflow now compares the source amounts alongside a selectable decision trace. [HighRadius](https://www.highradius.com/en-gb/product/account-reconciliation-software/) informed the focus on matching records by value and reference. [Duco’s reconciliation discussion](https://du.co/willis-towers-watson-saltgate-putting-agentic-ai-to-work-in-reconciliation/) informed the distinction between investigating a discrepancy and authorizing an action. The interface and motion are original and use LedgerGuard’s own synthetic cases. The earlier rail observations and screenshots describe the previous layout.

## Evidence and recovery follow-up

The engine now shows the measured difference or candidate count. The integrity log, recovery trace and 25-case comparison replace the remaining central sculptures. The closing heading no longer uses image cutouts. Hero and footer artwork is retained, and the original renders remain available in the repository. The earlier image, performance and layout measurements describe the first audit pass only. See the updated [frontend guide](frontend.md) and [test results](testing-status.md).

## Final public page pass, 23 December 2026

This revision supersedes the hero and footer image notes above. The page loads no sculpture images. The opening payment slip and replay share a case selection. The closing strip summarizes a recorded sample run. The main copy uses short sample and simulation labels. Technical event names stay in the source fixtures. Explore demo restarts the selected case and offers a guided tour of the workflow, safety checks, resilience and benchmarks.
