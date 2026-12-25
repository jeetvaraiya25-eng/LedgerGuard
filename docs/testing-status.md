# Testing status

## Final README · 25 December 2026

The README was rewritten for submission and checked against the code and these docs. Product screenshots in `docs/images/` were captured from production on 25 December 2026 in a synthetic test workspace. Reruns at commit `d57b839` plus this documentation change: 216 backend tests passed and 1 live Gemini test was skipped, 44 generator/evaluation/chaos tests, the v1 deterministic grade (22/25 scenarios, allocation precision 76/76, recall 76/79, 0/100 unaccounted), 78 frontend unit tests, ESLint, TypeScript and the production build. No live Gemini call was made.

## Pre-submission fixes · 25 December 2026

A signed-in production check with a new test account (workspace `Audit demo INR`, sample data, rules only, no model calls) found these issues. All are fixed here:

- Review explanations printed raw minor units such as "shortfall is 6000 cents" in an INR workspace. Explanations now read "60.00 INR" in the record's own currency. Existing stored explanations keep their original text.
- Saving the default currency in Settings worked and persisted, but existing workspaces keep their own currency by design, so the Overview did not change. The save message now names the workspace that keeps its currency and says new workspaces use the saved one. Amounts are never relabelled or converted.
- The onboarding Create workspace button sat outside its card. It now sits under the currency choice.
- Sign-up signs straight in when Supabase email confirmation is off. Supabase's built-in mailer only delivers to project team addresses, so confirmation links never reached other users. Confirm email was turned off in the Supabase dashboard by the owner.
- The first data load after the free API has been idle now waits up to about a minute, retrying 502 and 504 responses on GET requests only.
- Uploads reject non-ASCII digits, and amounts above the limit get a message that names the limit.
- Raw codes such as `INSUFFICIENT_EVIDENCE`, `run_completed` and `reconciliation_run` are shown as plain words. Calculation notes are shorter and no longer mention internal field names or "cents".
- Pages have their own browser titles, a link-preview image, and basic security headers.
- Backend tests find PostgreSQL 16 on macOS or Linux and no longer require the folder to be named `LedgerGuard`.

Checks: 216 backend tests passed and 1 live Gemini test was skipped; the v1 deterministic evaluation still scores 22/25; 78 frontend unit tests; TypeScript, ESLint and the production build passed; 38 dashboard preview checks passed in Chromium, including a new check that opens every calculation note in all eight currencies at 1440, 1024 and 390 px; 51 of 52 production-browser checks passed in Chromium. The remaining check needs a local API on port 8000. WebKit was not available. Production Overview, runs, reviews, agents, Resilience Lab, benchmarks, audit logs and Settings rendered in Chromium at 390 and 1024 px in light and dark themes with no horizontal overflow. Safari was not checked.

## Default currency save · 25 December 2026

Choosing another default currency and pressing Save could keep Indian Rupee. Settings reloaded the profile when the session token or workspace list changed, and that reload replaced an unsaved choice with the saved currency. Save then sent the old code. The reload now keeps an unsaved choice, Save sends the latest selection, and the currency menu closes and commits on a mouse click. Workspace currencies and financial records are unchanged.

Local checks for this fix: 210 backend tests passed and 1 live Gemini test was skipped, 44 generator/evaluation/chaos tests, 73 frontend unit tests, TypeScript, and ESLint. The dashboard preview suite, the production build, and the production-browser suite were not rerun for this fix. A production save of a non-INR currency after deployment has not been verified yet. During diagnosis the owner preference changed from SGD to USD to INR. It is INR until it is restored.

## Multi-currency overview layout · 25 December 2026

The Overview financial card could collapse because `.balances` used `minmax(0, 1fr)` tracks and the workspace inherited `overflow-wrap: anywhere`. That made a label or currency amount shrink to about one character, so production Safari stacked “Authorized settlement” and `₹6,000.00` vertically. The card stayed wide. Amounts now stay on one line, the summary uses four columns on a wide card, two columns below 1440 px, and one column below 641 px. AED amounts keep the dirham sign before the digits. The currency selector keeps flag, name, ISO code, and symbol in fixed columns.

Local automated checks for this correction: 210 backend tests passed and 1 live Gemini test was skipped, 44 generator/evaluation/chaos tests, 72 frontend unit tests, TypeScript, ESLint, the production build, 70 dashboard preview checks, and 104 local production-browser checks. The skipped test is the live Gemini smoke call. No live Gemini call was made. No database migration was added. Backend and financial records were not changed.

Local preview screenshots showed horizontal INR, CAD, and AED amounts in light and dark themes, including `₹35,00,04,000.00` and `CA$1,250,000.50 CAD`. A later check found the long CAD amount touching the next metric at 1920 px. Amount type now stays inside its column, and the summary uses two columns below 1440 px so those labeled amounts keep a visible gap. Layout checks measure the rendered amount text, not only the column box.

Frontend commit `6096607adca4a6b0e06a3d8a093746a718aed261` is on `main`. Vercel production deployment `dpl_FE4XoCqsFYV8AoChAYFFyT5tbrSG` is Ready and aliased to `https://ledgerguard-snowy.vercel.app`. The backend was not redeployed. A signed-in Safari session stayed on `https://ledgerguard-snowy.vercel.app/app` with workspace `SYNTHETIC Final Currency INR`. Rendered screenshots showed the workspace shell in dark and light themes. The Overview amounts, Settings currency selector, EUR workspace, and USD Phase 1 workspace did not paint in those screenshots. The main area stayed blank or black. Accessibility text is not treated as visual verification. No production run, review decision, or logout was performed. Financial records were not changed.

## Native multi-currency · 25 December 2026

Local automated checks for this batch: 210 backend tests passed and 1 live Gemini test was skipped, 44 generator/evaluation/chaos tests, 72 frontend unit tests, TypeScript, ESLint, the production build, 46 dashboard preview checks, and 104 local production-browser checks. The skipped test is the live Gemini smoke call. No live Gemini call was made. Those suites were rerun after production verification and passed again.

The hosted database moved from `0004_usage_permissions` to `0005_native_currency` after a local logical backup in `/Users/jeet/LedgerGuard-backups/20261225T073130Z`. Checksums for that backup were rechecked. Existing profile, workspace, dataset, record, allocation, review, and audit counts stayed unchanged at migration time. Existing records remained USD. A later read-only schema check reported `0005_native_currency`. Phase 1 still has 28 USD source records.

Local signed-in browser workflows were blocked because `localhost:3000` had no session and no authorized test mailbox was provided. Isolated PostgreSQL tests covered INR ingestion, eight-currency uploads, mixed-currency totals, and two-user denial.

Production commit `92b49dae6efd60a844e9ddc9fe25f07355e0764c` is the deployed application revision. Render deploy `dep-dcn23kl9fdbs73cjj9s0` is live on that commit. Vercel production deployment `dpl_38d4rRv13verVh6U3uXHRk9mxDHd` completed for the same GitHub commit. `GET /health` returned 200. `GET /health/ready` returned 200 with the database connected. Unsigned `/app` redirected to login. CORS still allows `https://ledgerguard-snowy.vercel.app`.

