# Frontend

**Status: product screens exist.** The public site, authentication screens, and authenticated workspace are in `frontend/`. Signed-in pages call the financial API. A signed-in production Safari session completed synthetic upload, deterministic and live reconciliation, a supported partial approval, and a confirmed fresh reconciliation. The same session later created native INR and EUR workspaces and showed authoritative currency formatting. Chaos experiments stayed disabled on the production API. The superseded approved review shows the stored comment and decided time, and it has no decision form. `/dev/preview` shows a labeled synthetic demonstration and is not part of a production response. Settings include a default-currency selector. Formatting uses the record, dataset, or workspace currency, not that preference.

## Architecture

Next.js 16 App Router, React 19, TypeScript, Tailwind CSS 4, and the existing shadcn/ui primitives. Geist is the typeface of the application. The public landing page uses Inter Tight instead. Financial figures use `font-variant-numeric: tabular-nums` through the `num` class.

Routes:

| Route | What it shows |
| --- | --- |
| `/` | Public landing page. An interactive payment slip, followed by the reconciliation engine, workflow, financial integrity, resilience and benchmark sections. Replay a payment stays on this page. It does not use `/dev/preview`. |
| `/login`, `/signup`, `/forgot-password`, `/reset-password`, `/auth/confirm` | Existing Supabase screens. |
| `/account` | Existing profile and workspace panel. |
| `/app` | Workspace overview. Requires a session. |
| `/app/new` | Dataset, upload, configuration and queue confirmation. Uploaded rows are validated before configuration. |
| `/app/runs`, `/app/runs/[runId]` | Run list and the evidence explorer. |
| `/app/agents` | Stored agent and integrity activity. |
| `/app/reviews` | Human review queue. |
| `/app/resilience` | Chaos experiment form. |
| `/app/benchmarks` | Recorded evaluation figures. |
| `/app/audit` | Append-only audit explorer. |
| `/app/settings` | The existing account panel inside the product shell. |
| `/dev/preview/...` | Development-only copies of the same screens. Production returns 404. |
| `/dev/shell` | Older navigation shell, also 404 in production. |

`frontend/proxy.ts` sends an unsigned request for `/account` or `/app` to `/login`.

## Design system

The dashboard scopes its palette and motion in `frontend/components/layout/workspace.css`. Shared defaults live in `frontend/app/globals.css`.

| Token | Light |
| --- | --- |
| Background | `#F4F5F7` platinum canvas with metallic silver ambient gradients |
| Graphite sidebar | `#151718` |
| Primary | `#151718` |
| Success mark | `#059669` |
| Success text | `#047857` |
| Warning | `#D97706` |
| Risk | `#DC2626` |

The success text is darker than the mark so small labels stay readable on the light background. Dark mode uses `#34D399` for success text. The default theme is light. The preference is stored as `ledgerguard-theme`. The dashboard header includes the theme switch. First-workspace setup stays light and hides that control. The public landing page stays light even when a dark preference is stored.

The logo is an inline shield with three ledger lines in `frontend/components/brand/logo.tsx`. Cards use a medium radius. Statuses pair a word with an icon.

The overview separates source counts from decisions. Outstanding, stored discrepancy, observed difference, and unresolved exposure come from the current completed run of each dataset. Confirmed outstanding of zero is labeled when unresolved cases remain. Unresolved exposure is labeled as not a confirmed loss. Financial labels and amounts stay on one line. The summary uses four columns on a wide card, two columns at intermediate widths, and one column on a narrow card. Longer calculation notes stay in the Calculation disclosure. The interactive ring compares automatic approvals, reviewer approvals and pending reviews on those current runs. It does not combine unmatched source rows with decisions. Audit and review shortcuts lead to their respective workspace pages. Currency selectors keep the eight codes in a fixed order and align the flag, name, ISO code, and symbol.

