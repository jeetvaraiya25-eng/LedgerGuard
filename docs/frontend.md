# Frontend

**Status: product screens exist.** The public site, authentication screens, and authenticated workspace are in `frontend/`. Signed-in pages call the financial API. A signed-in browser session has not completed a live upload, review decision, or chaos experiment. `/dev/preview` shows a labeled synthetic demonstration and is not part of a production response.

## Architecture

Next.js 16 App Router, React 19, TypeScript, Tailwind CSS 4, and the existing shadcn/ui primitives. Geist is the typeface. Financial figures use `font-variant-numeric: tabular-nums` through the `num` class.

Routes:

| Route | What it shows |
| --- | --- |
| `/` | Public landing page. Product marketing layout with an illustrative reconciliation preview, a local resilience simulation, and recorded v1 benchmark figures. Explore demo stays on this page. It does not use `/dev/preview`. |
| `/login`, `/signup`, `/forgot-password`, `/reset-password`, `/auth/confirm` | Existing Supabase screens. |
| `/account` | Existing profile and workspace panel. |
| `/app` | Workspace overview. Requires a session. |
| `/app/new` | Five-step dataset, upload, validation, configuration, and queue flow. |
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

Tokens live in `frontend/app/globals.css`.

| Token | Light |
| --- | --- |
| Background | `#F8FAFC` |
| Navy sidebar | `#0F172A` |
| Primary | `#2563EB` |
| Success mark | `#059669` |
| Success text | `#047857` |
| Warning | `#D97706` |
| Risk | `#DC2626` |

The success text is darker than the mark so small labels stay readable on the light background. Dark mode uses `#34D399` for success text. The default theme is light. The preference is stored as `ledgerguard-theme`.

The logo is an inline shield with three ledger lines in `frontend/components/brand/logo.tsx`. Cards use a medium radius. Statuses pair a word with an icon.

The written Phase 13 brief referred to reference images. Those images were not in the repository or the task payload. The layout follows the written structure: navy sidebar, grouped navigation, metric cards, tables, and an evidence panel.

## Shared pieces

- `components/layout/product-shell.tsx` — sidebar, mobile sheet, breadcrumbs, workspace selector, theme switch, account menu.
- `components/shared/data-state.tsx` — loading and failed requests. A failed request is not rendered as an empty workspace.
- `lib/formatters/money.ts` — currency from integer-cent strings. It does not divide through a JavaScript number. Non-USD and unsafe integers render as unavailable. An unknown model cost stays unavailable.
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

`/dev/preview` renders the same components with `frontend/lib/fixtures/preview-data.ts`. The banner says the figures are not live books. The six rows are one exact Northwind trio and one shortfall. Preview actions do not call the API. Each preview page calls `notFound()` when `NODE_ENV` is `production`.

The benchmarks page uses the recorded artifact file on both the live and preview routes. It is not workspace data. Failed live requests do not fall back to the preview file.

## Authentication

Login, signup, email confirmation, forgot password, reset password, Google, GitHub, and the password visibility toggle are the existing screens. The product shell adds the logo and a light default theme. It does not replace the session or weaken token checks. Outstanding live inbox, OAuth consent, profile save, two-user isolation, logout-then-deny, and production checks stay open.

## Responsive behavior and accessibility

The sidebar is a sheet below the `lg` breakpoint. Tables scroll inside their frame. The account control truncates on a narrow header. Playwright checks that the landing heading stays inside a 390px viewport. Focus rings, labels, table captions, and a skip link are in the shell. Charts are labeled counts, not color-only series. `prefers-reduced-motion` is respected by the theme transition styles already in the global sheet.

## Checks

From `frontend/`, with Node.js 24 on `PATH`:

```bash
npm test
npm run typecheck
npm run lint
npm run build
npm run test:e2e
```

Playwright starts the production server. Chromium and WebKit cover the landing page, the unsigned `/app` redirect, and the production 404 for `/dev/preview`. Those tests do not upload a file or record a review.

Local development: `npm run dev`, then http://localhost:3000. The demonstration is http://localhost:3000/dev/preview while `NODE_ENV` is `development`.

## Still open for Phase 14

- Exercise upload, queue, review, cancel, and chaos against a signed-in session and the running API.
- Attach `readEventStream` to a live run and verify reconnect and duplicate event ids.
- Confirm profile save and workspace creation from `/app/settings` against the live account API.
- Measure a production browser session. Dev compile times are not a Lighthouse score.