A signed-in production Safari session created workspace `SYNTHETIC Final Currency INR` (`cdfc7e11-19a8-4039-9e5a-ed817a8fe428`), uploaded INR files, and completed deterministic run `04e65f1b-4327-4859-a3d3-a5972226615d` with `model_call_limit = 0`. Exact, split, and batched cases authorized automatically. The ambiguous case stayed open. Supported partial review `9a561a95-7aca-4725-ad28-0b2131b7389b` authorized 400000 minor units and left confirmed outstanding `₹6,000.00`. After that approval the overview showed authorized settlement `₹35,00,04,000.00`. USD, JPY, and three-decimal uploads were rejected. The same session created workspace `SYNTHETIC Final Currency EUR` (`346bb903-134c-4c08-8117-29e01a9f755c`) and completed exact run `19ac9850-4a39-41d3-901c-bd53c4a7ae55` for `€1,250.50`. The default currency preference was changed, persisted, and restored to USD. Existing workspace currencies did not change. Phase 1 remained `$275.00` authorized, `$60.00` discrepancy, `$185.00` unresolved exposure, 28 source records, and 4 pending reviews. Phase 2 historical live evidence and the superseded review comment remained readable. Production Safari painted the header and sidebar, but the main content area stayed blank in screenshots, so production visual screenshots were not captured. Local `/dev/preview/settings` screenshots showed the eight-currency selector and `₹12,50,000.50` in both themes.

## Autonomous Batch 2 · 25 December 2026

Production commit under test for the approval correction: `1d9d2302d82d01909e333ad06d553951873f4632`. Frontend `https://ledgerguard-snowy.vercel.app`, Vercel deployment `dpl_3xSNRB3ukdrkG8H4jUAxvkKNat3x`. Backend `https://ledgerguard-api-6sp4.onrender.com`, Render deploy `dep-dcn0ftivcj2c73c4he00`. Hosted schema `0004_usage_permissions`. The Phase 1 workspace `57d8e9d0-0379-4a41-bc27-f4789e5b4a0d` stayed unchanged: 2 runs.

The dedicated workspace `SYNTHETIC Phase2 Live AI 2026-12-25` (`9d9a98ea-91ca-40f5-ac5d-2cd9ca47d2e9`) was used for production financial checks. An excessive approval of 5000 cents was rejected and left the review open. A supported approval of 4000 cents on invoice `r2-pp-invoice` succeeded. Bank, ledger, and invoice allocations were each 4000 cents with authorization source `human`. The review became `APPROVED`, outstanding became 6000 cents, and the stored integrity verdict remained `INSUFFICIENT_EVIDENCE`. That approval is not an integrity `PASS`. The human-authorization audit event used actor type `user`, and the actor id matched the reviewer. After the review became superseded, the production review screen showed the stored comment, decided time 25 Dec 2026, 06:20:29 UTC, and no decision form. A local PostgreSQL test confirms the superseded list API returns that comment and denies the other user.

Fresh reconciliation required the warning and the confirmation checkbox. The confirmed rerun `63fcbead-8533-4134-96d2-2f56fecf01ed` completed deterministic-only. The earlier human authorization stayed historical and was not copied onto the new run. The new current allocations were the automatic exact trio of 5000 cents.

Batch 2 live AI used 6 provider attempts. The first live tool-case run timed out twice and fell back to deterministic execution. The retry run `ede0d90f-e6ca-4c32-94ee-960ea1b0558b` completed investigator and verifier calls for the conflicting case on `gemini-3.6-flash`. The investigator requested no tool. The verifier verdict was `CONFLICTING_EVIDENCE`. The second case timed out and fell back. Financial dispositions matched the deterministic labels. Tokens for the retry were 1686 input and 643 output. This does not show an accuracy improvement. The investigation budget stayed at 45 seconds, the provider timeout at 20 seconds, and the retry deadline at 30 seconds. Batch 1 exhausted the 45-second investigation budget after one timeout and two successful calls. Timing was not changed.

Local checks in this pass: 171 backend tests passed and 1 live Gemini test was skipped, 44 generator/evaluation/chaos tests, 70 frontend unit tests, TypeScript, ESLint, the production build, 42 dashboard preview checks, and 104 local production-browser checks. The backend suite was rerun after the superseded-comment assertion and still passed. The local deterministic performance test measured reconcile time of 78.427 ms for 99 records and 619.873 ms for 999 records. Those are local figures, not hosted scalability.

Production authentication pages loaded. An invalid password login was rejected. A short signup password was rejected. A recovery request for a non-deliverable address showed the conditional inbox message. Google and GitHub buttons reached the provider sign-in pages. Consent, inbox confirmation, password reset, password change, and logout were not completed. The existing owner session remained signed in. No password was changed.

## Autonomous Batch 1 · 25 December 2026

Production commit under test: `55acec1c5dd4e2ad9ada85ed4c646fabe9a20c72`. Production frontend `https://ledgerguard-snowy.vercel.app`. Production backend `https://ledgerguard-api-6sp4.onrender.com`. The Phase 1 workspace `57d8e9d0-0379-4a41-bc27-f4789e5b4a0d` was left unchanged: 1 dataset and 2 runs.

A dedicated workspace `SYNTHETIC Phase2 Live AI 2026-12-25` (`9d9a98ea-91ca-40f5-ac5d-2cd9ca47d2e9`) was created for this batch. Expected outcomes were written before execution. The comparison used identical 19-row synthetic files on two datasets because a fresh run reuses the prior model-call limit.

Deterministic-only run `3cf0135d-eccd-4458-895c-8f29a257221a` completed with review in mode `DETERMINISTIC_ONLY`, 0 model calls, progress 19/19. Only the exact trio was authorized, for 5000 invoice cents. Five reviews stayed open. All 19 records were accounted for. Duplicate allocations: 0.

Live run `f86f4cac-d1c3-4236-9ec1-bc7964b9af8f` completed with review in mode `NORMAL`. Provider `gemini-3.6-flash`. Reserved calls 3, completed calls 2, input tokens 1628, output tokens 433, cost unavailable. The first investigator call timed out and was retried. The investigator and verifier then completed for the ambiguous case. The verifier verdict was `INSUFFICIENT_EVIDENCE`. No tool call was requested. Later cases recorded `budget_exhausted` after the investigation-time budget, not the 8-call cap. Financial results matched the deterministic safety outcome: one automatic settlement, five unresolved cases, no human authorization, all 19 records accounted for. This run does not show that AI improved accuracy.