The run explorer exposes source evidence and expandable investigation and integrity results. Starting another run for a dataset that already has human-authorized decisions shows the fresh-reconciliation notice and requires an explicit confirmation. The review queue defaults to current actionable reviews and has a Superseded filter for earlier read-only reviews. The review form clears its draft on case or filter changes. The benchmark chart uses recorded scenario scores, with source paths and limitations in expandable details. Settings refreshes the workspace list after creation.

## Landing motion and surfaces

The header keeps a translucent light surface while scrolling. Resilience shares the light section palette. The closing section fades into a pale footer. The hero and replay retain their own timing. `landing-motion.tsx` replays entrances in either scroll direction, applies eased depth to visible groups, and staggers the case grid and closing strip. Content remains visible without JavaScript. Reduced motion skips entrance effects.

## Landing hero

`components/landing/hero/landing-hero.tsx` shares the selected example with the reconciliation engine. The payment slip in `hero/payment-slip.tsx` compares the bank, ledger and invoice amounts from the synthetic sample. Switching from Exact match to Shortfall shows the amount that still needs review. See how it works opens that example in the replay.

The desktop layout places the slip beside the headline. Narrow screens stack them. The slip respects reduced motion. The public page no longer loads sculpture images.

## Landing reconciliation engine

The `#product` section, `components/landing/engine/reconciliation-engine.tsx`, replays the deterministic matcher on three synthetic v1 records. It is labelled "Replay of the deterministic matcher on three synthetic v1 records. Not customer data."

- `lib/landing/engine-cases.ts` holds the three cases. `engine-cases.test.ts` checks that every record is a real row in `eval/datasets/v1/inputs`, that the labels match the scenario type in `labels.json`, and that the rule names and outcomes agree with `docs/matching.md`.
  - INV-95724, exact match: `exact_trio`, authorized automatically.
  - INV-64208, shortfall: $233.00 cash against a $2,014.00 invoice. `partial_or_amount_discrepancy`, escalated, nothing allocated. The dataset labels this case a partial payment; the matcher does not decide that, it sends the case to review.
  - PAY-68179, ambiguous: one cash pair against two equal invoices. `ambiguous`, escalated, no invoice chosen.
- Records ride in on three source rails, wait so their amounts can be read, remain visible while the trace reaches the decision panel, and the decision leaves on one of two exits: "Authorized automatically" (16 in the recorded run) or "Review queue" (14 in the recorded run). The selected result remains visible until another case starts. A readout under the engine compares the amounts and names the rule.
- At every width the selected case plays once when its diagram is in view. The rails draw over 420 ms and the case takes 3.2 seconds of animation time. Pause, resume, replay or switch cases without moving the page. Reduced motion shows the selected outcome immediately.
- `components/landing/engine/use-section-motion.ts` handles the section's entrance and exit. Scroll position puts each group (the heading block, the diagram) in a hidden, shown, or past state. The change then plays with a decelerating curve, so elements arrive quickly and settle after the scroll stops. The heading lines rise through a mask, the eyebrow, description, and tabs follow in a stagger, and all of them resolve from a blur. The decision panel grows from a smaller, softened state on a critically damped spring (no bounce), and the rails draw in behind it. Leaving, the copy lifts out first, then the engine blurs and fades, then the rails and records. Every state reverses when scrolling back, and the thresholds have a margin so a small scroll does not flicker. A separate, spring-smoothed parallax drifts the copy, the engine, and the rails at different rates. Exits are timed against the next section: the heading fades once it is mostly past the top, and the diagram (on narrow screens together with its readout and caption) only after the end of the section is well up the screen, by which point the workflow heading is already rising below it, so no screen between the two sections is empty. Nothing delays or hijacks the scroll. With reduced motion every layer sits at rest.
- `components/landing/engine/geometry.ts` lays out the rails, exits, and chips for the measured stage. The frame function writes transforms straight to the DOM instead of re-rendering React on every scroll event.
- The visual is `aria-hidden`. A visually hidden list carries the three case summaries for screen readers.
- The central panel reports the exact difference, payment shortfall or number of candidate invoices. Inputs stay visible beside the result.

