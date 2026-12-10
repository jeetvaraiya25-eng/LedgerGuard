# Testing status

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
| Workspace website | Implemented | Frontend unit tests cover cent formatting and the review comment length | Not a database test | Playwright on Chromium and WebKit covers the landing page, theme switching, the resilience scenario control, viewport overflow, the unsigned `/app` redirect, and a production 404 for `/dev/preview` | The redesigned landing page was inspected in the browser at 1440, 1024, 768, and 390 pixels, in light and dark. That inspection did not sign in | Reference images were not attached. The landing page follows the written Phase 13A brief. The dashboard was not part of this pass | Do not treat the landing simulation or `/dev/preview` as a completed reconciliation | High | Attach the execution stream and verify upload, review, and chaos while signed in |
| Evaluation harness | Implemented | Automated tests passed, including hand-calculated metric fixtures, the committed v1 sample, the CLI, and the deterministic adapter | Grades local prediction files only | Not a browser feature | Reference adapters and the deterministic adapter were run on synthetic files. That is not a product accuracy result | None | Do not treat the exact-match baseline as the only matcher, and do not treat synthetic scores as real-world accuracy | Medium | Harness stays independent of the API and of model providers |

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

Playwright reuses `http://localhost:3000` when that server is already running. Failure screenshots go to `frontend/test-results/`, which is gitignored. Traces and video are off so cookies and tokens are not written into a trace. The tests use the fake password `correct-horse-1` and never the real account password.

## What automation must not do

Do not sign in as the existing test account, send it a reset, confirm it by hand, or delete it. Do not print passwords, access tokens, refresh tokens, verification links, or cookie values. A mocked Supabase response is not evidence that Brevo, Google, or GitHub worked.