Human review used dataset `f8734a1a-36c5-4347-ae37-8175fe461eeb` and run `c26aba44-e723-4921-8d39-af641db9c96a`. Production rejected a short comment, rejected conflicting evidence, left missing bank evidence unresolved, and recorded an investigation request without a new Gemini call. Those decisions remained after refresh. Audit events named the person as actor. An unsupported over-allocation approval was rejected by the integrity gate. A supported approval could not be completed on the deployed review form because that form sent candidate record ids as invoice ids. Fresh-reconciliation confirmation was therefore not exercised on production. Isolated local PostgreSQL tests covered approval, duplicate 409, integrity rejection, superseded read-only reviews, and fresh-run confirmation.

The deployed Resilience Lab reported that chaos experiments are not enabled. Ordinary reconciliations were unchanged. Local resilience tests passed 11 checks. The local chaos suite completed all 18 fake-provider scenarios with wrongful auto-resolutions 0, integrity violations 0, unaccounted records 0, and duplicate ids 0. Those faults were simulated.

Those Batch 1 source corrections were later committed and deployed as `1d9d2302d82d01909e333ad06d553951873f4632`. The Batch 1 production observations above describe the earlier deployed revision `55acec1c5dd4e2ad9ada85ed4c646fabe9a20c72`.

## Phase 1A approval and fresh-reconciliation confirmation

Every new completed reconciliation is a fresh run. Previous human authorizations stay on their historical runs and are not copied forward. Legitimate reruns remain allowed. If a dataset already has human-authorized decisions, `GET /datasets/{dataset_id}/run-notice` requires confirmation and `POST /datasets/{dataset_id}/runs` returns 409 unless `confirm_fresh_reconciliation` is true. The backend re-checks this under the dataset lock. The run detail screen fetches that notice and asks for an explicit confirmation before queueing another run.

Local checks: 171 backend tests passed and 1 live Gemini test was skipped, generator/evaluation/chaos passed 44 tests, 68 frontend unit tests, TypeScript, ESLint, the production build, 42 Chromium and WebKit dashboard preview checks, and 104 Chromium and WebKit production browser checks. No schema migration was added. This pass did not call Gemini, sign in to production, rewrite historical production rows, or change hosting.

## Review lifecycle safety

Only reviews on the latest completed run of a dataset can be decided. Earlier reviews stay stored and readable. The review queue defaults to current open reviews, matching the overview pending count, and a Superseded filter lists earlier read-only reviews. A direct decision on a superseded review returns 409. Queued, failed, and cancelled later runs do not disable the current reviews. Completing a later run supersedes earlier actionable reviews without rewriting their status. Dataset locking serializes review decisions with run completion.

A later run still re-reads the immutable source rows and does not copy a previous human authorization onto the new run. The earlier human decision remains on the historical run. A dataset with human-authorized decisions requires an explicit fresh-reconciliation confirmation before another run is queued.

Local checks: 171 backend tests passed and 1 live Gemini test was skipped, generator/evaluation/chaos passed 44 tests, 68 frontend unit tests, TypeScript, ESLint, the production build, 42 Chromium and WebKit dashboard preview checks, and 104 Chromium and WebKit production browser checks. These corrections were later committed and deployed as production commit `55acec1c5dd4e2ad9ada85ed4c646fabe9a20c72`. That earlier pass did not call Gemini, sign in to production, rewrite historical production rows, or change hosting.

## Phase 1A final financial reporting audit

Current workspace balances now use the latest completed run of each dataset. Repeating a dataset no longer doubles discrepancy, unresolved exposure, authorized allocation, unmatched records, automatic authorizations, or current pending reviews. Independent datasets are added. The same record id in two datasets is counted as two source rows. Failed, cancelled, and in-progress runs do not replace a completed run. Historical stored discrepancy stays distinct from the derived observed difference. Confirmed outstanding of zero is labeled when unresolved cases remain. Unresolved exposure is labeled as not a confirmed loss.

Local checks: 168 backend tests passed and 1 live Gemini test was skipped, generator/evaluation/chaos passed 44 tests, 68 frontend unit tests, TypeScript, ESLint, the production build, and 42 Chromium and WebKit dashboard preview checks. The Phase 1 isolated PostgreSQL run still authorized 27500 cents, stored the 6000-cent observed shortfall, reported 2200 cents of missing bank evidence, 18500 cents of unresolved exposure, four escalated reviews, and zero model calls. The v1 deterministic grade stayed 22/25 scenario accuracy, 0 wrongful automatic resolutions, and 1/2 discrepancy detection. These corrections were later committed and deployed as production commit `55acec1c5dd4e2ad9ada85ed4c646fabe9a20c72`. That earlier pass did not call Gemini, sign in to production, rewrite historical production rows, or change hosting.

## Phase 1A financial correctness and review safety

The Phase 1 reporting and review-safety corrections from that pass were later committed and deployed as production commit `55acec1c5dd4e2ad9ada85ed4c646fabe9a20c72`.

The Phase 1 synthetic dataset is in `eval/datasets/phase1`. Expected financial outcomes were written before the matcher was run. A local isolated PostgreSQL run of that dataset with `model_call_limit = 0` authorized the four automatic settlements totaling 27500 cents, stored the 6000-cent observed shortfall, reported the missing 2200-cent bank evidence as unresolved exposure, opened a `missing_bank` review, recorded `model_skipped`, and made zero provider calls. An omitted review action returned 422. An approval that failed the integrity gate stayed open.

Local checks: 164 backend tests passed and 1 live Gemini test was skipped, generator/evaluation/chaos passed 44 tests, 67 frontend unit tests, TypeScript, ESLint, the production build, and 42 Chromium and WebKit dashboard preview checks. The v1 deterministic grade stayed 22/25 scenario accuracy, 0 wrongful automatic resolutions, and 1/2 discrepancy detection because that metric still requires full scenario correctness. This pass did not call Gemini, sign in to production, rewrite historical production rows, or change hosting.

## Outstanding card and dashboard navigation

The light Outstanding / Discrepancies card now uses a metallic silver gradient with graphite figures and a silver Review queue control. Dark mode keeps the charcoal and teal-green card. Sidebar navigation marks the destination on click, keeps the workspace shell mounted, and skips the entrance animation after the first paint. Workspace reads are cached in memory by resource key and revalidated on each visit. Jeet Varaiya approved the dashboard appearance and navigation changes.

Local checks: 67 frontend unit tests, TypeScript, ESLint, the production build, 42 Chromium and WebKit dashboard preview checks, and 104 Chromium and WebKit production browser checks passed. The dashboard suite confirmed the light silver card, the unchanged dark card, immediate sidebar selection, theme persistence, and readable unselected New reconciliation contrast in the light mobile drawer. Preview navigation timings used fixture data on `/dev/preview`. A signed-in production dashboard session was not measured. The production suite passed the WebKit landing phone-navigation check. Isolated WebKit repeats earlier landed at 72 px and then settled at 78 px; Chromium stayed at 72 px. The public landing page was not changed. This verification pass did not sign in. Hosted production checks follow the Vercel deployment of this commit.

## Premium Silver light mode