## Landing workflow

The `#how` section in `components/landing/workflow/workflow-journey.tsx` keeps the bank, ledger and invoice rows visible while an invoice reference moves between decision steps. It uses a light statement and a graphite panel. They stack below 861 px. The previous sculpture rail remains available in the asset folder but is no longer rendered.

- Fast route shows the recorded exact match for INV-95724. The matcher and integrity gate handle the $68.00 trio without model tokens.
- Selective AI route uses the synthetic rows and illustrative full-settlement proposal from `lib/landing/integrity.ts`. The investigator proposes full settlement. The illustrative verifier supports it, but the deterministic gate rejects the $1,781.00 gap between the $233.00 payment and $2,014.00 invoice. The proposal and verifier response are examples. The verdict was reproduced with the local gate.
- Selecting a route starts playback unless reduced motion is requested. Visitors can pause, restart, advance or choose a step. Manual navigation stops playback. The timer runs only in view and stops on the final decision. A screen-reader list covers all eight pipeline stages. The browser makes no model request.

## Landing financial integrity

`components/landing/integrity/settlement-checks.tsx` pairs the source rows with a six-step verification log. Choose a rule settlement, an unsupported full settlement, reused records or competing invoices. The log stops at the first failed check and shows the backend reason code. The examples and verdicts come from `lib/landing/integrity.ts`. Run `cd backend && .venv/bin/python ../frontend/scripts/integrity/check_landing_cases.py` to reproduce them.

## Landing resilience

`components/landing/resilience/recovery-trace.tsx` replays five illustrative sequences from `lib/landing/resilience.ts`. Each fault has a selectable event list, the final recorded mode and source context. Events and timing illustrate the sequence. The recorded figures are from fake-provider chaos runs documented in `docs/chaos-lab.md`. No live provider is invoked.

Both sections use `use-replay.ts`. The timer stops outside the viewport and pauses on event selection. A selected example plays once and holds the outcome. Visitors can replay or cycle through all examples. Reduced motion shows the final result without autoplay and expands the recovery explanations.

## Landing benchmarks

`components/landing/benchmarks/case-comparison.tsx` compares exact matching (4/25) and deterministic rules (22/25) on synthetic v1. The 25 numbered controls follow the harness scenario breakdown. Switching scorers keeps the selected case. The three rules misses have shortcuts showing their escalation outcomes. The segmented meter represents the total correct, while the matrix identifies individual cases. Correct grading can include a correct escalation. Allocation metrics below the comparison always describe the deterministic run.

The shared responsive layout and transitions are in `components/landing/evidence.module.css`. These sections replace the original verification column, terraces and blades.

## Landing closing and footer

`components/landing/closing/closing-horizon.tsx` summarizes the recorded sample in `lib/landing/closing.ts`. Each mark represents one decision, grouped by outcome. Text totals provide the same information without relying on color. Replay a payment restarts the selected case at `#replay`. The footer links to page sections, account access, GitHub and the top of the page.

## Shared pieces

- `components/layout/product-shell.tsx` — sidebar, mobile sheet, breadcrumbs, workspace selector, theme switch, account menu.
- `components/shared/data-state.tsx` — loading and failed requests. A failed request is not rendered as an empty workspace.
- `lib/formatters/money.ts` — formats integer minor units for USD, INR, EUR, GBP, AED, SGD, CAD, and AUD. It does not divide through a JavaScript number. INR uses Indian grouping. AED keeps the dirham sign before the digits. Unsupported codes and unsafe integers render as unavailable. An unknown amount stays unknown. Formatting uses the record, dataset, or workspace currency, not the user's default preference.
- `lib/formatters/labels.ts` — lifecycle, processing mode, review state, and audit descriptions. A review comment must be at least 12 characters.
- `lib/api/client.ts` — `apiRequest` with the session bearer token. Error codes cover 401, 404, 409, 422, 429, and 503.
- `lib/api/finance.ts` — typed readers and writers for the financial routes.
- `lib/api/stream.ts` — execution events through `fetch` and an `Authorization` header. The token is not placed in the URL. The helper is not yet attached to a live run page.
- `lib/benchmarks/recorded.ts` — committed evaluation ratios. There is no benchmark API.