The authenticated dashboard light mode now uses a deeper Premium Silver canvas: metallic silver at the top, platinum `#F4F5F7` towards the bottom, frosted silver card surfaces, and a silver selected navigation treatment. Dark mode was left on the approved charcoal wash, including the mint selected navigation. The two-state theme switch is unchanged. This appearance was approved with the later Outstanding card and navigation work.

Local checks: 67 frontend unit tests, TypeScript, ESLint, the production build, 36 Chromium and WebKit dashboard preview checks, and 104 Chromium and WebKit production browser checks passed. One WebKit landing phone-navigation check missed the header offset once and passed on rerun. Before-and-after screenshots of all ten preview routes at 1440 px and 390 px showed no dark-mode pixel change. Preview inspection used fixture data on `/dev/preview`. The public landing page and sign-in screen stayed on their existing light appearance. This pass did not sign in, deploy, or change the hosted site.

## Dark wash and two-state theme switch

The authenticated dashboard restores the original dark-mode ambient gradients from the workspace CSS immediately before `56e02c6`. Light mode later moved from the neutral `#F6F7F7` canvas to the approved Premium Silver canvas. The theme switch now toggles only light and dark, stores `ledgerguard-theme`, and resolves a previously stored system preference to an explicit light or dark value. This correction was approved with the later dashboard appearance work.

Local checks: 67 frontend unit tests, TypeScript, ESLint, the production build, 36 Chromium and WebKit dashboard preview checks, and 104 Chromium and WebKit production browser checks passed. The dashboard suite confirmed the dark wash, the neutral light canvas, one-click light/dark switching, theme persistence, and resolution of a stored system preference. Preview inspection used fixture data on `/dev/preview`. A stored dark preference still left the local landing page and sign-in screen light. This pass did not sign in, deploy, or change the hosted site.

## Production redirect and favicon investigation

Live unsigned checks against https://ledgerguard-snowy.vercel.app found that `/app`, `/account`, `/auth/callback`, `/auth/confirm` and `/auth/session` stayed on the production origin. Google and GitHub sign-in starts from the production login page requested `https://ledgerguard-snowy.vercel.app/auth/callback`. The production pages declared `/ledgerguard-mono-v2.png`, and the served PNG, ICO, SVG and Apple icon matched the approved charcoal shield files. Chromium and WebKit both completed those live unsigned checks. Those checks did not complete provider consent, open a mailbox, or sign in. The dashboard appearance correction does not change authentication redirects or icon files.

Local checks: 67 frontend unit tests, TypeScript, ESLint, the production build, 104 Chromium and WebKit production browser checks, and 34 dashboard preview checks passed. The production suite now asserts that protected-route, callback, confirmation and session redirects keep the request origin, that OAuth `redirect_to` uses the current page origin, and that the approved icon hashes are served. Localhost remains the Playwright origin. Jeet Varaiya later completed a manual Safari check on the production website and reported that authentication, redirects and the favicon worked correctly. Provider consent, inbox delivery and a second-user isolation check remain separate from that Safari pass.

## Dashboard appearance correction

The authenticated workspace now uses a neutral off-white canvas in light mode and a neutral dark canvas in dark mode. The mint and light-blue radial wash was removed from the workspace background. The existing theme switch was restored in the dashboard header. The public landing page, authentication screens and first-workspace setup were left unchanged.

Local checks: 67 frontend unit tests, TypeScript, ESLint, the production build, 34 Chromium and WebKit dashboard preview checks, and 102 Chromium and WebKit production browser checks passed. The dashboard suite visited Overview, New reconciliation, Reconciliations, run details, Review queue, AI agents, Resilience Lab, Benchmarks, Audit logs and Settings. It confirmed light and dark persistence through `ledgerguard-theme`, the restored theme switch, the neutral light canvas, and readable dark dropdown selection. The production suite confirmed that a stored dark preference still leaves the landing page and authentication screens light. Preview inspection used fixture data on `/dev/preview`. This pass did not sign in, deploy, or change the hosted site.

## Free hosting adaptation

Combined API and worker startup, graceful lifespan shutdown, duplicate claim rejection, checkpoint resume after an expired lease, API health during processing, idle backoff, and simulated Gemini rate-limit handling passed on isolated PostgreSQL. `RECORDS_PER_DATASET=1000` is read from the environment. Upload admission and sample creation both reject a dataset larger than that limit. The backend suite passed 158 tests with the live Gemini test skipped. Combined worker checks are included in that suite. Generator, evaluation, and chaos passed 44 tests. The frontend passed 67 unit tests, TypeScript, ESLint, the production build, 102 Chromium and WebKit production browser checks, and 30 dashboard preview checks. One WebKit phone-navigation check missed the header offset once and passed on rerun. A Docker run limited to 512 MB and 0.1 CPU completed a 999-record synthetic reconciliation with no OOM event. Those figures are local measurements, not hosted performance and not live Gemini results. The hosted Supabase database was not modified. No live Gemini request was made.

## Usage-limit permission correction

`0004_usage_permissions` is applied to the hosted Supabase database. Isolated PostgreSQL checks covered the revoke, downgrade restore, and continued backend counter writes. After the hosted upgrade, `service_role` has no remaining table privileges on `usage_limits`, and existing application counts stayed unchanged.

## Safari session and routing follow-up

This update supersedes earlier local account and consent notes. The owner completed Google consent in Safari. A temporary local diagnostic, since removed, checked two loads. Supabase verified the user and OAuth method, Google was linked, and the backend accepted the JWT for both /me and /workspaces (200). The profile ID matched the verified subject. The workspace list was empty. The OAuth method alone does not identify the last provider. Safari later stayed on /app and followed /account to /app/settings. No live workspace was created.

The production build passed. 65 frontend unit tests, 98 Chromium/WebKit browser tests, 14 dashboard preview tests and 52 selected local backend tests passed. A separate disposable loopback fixture passed in both browsers for first workspace creation, profile save, second workspace selection and reload, password change, logout, protected-route denial and re-login. Simulated PKCE callbacks preserved Reviews for GitHub and fell back to /app for an external Google return target. The mock does not establish financial API connectivity. Recovery request and reset tests used simulated responses.

Live Safari logout and subsequent denial, long-lived token refresh, two-account isolation, GitHub consent, inbox delivery, live password reset and production redirects remain open. No production changes. See the [page audit and design proposal](frontend-design-proposal.md).

## Earlier audit record

This is the tracker for LedgerGuard. Update it in the same change as the feature it describes.

Statuses:

- Not implemented
- Implemented
- Automated tests passed
- Real end-to-end verified
- Pending manual verification
- Blocked
- Failed

A mocked test is not real end-to-end verification. Unit tests, integration tests, mocked browser tests, and live provider checks stay in separate columns.

| Feature | Implementation | Unit | Integration | Browser | Real end-to-end | Known bugs | Pending manual verification | Severity | Production requirement |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Public site and theme | Implemented | Automated tests passed | Not implemented | Automated tests passed for navigation | Pending manual verification | None | Final visual pass | Low | Deployed origin |
| Health and readiness | Implemented | Automated tests passed | Database readiness was checked earlier against the hosted database | Not a browser feature | Real end-to-end verified for `GET /health/ready` during the database phase | None | Repeat after deployment | High | Production database URL |
| Profile and workspace schema | Implemented | Automated tests passed | Migration applied to the hosted database | Not a browser feature | Real end-to-end verified for migration presence, not for live writes | Pooler role bypasses RLS | None for the schema | High | Less privileged database role later |
| Account API ownership | Implemented | Automated tests passed with an in-memory store and an offline profile flush | Live database writes are not part of the suite | Unauthenticated `GET /me` returns 401 | One live `GET /me` was accepted and returned profile missing. The following profile insert was rolled back | Profile and workspace rows were not left behind | Two isolated confirmed users must be unable to read each other's workspace | High | Same ownership checks |
| Email and password signup | Implemented | Automated tests passed for validation | Not run against Supabase from the suite | Mocked browser tests passed for validation, mismatch, loading, and duplicate signup | Real end-to-end verified only for the first signup and the first Brevo message | None after the duplicate-signup copy fix | A new isolated signup after this fix | High | Confirmation template must use `token_hash` |
| Email confirmation link | Implemented | Automated tests passed for link codes | Invalid and consumed redirects are browser-tested locally | Mocked and local browser tests passed | Real end-to-end verified that a phone open cannot reach localhost and the same link then fails | The default Supabase template is single-use and tied to the requesting browser | Open a new link in the same browser; then switch the template and open one from another device | High | `token_hash` template and the deployed redirect URLs |
| Resend confirmation | Implemented | Automated tests passed for rate-limit copy | Not run against Brevo | Mocked browser test passed for the rate-limit failure | Pending manual verification | None in the mocked failure path | Resend for the existing unconfirmed-or-confirmed account and confirm a new message arrives only when Supabase accepts it | High | Same template and SMTP |
| Email and password sign-in | Implemented | Automated tests passed for unconfirmed and invalid-credential copy, and for reading a session cookie on the server | Not run as a successful login from the suite | Chromium and WebKit store the session cookie and still reject a fake token | Real Safari sign-in reached `/account`, showed the registered email, and stayed there after refresh | Backend profile and workspace calls were not completed | Logout after that session, then a denied visit to `/account` | High | Cookies on the production origin |
| Password visibility | Implemented | Not a logic test | Not applicable | Automated tests passed for show, hide, and retained value | Pending manual verification | None | Keyboard check on each password form during the final pass | Low | None |
| Forgot and reset password | Implemented | Automated tests passed for recovery failure copy | Not run against Brevo | Mocked browser test passed for a failed recovery request | Pending manual verification | None proven | Request a reset, open the new link in this browser, and set a 12 character password | High | Recovery template must use `token_hash` |
| Change password | Implemented | Validation unit tests passed | Not run | Not covered. It requires a signed-in session | Pending manual verification | None proven | Change password from `/account` with the current password | High | Recent sign-in required by Supabase |
| Google OAuth | Implemented | Not applicable | Not run | Mocked browser test checks that Google authorization starts and consent is not completed | Pending manual verification | None proven | Test-user consent and a cancelled consent, on localhost and production | High | Production redirect URL |
| GitHub OAuth | Implemented | Not applicable | Not run | Same start path as Google, not separately asserted | Pending manual verification | None proven | Consent and a cancelled consent, on localhost and production | High | Production redirect URL |
| Logout and session refresh | Implemented | Not covered | Not run | Unsigned `/account` redirects to login | Refresh kept `/account` in the real Safari session. Logout was visible and was not completed | Logout-then-deny is still open | Log out, then confirm `/account` returns to login | High | Cookie lifetime on the deployed site |
| Backend token checks | Implemented | Automated tests passed for RSA and ES256 tokens, HS256 rejection, and a JWKS outage | The unit suite does not call the live JWKS | Not a browser feature | One live session token was accepted. `GET /me` returned profile missing, not 401 | Profile save, workspace access, and a second user are not verified | Repeat profile and workspace calls, then isolation between two users | High | Production issuer |
| Deterministic reconciliation | Implemented in memory | Automated tests passed for hand-built cases, the harness adapter, and the committed v1 safety checks | Local synthetic grades only. No database and no model | Not a browser feature | Not a real bank result | Partial payments and amount gaps are escalated together | Do not treat synthetic scores as real-world accuracy | High | Matcher stays independent of the API until a later phase |
| Multi-agent investigation | Implemented in memory | Automated tests passed with a fake provider, including rejection, budgets, injection, and both adapters | The live smoke test passed once. A 10-record synthetic comparison used 6 more Gemini calls. v1 was not sent to the model | Not a browser feature | Smoke test passed on gemini-3.5-flash. The short comparison matched the deterministic scores and did not auto-resolve an AI proposal | A later live check did call get_record. A shortfall stays unresolved without explicit evidence | Do not treat the 10-record live grade as real-world accuracy. Cost is unavailable | High | Final authorization goes through the integrity gate |
| Financial integrity gate | Implemented in memory | Automated tests passed for exact matches, explicit partials, silent shortfalls, false agreement, conflicts, and the 13-record fixture | v1 stayed at 22/25 with 0 denials. The fake fixture rose from 2/4 to 3/4. The live fixture stayed 2/4 | Not a browser feature | One live get_record cycle succeeded. The live fixture run hit a rate limit and did not authorize a new settlement | The partial marker now also rejects negation, a different invoice token, historical wording, and a paid-in-full contradiction. Periods and conversion are not checked | Do not treat synthetic authorization as a bank posting. Cost is unavailable | High | No financial table or review API yet |
| Resilience and chaos lab | Implemented in process | Fake-provider tests passed for retry, circuit, failover, checkpoints, and the chaos suite | v1 stayed 22/25 with wrongful 0 under the fault scenarios. The 13-record suite stayed 2/4 | Not a browser feature | One live Gemini ping through the wrapper returned INSUFFICIENT_EVIDENCE after a local timeout. 40 input tokens, 13 output tokens, 5634.2 ms | The secondary provider key is unset, so live independent failover was not run. The circuit breaker is process-local | Fake failover is not live failover. The ping is not an accuracy benchmark. Cost is unavailable | High | No distributed worker or frontend Chaos Lab |
| Synthetic dataset generator | Implemented | Automated tests passed for every scenario, determinism, difficulty, integrity, and the CLI | Generation and validation run on local files only | Not a browser feature | Not a reconciliation result | None | Do not treat the sample as a bank format or as accuracy | Medium | Generator stays independent of the API |
| Persistent financial workflow | Implemented | Automated tests passed for ingestion, cents, and the Gemini 404 classification | Local PostgreSQL 16 tests passed for migrations, two-user isolation, job claims, stale workers, budget reservation, process kill, checkpoint resume, review races, RLS, and append-only audit | The workspace screens call these routes. Playwright did not submit a financial action | Not a live Supabase Auth workflow. The hosted schema was upgraded to `0002_financial_workflow` and the 15 tables were present | None found in the local suite | Do not treat the mocked token as production authentication. Do not treat the local timings as hosted performance | High | Signed-in browser verification is Phase 14 |
| Workspace website | Implemented. Landing hero, reconciliation engine, workflow, financial integrity, resilience, benchmark, and closing sections and the footer redesigned | Frontend unit tests cover cent formatting, the review comment length, every hero dashboard figure, and the three reconciliation engine cases (records, scenario labels, rules, outcomes) against `eval/datasets/v1/inputs`, `labels.json`, and `docs/matching.md`, and the workflow stage claims (order, limits, row hash, no model client in the matcher or the gate, the verifier rule) against the backend source, and the integrity cases (reason codes in `policy.py`, check order, rows against `eval/datasets/v1/inputs`, the record shown on each case, and the column render anchors), and the resilience scenarios (event names, router order and limits, chaos runner configuration and recorded mode, recorded figures against `docs/chaos-lab.md`, and the terraces render anchors), and the benchmark cases (order and exact-match scores against `eval/baselines/v1-exact`, the deterministic result and its three misses against `docs/matching.md`, figures against the recorded run, and the blade anchors), and the closing row against `docs/integrity.md` and the recorded run. `frontend/scripts/integrity/check_landing_cases.py` ran the real matcher and integrity gate on the four integrity cases and matched every verdict and reason code | Not a database test | Playwright covers the landing heading, the fixed light appearance with a stored dark preference, the theme switcher on `/login`, the resilience scenario control, the resilience terraces heading, scenario group, recorded mode, illustrative label and replay controls, the benchmark scorer switch, captions and figures, the closing heading, recorded row, actions and footer links, the reconciliation engine heading, replay label, case controls, and screen-reader summaries, the workflow heading, stage list, illustrative-route label, and route controls, the integrity heading, check list, illustrative-case labels, case controls, closing statement, and the pause, resume, and replay controls, viewport overflow, the unsigned `/app` redirect, and a production 404 for `/dev/preview`. The landing tests passed on Chromium in the cloud workspace. WebKit was not installed there. The auth tests and the `/app` redirect failed there because no Supabase configuration was present; they failed the same way on the unchanged previous commit | The new hero and the reconciliation engine section were inspected in the browser at 1440, 1280, 1024, 768, and 390 pixels, including the load sequence, the sticky scroll transition, the pointer light reveal, the scroll-driven engine replay and its scroll-linked entrance and exit in both scroll directions, the timed replay on narrow screens, the workflow routes on a timer (wide) and following the scroll (narrow) with their entrance and exit, and reduced motion. The integrity verification column was inspected at the same widths and at 320, 375 and 430 pixels with all four cases, including pause, replay, reduced motion, and a check that no block moves while the cases play. The hero-to-engine, engine-to-workflow, and workflow-to-integrity transitions were sampled every eighth of a screen in both scroll directions at 1440, 1280, 1024, 768, and 390 pixels, and no sampled screen between the sections was empty. That inspection did not sign in | The hero follows a screen recording of a third-party design concept that the owner supplied; only the hero, navigation, reconciliation engine, workflow, financial integrity, resilience, benchmark, and closing sections and the footer were redesigned | Do not treat the landing simulation, the hero dashboard, or `/dev/preview` as a completed reconciliation | High | Local two-engine checks passed on 23 December 2026. Signed-in execution streaming, upload, review and chaos remain open |
| Evaluation harness | Implemented | Automated tests passed, including hand-calculated metric fixtures, the committed v1 sample, the CLI, and the deterministic adapter | Grades local prediction files only | Not a browser feature | Reference adapters and the deterministic adapter were run on synthetic files. That is not a product accuracy result | None | Do not treat the exact-match baseline as the only matcher, and do not treat synthetic scores as real-world accuracy | Medium | Harness stays independent of the API and of model providers |