## Connected endpoints

The live `/app` screens call these routes when a session and a workspace exist:

- `GET /workspaces`
- `GET /workspaces/{id}/summary`
- `POST /workspaces/{id}/datasets` and `POST /datasets/{id}/sample`
- `POST /datasets/{id}/sources/{bank_statement|ledger|invoice}`
- `GET /datasets/{id}/records`
- `POST /workspaces/{id}/reconciliation-runs` and `POST /reconciliation-runs/{id}/cancel`
- `GET /workspaces/{id}/reconciliation-runs`, decisions, reviews, audit-events, and execution-events
- `GET /reconciliation-runs/{id}`, investigations, and integrity-checks
- `POST /reviews/{id}/decision`
- `POST /workspaces/{id}/chaos/experiments`

Sample CSV links point at `GET /samples/bank_statement.csv`, `ledger.csv`, and `invoice.csv` on the API origin.

A 404 from the chaos route is shown as disabled. The page does not invent a recovery. A review decision waits for the server. HTTP 409 and `integrity_rejected` stay on the form. Approval asks for authorized cents and does not fill them in.

## Development fixtures

`/dev/preview` renders the same components with `frontend/lib/fixtures/preview-data.ts`. The selector identifies the sample workspace. The six rows are one exact Northwind trio and one shortfall. Preview actions do not call the API. Each preview page calls `notFound()` when `NODE_ENV` is `production`.

The benchmarks page uses the recorded artifact file on both the live and preview routes. It is not workspace data. Failed live requests do not fall back to the preview file.

## Authentication

Sign-in, registration, password recovery and password reset share a fixed light glass form and a desktop sample receipt. The form and receipt respect reduced motion. The workspace keeps its own theme preference. Google and GitHub controls use inline marks and the existing OAuth handlers.

Login, signup, email confirmation, forgot password, reset password, Google, GitHub, and the password visibility toggle are the existing screens. The product shell adds the logo and a light default theme. It does not replace the session or weaken token checks. Production pages for login, signup, and recovery load. Google and GitHub buttons reach the provider sign-in pages. Outstanding live inbox, OAuth consent completion, password reset, password change, two-user isolation, and logout-then-deny stay open.

## Responsive behavior and accessibility

The sidebar is a sheet below the `lg` breakpoint. At widths up to 760px ledger tables stack into labeled rows. Wider tables scroll inside their frame. The account menu uses an initial. Playwright checks that the landing heading stays inside a 390px viewport. Focus rings, labels, table captions, and a skip link are in the shell. Charts include numerical values. The dashboard enables entrance, strip and sidebar animation only when the browser allows motion. UTC formatting is consistent across browser engines.

## Checks

From `frontend/`, with Node.js 24 on `PATH`:

```bash
npm test
npm run typecheck
npm run lint
npm run test:dashboard
npm run build
npm run test:e2e
```

The dashboard suite starts a development preview server on port 3088. It uses fixture data and exercises all ten routes in Chromium and WebKit, including light and dark appearance, theme persistence, the light silver Outstanding card, immediate sidebar selection, the eight-currency selector, INR grouping, and overview amount layout at the representative viewport widths.

Start the local API on port 8000 for the unauthenticated profile assertion. Playwright starts the production frontend server. Chromium and WebKit cover the landing page, its fixed light appearance, fixed light sign-in with Google and GitHub marks, the unsigned `/app` redirect, and the production 404 for `/dev/preview`. Those tests do not upload a file or record a review.

Local development: `npm run dev`, then http://localhost:3000. The demonstration is http://localhost:3000/dev/preview while `NODE_ENV` is `development`.

## Still open