## Public landing audit · 23 December 2026

The [audit report](landing-audit.md) covers the exported redesign and local revisions on 921af62. With Node 24, the production build, ESLint, TypeScript and all 63 frontend unit tests passed. Playwright passed 66/66 tests across Chromium and WebKit. Both engines exercised widths of 320, 375, 390, 430, 768, 1024, 1280 and 1440 px. The new checks cover the menu bounds, Escape and anchor position, radio keyboard controls, reduced motion and phone replay selection. The small-phone test passed five more times on WebKit after switching to direct fragment navigation.

The local frontend configuration was present. The earlier cloud configuration failures did not recur. The first local run failed the recovery and unsigned profile test once per browser because the API was absent on 127.0.0.1 port 8000. Starting the existing FastAPI server restored the expected 401 without changing the test. Provider responses in the browser suite are mocked. Live inbox, OAuth consent, hosted user isolation, signed-in financial actions and production redirects remain open.

The synthetic v1 deterministic rerun returned 22/25 scenarios correct and 0/25 wrongful automatic resolutions. The integrity reproduction script matched four expected verdicts and reasons. No live model benchmark was run.

## Foundational session check

The frontend session portion was observed in Safari. Backend profile, workspace, isolation, and logout are **not verified**.

The existing account was not changed. No profile or workspace row was left behind. Email confirmation stays required. Mocked Playwright sessions are not this check.

| Check | Status |
| --- | --- |
| Real email and password sign-in | Observed in Safari. The registered email was displayed on `/account` |
| Redirect to `/account` after that sign-in | Observed |
| Session still present after refresh | Observed. Refresh kept `/account` |
| Authenticated `GET /me` | The token was accepted and the response was profile missing. A completed profile read is not verified |
| Access-token verification for that caller | Observed once, after the API process could fetch the project JWKS. Signature, issuer, audience, and expiry stayed in place. HS256 is still rejected |
| Profile create and read for that caller | Not verified. The insert hit an ORM foreign-key error and was rolled back. An offline flush test now covers that error |
| Workspace create and read for that caller | Not verified |
| Two users cannot read each other's workspace | Not verified |
| Logout, then `/account` denies access | Not verified. The logout button was visible. Unsigned `/account` still redirects to `/login` |

The red "Sign in is required." text is the frontend copy for HTTP 401. It is not an empty workspace result. A failed account load no longer also says that there are no workspaces. If the signing keys cannot be fetched, the API returns 503 and the page says sign-in could not be verified.

Password sign-in posts the session to `/auth/session`, and that route sets the cookie on its redirect after Supabase accepts the session. Chromium and WebKit both keep that browser cookie on `http://localhost:3000` with `Secure` off, `SameSite=Lax`, `Path=/`, and `HttpOnly` off. A fake token is still refused.

## How to run the checks

From `backend/`, with `backend/.venv`: `python -m pytest`.

On 10 December 2026 that command passed 129 tests and skipped 1. The skip is the live Gemini test. The same environment then passed `backend/.venv/bin/python -m pytest eval/generator eval/harness eval/chaos` with 44 tests. The financial PostgreSQL tests start a temporary local cluster. They do not use the hosted database and they do not call Gemini.

The local timing run, with `model_call_limit` 0, measured 99-record ingest 38.052 ms, run creation 3.731 ms, claim 2.707 ms, reconcile 54.322 ms, and summary 6.525 ms. The 999-record times were ingest 122.114 ms, run creation 2.487 ms, claim 1.271 ms, reconcile 489.309 ms, and summary 8.398 ms. Resume of the six-row demonstration after a simulated interrupt took 14.325 ms. These are one local run each. They exclude model latency.

From the repository root, with that same virtual environment: `backend/.venv/bin/python -m pytest eval/generator` and `backend/.venv/bin/python -m pytest eval/harness`. Generator and harness tests use temporary directories and do not call Supabase, Postgres, or Gemini. The committed sample is checked with `backend/.venv/bin/python -m eval.generator validate --dataset eval/datasets/v1`. A reference grade is `backend/.venv/bin/python -m eval.harness run --dataset eval/datasets/v1 --adapter exact --output /tmp/ledgerguard-exact`.

The worker is `cd backend && .venv/bin/python -m app.workers --once`. Leave `LEDGERGUARD_LIVE_GEMINI` unset.

From `frontend/`, with Node.js 24: `npm test`, `npm run lint`, `npm run typecheck`, `npm run build`, and `npm run test:e2e`. Install the browsers once with `npx playwright install chromium webkit`.

Start FastAPI with `cd backend && .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000` for the unsigned profile test. Playwright reuses `http://localhost:3000` when that server is already running. Failure screenshots go to `frontend/test-results/`, which is gitignored. Traces and video are off so cookies and tokens are not written into a trace. The tests use the fake password `correct-horse-1` and never the real account password.

## What automation must not do

Do not sign in as the existing test account, send it a reset, confirm it by hand, or delete it. Do not print passwords, access tokens, refresh tokens, verification links, or cookie values. A mocked Supabase response is not evidence that Brevo, Google, or GitHub worked.

## Approved mobile preview and replay follow-up · 23 December 2026

Production build, lint, typecheck and 63 unit tests passed. The updated Playwright suite passed 70/70 across Chromium and WebKit, including the two synthetic preview outcomes and replay pause, resume, result and restart. Three additional WebKit replay runs passed after correcting the visibility trigger for manual selections. The automatic case waits for the diagram. A chosen case runs while the section is visible. Existing reduced-motion and eight-width checks passed. No physical iPhone, live provider or production verification was added.

## Interactive evidence workflow · 23 December 2026

The production build, TypeScript, ESLint and all 63 unit tests passed. Chromium and WebKit passed 74/74 Playwright tests. New checks cover the fast route, the illustrative verifier agreement, the integrity rejection, keyboard step selection, reduced motion at 320 px, restart, pause and playback to the gate. Chrome screenshots covered 320, 390, 900 and 1440 px. The local integrity script reproduced all four verdicts, including unbalanced_sources for the proposed full settlement of INV-64208. No live AI or production authentication check was performed.

## Decision panels, resilience and benchmark comparison · 23 December 2026

Production build, lint, typecheck, 63 unit tests and 78 Chromium/WebKit tests passed. New regressions verify selecting a recovery event and resuming, all 25 case controls, the 22 and 4 correct cases, selection across scorers and access to an escalated miss at 320 px. The suite covers eight widths and reduced motion. Chrome snapshots covered 320, 390, 900 and 1440 px. The local integrity checker reproduced all four expected outcomes. The demonstrations use synthetic cases and recorded fake-provider results. Physical devices, production authentication and live model behavior remain outside these checks.

## Public landing redesign, 23 December 2026

Lint, TypeScript, 63 unit tests, the production build and 80 Playwright checks across Chromium and WebKit passed. The browser suite includes carrying the hero selection into the replay and returning from the footer. Layout checks at 320, 375, 390, 430, 768, 970, 1024, 1280 and 1440 CSS pixels found no horizontal overflow in either engine. These local checks did not verify live authentication, Gemini, signed-in financial actions or deployment.

## Dashboard redesign, 23 December 2026

Lint, TypeScript, the production build, 64 frontend unit tests and 80 production Playwright regression checks passed. The separate development dashboard suite passed all 12 Chromium and WebKit tests. It visited ten fixture routes at 320, 390, 768 and 1440 CSS pixels, checked for horizontal document overflow and browser errors, and exercised sidebar controls, mobile navigation, theme switching, run filtering, tabs, keyboard record selection, integrity details, review filters, allocation input, audit metadata, search, sample creation and experiment preview guards. Consistent UTC formatting resolved the WebKit hydration failures.

The sample actions do not write data. Live account updates, workspace switching and isolation, file ingestion, queueing and cancellation, real review submissions, chaos runs, live providers and deployment remain unverified in this pass. Settings preview covers appearance only. Production access checks remain in place.

## Interactive overview follow-up

14 development Playwright tests passed across Chromium and WebKit including decision selection and compact title on scroll. 64 frontend unit tests and 46 backend ingestion, PostgreSQL workflow, integrity and matcher tests passed. The API preflight for localhost port 3088 initially failed and passed with a process-local CORS allowlist. This does not verify a signed-in session or a live financial action.

## Landing motion follow-up

Production build, lint, type checking, 64 unit tests and 82 Chromium and WebKit checks passed. The new checks cover light section text contrast direction and entrance animation triggers through the footer. Signed-in financial actions remain open.

## Reversible landing motion and sign-in

82 production Chromium and WebKit tests, 64 unit tests, lint, type checks and build passed. Browser checks cover scroll re-entry, reduced motion, light sign-in at phone width and provider mark visibility. Mobile WebKit headings settled at the viewport edge after separating the entrance and exit thresholds. Live provider consent and signed-in finance remain unverified.

## Shared authentication layout

The production build and 64 unit tests passed. 82 existing Playwright checks passed. Both new resize checks passed on rerun with mocked recovery in Chromium and WebKit, covering 320, 390, 900, 1280 and 1470 px, a stored dark preference and mismatched reset passwords. No live reset email or password update was tested.

## Frosted authentication surfaces

Production build and 30 Chromium and WebKit authentication tests passed. Desktop and phone previews used blank fields and simulated recovery. No live password change or OAuth consent was tested.

## Closing replay link

Eight focused Chromium and WebKit tests passed after adjusting the scroll target. Checked visible playback controls at 390, 1280 and 1470 px. The production build, lint, type checks and 64 unit tests passed.

## Authentication audit after manual sign-in reports

See [the feature matrix and external checklist](authentication-audit.md). The final production build, lint, typecheck, 65 frontend unit and SDK tests, 52 selected backend tests and 98 Chromium/WebKit tests passed. A stale production server initially served mismatched build assets. A fresh server running the current build passed the full suite.