- Live inbox confirmation, OAuth consent completion, password reset, password change, and logout-then-deny on production.
- A production chaos experiment. Chaos stayed disabled on the hosted API.
- Attach `readEventStream` reconnect and duplicate event ids on a production run. A signed-in production session did complete upload, reconciliation, and review.
- Profile save and workspace creation from `/app/settings` against the live account API, if not repeated in the final authentication pass.
- A production Lighthouse score. Local Playwright timings are not that score.

### Post-login presentation

Workspace setup uses a centered translucent form with the profile menu. The normal navigation and workspace selector appear after setup. The dashboard header scrolls with the page. Page headings replace breadcrumbs. The public and authentication shells are separate.

Design references include [Muzli dashboard examples](https://muz.li/blog/best-dashboard-design-examples-inspirations-for-2026/) and [Naimur Rahman's dashboard study](https://dribbble.com/shots/27591082-AI-Trading-Signals-Dashboard-UI-Design).

Workspace setup now shares the light authentication background and hides the theme control. Dashboard appearance preferences resume after setup. The public navigation expands at 1120 px. Explore demo opens the selected reconciliation case and a five-step tour with previous, next and exit controls. Public pages set a light document canvas for overscroll.

The dashboard header includes the theme switch. A single workspace uses a static label. Multiple workspaces open a separate menu below the label. The profile menu closes on Escape or an outside click.

The dashboard uses a single background across desktop navigation, header and content. Light mode uses a Premium Silver canvas: deeper metallic silver at the top, platinum `#F4F5F7` towards the bottom, frosted silver card surfaces, and a silver selected navigation treatment. The light Outstanding / Discrepancies card uses the same silver range with graphite figures. Dark mode uses `#101112` with the original teal and blue ambient gradients, including the charcoal Outstanding / Discrepancies card. The theme switch toggles only light and dark. The decision ring has a centered inset and Recent activity uses plain timestamped rows.

Decision shares and counts follow the [Carbon chart anatomy guidance](https://www.carbondesignsystem.com/building-blocks/data-visualization/chart-anatomy).

The open decision arc uses rounded ends and a responsive legend. Select a category to see its count and percentage.

Desktop headings without actions share a row with workspace controls. Decision arcs use muted teal, lavender and amber with separate light and dark shades.

Overview and run details reserve a separate row for workspace controls to keep page actions accessible after navigation.

The dashboard retains its own background during workspace lookup. Setup appears only after an empty result.

### Loading and navigation

The public home page skips session lookup. Protected navigation retains server checks. The client fetches verified identity and owned workspaces concurrently and waits for both before releasing data. Account reads run in parallel. Dashboard routes use layout-specific skeletons with reduced-motion support and immediate scroll reset. The runs list waits for dataset names and reports lookup errors with retry.

Dashboard filters use DashboardSelect for run status, audit actor and fault scenario. The popup uses a portal, a gap from the trigger and a scrollable list. New reconciliation uses file inputs and the shared workspace and account menus. Use Node 24 for local development.

The dashboard renders its navigation and skeleton independently of the URL reader. Sidebar links use client navigation, mark the destination on click, and prefetch the workspace routes. Cached route views stay mounted and skip the entrance animation after the first paint. Workspace data is cached in memory by resource key and revalidated on each visit. A late response cannot replace a newer route. Unsigned public routes skip the provider lookup; `/app` and `/login` still verify the session. Workspace initialization offers a retry after 90 seconds and ignores late results from expired attempts. A failed GET is retried while a sleeping API starts. A queued or processing run stays in that state until the API reports otherwise. Settings reuses the verified workspace session and loads the profile without a second workspace list.

The default logo is monochrome. The browser SVG, fallback ICO and Apple home screen PNG use the inverse shield on charcoal. The idle Next.js development badge is disabled. Build and runtime errors remain visible.

The only declared tab icon is /ledgerguard-mono-v2.png. SVG and ICO remain available for older requests.

The optional three-step workspace tour opens from the empty Overview or the profile menu. It links to New reconciliation, Reconciliations and Review queue. Closing it does not create or change financial records.