Separate temporary loopback tests used a copied frontend with only fixture settings, a simulated auth server and simulated API. Chromium and WebKit exercised login, profile initialization and save, workspace creation, reload, password change, logout, protected route denial, old-password rejection and subsequent login. The WebKit retry exposed duplicate development profile initialization. Both browsers passed without an artificial login delay after the fix. The standalone fixture is outside the repository. Backend JWT and PostgreSQL isolation tests used separate local fixtures.

Live Supabase settings returned HTTP 200 with signup and confirmation enabled. Both hosted OAuth starts returned HTTP 302 to the expected provider with the expected hosted callback. Local unsigned GET /me and /workspaces returned HTTP 401. No real mailbox, provider consent, live password change or production redirect was verified. Standard Safari was opened at localhost:3000 for manual testing.

### Post-login presentation follow-up

65 frontend unit checks and 14 dashboard preview checks passed, including mobile navigation and compact Overview. The isolated browser fixture passed workspace creation, selection, reload and sign-out in Chromium and WebKit. Desktop and mobile setup screenshots were inspected. This pass did not use live OAuth or financial records and did not measure frame times.

### Signup, Overview and guided demo

65 unit and 14 dashboard preview tests passed. The production browser run passed 98 of 100, with two failures due to the stopped local backend. After starting it and rebuilding, all 44 auth cases passed, including both failed checks. All 56 product cases passed in the first run. Isolated Chromium and WebKit fixtures verified signup with an existing session, confirmation feedback, default and legacy Google redirects, GitHub return links and light setup with a saved dark preference. No live provider consent, real inbox, Safari browser chrome or hardware performance measurement in this pass.

### Navigation and sample runs

The production build, 65 unit checks and 14 dashboard preview tests passed. The signed-in local app used the authenticated sample endpoint and the local worker for two synthetic datasets. The workspace summary returned 105 records, 34 automatic authorizations and one pending review. No live model or human approval was used. This verifies sample creation and reconciliation independently of manual file upload.

Dashboard layout follow-up — production build, type check and 16 Chromium/WebKit tests passed, including ring geometry and navigation background checks. The authenticated workspace API confirmed two new empty workspaces alongside the existing one.

Gradient and decision chart revision — 16 dashboard checks passed in Chromium and WebKit. Inspected light and dark preview screenshots at 1220 px.

Decision card update — 16 dashboard checks passed. Inspected the 34-to-1 sample in isolated WebKit at 1220 and 375 px after adjusting label wrapping and gradients.

Rounded decision chart — four focused Chromium and WebKit tests passed. Checked 34 automatic and one pending using isolated preview data.

Open decision arc and header cleanup — 65 unit tests and all 16 dashboard tests passed on the final run. An earlier WebKit mobile run reported a transient fetch error. Verified desktop and phone layouts with synthetic counts. Production build passed.

Dashboard palette and heading spacing — type check, production build and 16 dashboard browser tests passed. Inspected the dark WebKit preview at 1218 px.

Toolbar spacing — all 18 dashboard checks passed, including navigation from Agents to Overview and action clearance at 1218, 1024 and 390 px in Chromium and WebKit.

Reload regression — isolated Chromium and WebKit sessions passed a 1.5-second delayed workspace lookup on reload without showing setup. First-workspace creation, the production build and 65 unit tests passed.

### Dashboard loading and site regression pass

65 frontend units, 100 production browser cases, 18 dashboard preview checks and 129 local backend tests passed. The backend suite excluded the live Gemini module. Lint, type checking and production build passed. The dashboard suite ran again after the scroll adjustment. Separate isolated Chromium and WebKit accounts exercised a delayed workspace reload and audit fetch, skeleton visibility, onboarding, switching, reload, logout and protected-route denial. Confirmation and OAuth callbacks were simulated. No real inbox delivery, provider consent, production deployment, live financial changes or measured speedup claimed.

### Dashboard dropdown regression

22 Playwright preview checks passed across Chromium and WebKit, including dropdown placement at 320 and 1280 pixels for run status, audit actor, fault scenario and the account menu on New reconciliation. The separate auth suite passed 44 cases with simulated provider responses. Live authorization redirects reached the expected Google and GitHub destinations. Fresh consent, email receipt, a live password reset and signed-in dashboard timings remain unverified.

### Signed-in Safari dashboard timing

On localhost, Safari remained on the initial fallback for over 20 seconds during one reload before the URL reader was isolated. After the change, the first observed sidebar on a cache-bypassing reload was at 0.93 s and balances at 3.61 s. Normal reloads showed balances at 3.05 s and 1.96 s. Audit search appeared in 1.67 s and returning to Overview showed balances in 0.79 s. These are approximate Safari UI observations including automation overhead, using the owner's existing session. Separate simulated Chromium and WebKit tests passed delayed workspace reload, navigation, switching and logout. No production performance claim.

### Browser icon and final local checks

The production build, lint, type checks, 65 frontend units, 102 Chromium/WebKit production-build browser cases, 22 dashboard preview cases and 129 backend tests passed. Both browser engines checked the icon links and image responses. Local health returned 200 and unsigned dashboard access redirected. This pass excludes live Gemini, provider consent, real inbox delivery, live password changes and deployed production.

The landing and built Overview pages reference the same 32×32 PNG. Chromium and WebKit icon tests passed after the addition. Existing Safari tab cache refresh is unverified.

Single-icon check passed on Chromium and WebKit for home, login and signup. Built Overview metadata matches. Native Safari tab appearance remains unconfirmed.

Native Safari localhost check — reproduced stale blue icons on / and /app. Refreshed the page associations with a temporary local page, removed it, then verified both monochrome icons in a fresh Safari window using the original addresses. Browser restart and other Safari profiles were not tested.

### Workspace tour and isolation checks

129 backend tests passed excluding live Gemini. Local PostgreSQL with simulated identities denied a second user access to the owner’s summary and review decision endpoint. The owner could still approve the review. All 30 Chromium and WebKit dashboard checks passed including touch emulation and rotation. Separate mocked first-workspace checks opened and closed the tour in both engines. Two live accounts and physical phones remain unverified.

## Production readiness audit

The local backend suite passed 132 tests with the live Gemini test skipped. Another 44 generator, evaluation and chaos tests passed. The frontend passed 65 unit tests, TypeScript, ESLint, the production build, 102 Chromium and WebKit production browser checks and 30 dashboard preview checks. The backend database tests used temporary PostgreSQL and fixture identities. Browser auth fixtures do not provide live provider or inbox evidence. See the [production readiness audit](production-readiness.md) for configuration, release blockers and required live checks.

## Resource protection phase

148 backend checks passed, one live Gemini test skipped. Generator, evaluation and chaos passed 44 checks. The frontend passed 65 unit tests, lint, typechecking and production compilation. Chromium and WebKit passed 102 production browser tests on rerun and 30 dashboard preview tests. The first concurrent run showed an intermittent five-pixel WebKit anchor offset. The hosted provider checks remain open. See [staging instructions and full evidence](security-hardening.md).
