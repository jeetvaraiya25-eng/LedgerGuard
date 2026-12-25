# LedgerGuard production readiness audit

**Superseded for hosting cost.** The ₹0 plan is [free deployment](free-deployment.md). The paid separate-worker recommendation below is historical.

**Historical baseline.** Use the [security hardening guide](security-hardening.md) for the current limits, release checklist and guarded migration to 0003_usage. It supersedes the commands and open implementation items below.

**Verdict: hold public launch.** The repository contains a working local reconciliation stack. Release requires a continuously running worker, public resource controls and an end-to-end smoke test with the actual production origins and providers.

## Release blockers

| Priority | Finding | Exit criterion |
| --- | --- | --- |
| P0 | The API returns a queued run. A separate worker must claim it. Render Free cannot run that worker. | Run a paid worker and observe a synthetic run travel from queued through completion and review. |
| P0 | Per-run model reservations cap one run at 40 attempted calls. Public signup still lets authenticated users enqueue repeated runs, create workspaces and submit uploads without a durable per-account quota. CORS does not limit direct API access. | Enforce durable per-user limits for concurrent and daily jobs, dataset and workspace creation, and model spend. Add edge request rate and upload body limits on the API origin. Test throttling, quota races and a normal judge workflow. |
| P0 | Production Auth URLs, inbox delivery, GitHub consent, password recovery and real workspace isolation lack current end-to-end verification. | Use disposable identities to pass the release checks below before publishing the judge link. |
| P1 | PostgreSQL schema revision and connection limits on the target database still need release-time confirmation. | Confirm backups, apply only pending migrations, validate readiness, check both service pools and run a two-account isolation smoke test. |
| P1 | Neither hosted worker capacity nor cloud request latency has been measured. | Observe RSS, job age, queue wait, error rates and dashboard loading with representative synthetic inputs on the chosen instances. |
| P1 | Resilience Lab is disabled by default and executes authenticated synchronous synthetic scenarios when enabled. | Keep it disabled on the unrestricted deployment until execution is rate-limited. Verify recorded public examples separately. |

## What is implemented

The main branch contains the foundation through Phase 12, including generator and evaluation, deterministic matching, investigation and verification, integrity, recovery, PostgreSQL persistence, uploads, jobs, review and audit. Phase 5 authentication code exists with live gaps. Phase 13 and 13A include the public site and application UI. The dirty working tree contains additional landing, favicon, auth, shell, tour, dropdown and dashboard changes. Keep those changes in the release candidate when reviewing and testing it. Phase 14 has no completion sign-off.

| Surface | Implementation and evidence |
| --- | --- |
| Landing, demo and assets | Local production build and browser tests cover public navigation, existing interactive sample walkthrough and icons. Landing numbers and examples are synthetic or recorded. |
| Signup, sign-in, confirmation and resend | Supabase flows and app callback routes exist. Tests cover form behavior, confirmation and resend errors, session cookie creation and rejection of an invalid token. Fresh email signup and receipt through Brevo remain open. |
| Google and GitHub | Both request PKCE authorization and preserve an approved return route. Prior live Google in Safari reached the signed-in app, verified the profile against the token subject, received 200 from the API and persisted after reload. Both provider handoffs were observed previously. GitHub consent and production callbacks remain open. |
| Forgot password and reset | Supabase recovery request and code or recovery-token exchange are implemented. Simulated recovery, wrong link type and expired-link tests passed. Actual delivery, one-use link behavior and subsequent login need a live test. |
| Onboarding, workspace selection, account settings and logout | Integrated workspace/profile API and Supabase session actions exist. Prior isolated browser fixtures exercised creation, selection, profile edits, password change, logout and protected-route denial. The tour is instructional. Repeat the account actions with disposable identities on the deployed origin. |
| Dashboard, reconciliations and uploaded records | Real pages request workspace data. Browser preview exercises responsive layout, navigation, menus and tour with fixture data. PostgreSQL workflow tests exercise ingestion, execution and summaries. A complete signed-in browser run against the deployed services is pending. |
| Matching, investigator, verifier and integrity | Deterministic execution and integrity authorization are implemented. Local automated suites cover matcher, modeled investigation and verifier outcomes and rejection paths. Prior small live Gemini evaluation is recorded in the roadmap. This audit used controlled responses and did not call Gemini. |
| Human review and audit | Persistent review decisions, source evidence and append-only audit events. PostgreSQL tests cover decisions, competing submissions, ownership denial and immutability. Verify actual UI submission with a synthetic case in production. |
| Resilience Lab and benchmarks | Lab scenarios are simulations against sample records. Benchmarks show recorded evaluations. Neither view measures current production performance. |
| Isolation and session persistence | Local PostgreSQL two-user tests exercise workspace and financial data boundaries. Middleware and backend enforce different layers of session validation. Real second-account isolation, expiry/refresh and logout followed by API denial remain release checks. |

## Defensive review

- The API verifies asymmetric Supabase JWT signatures against project JWKS and validates issuer, audience, expiry and subject. The app restricts post-auth destinations to known internal routes. Do not change the Supabase signing mode to symmetric or trust client-supplied user identifiers.
- Both migrations enable RLS. The backend connection can bypass it. Backend ownership filters using the verified subject remain mandatory for profile, workspace, dataset, run, review, audit and stream access. Isolated tests use fake identities and a real temporary PostgreSQL database.
- Keep CORS to the exact HTTPS frontend origin. A wildcard is already rejected. Add preview origins only for an explicitly approved test environment. Production preview routes use `notFound()`.
- The upload parser validates fields and restricts file parsing to 1 MB and 5,000 rows. The audit bounded the file read and closes multipart temporary handles. JSON body decoding and multipart spooling still occur before full payload validation. Set a transport body cap, for example 2 MiB, and verify it applies to chunked requests and direct access to the Render origin. Treat bank, ledger and invoice uploads as sensitive data.
- Model reservations and execution fences survive interruptions. Global budgets and durable enqueue limits are still needed. Set Gemini billing alerts and enforce a project-side usage limit where available. Never use real financial data in judge demos.
- Keep SQL parameter logging and HTTP access logs with Auth query strings disabled. Audit records intentionally retain events and identifiers. Review any platform logs and monitoring exports before enabling traffic.
- A value-suppressing scan checked 392 tracked and unignored files and 632 reachable Git blobs for common key prefixes, private key headers and Supabase connection strings. The only matches were template connection strings in current and historical `backend/.env.example`. Arbitrary passwords, external logs, GitHub settings and ignored local credential files are outside that pattern scan. Run repository secret scanning before publishing the release branch.

## Render deployment

Use one **Python Web Service** and one **Python Background Worker** from the same approved Git revision. Leave Root Directory blank on both. The workspace sample generator, Resilience Lab and evaluation fixtures import from repository-level `eval/`. Choose a region near Supabase where available. Pin Python 3.12.16 if offered and otherwise test the chosen supported 3.12 patch.

| Field | API | Worker |
| --- | --- | --- |
| Root directory | Repository root | Repository root |
| Build command | `python -m pip install -r backend/requirements.txt` | Same |
| Start command | `cd backend && python -m uvicorn app.main:app --host 0.0.0.0 --port "$PORT" --no-access-log` | `cd backend && python -m app.workers --poll-seconds 2` |
| Health / port | `/health` for liveness. Check `/health/ready` separately for PostgreSQL. Render supplies `PORT`. | No HTTP listener. Observe process restarts and job queue age. |
| Database | Supabase session pooler on 5432, TLS required | Same database and schema |
| Initial size | Test one Starter instance | Test one Starter instance, one job at a time |

Render lists 512 MB Starter compute at $7 per service per month. Two instances estimate **$14/month** before traffic, taxes, database or model usage, and account plan charges. A free API plus paid worker estimates $7/month for compute but the API can sleep after 15 idle minutes and consume cold-start time. Prefer two paid instances for judging. Confirm Starter capacity with staging measurements. Upgrade the service that exhausts CPU or memory during staging. Confirm current prices at checkout. [Render pricing](https://render.com/pricing) · [Free instance limits](https://render.com/docs/free) · [Background workers](https://render.com/docs/background-workers)

Jobs, attempt reservations, checkpoints and audit events live in PostgreSQL. Inputs are stored as normalized records. Render disk persistence is unnecessary for this path. The API request enqueues work and returns independently of the model. Browser API requests normally have an 8-second timeout. Allow enough proxy time for a roughly 15-second event stream, keep reconnect behavior and avoid response buffering for that route. Database connect and pool waits are each configured up to 10 seconds. Keep Gemini's default 20-second call timeout during staging and inspect worker failure and retry rates. The worker has no explicit SIGTERM drain handler. If interrupted, its 120-second lease expires and another claim can resume via the persisted checkpoint. Attempt caps and claim fencing prevent a stale worker from finalizing the job. Confirm restart recovery in staging before relying on it.

### Database migration

Verify a restorable backup first. With the approved release credentials injected privately, run these from the repository root in a one-off release environment with the same dependencies. Run migrations once per release before allowing API and worker traffic.

```sh
cd backend
python -m alembic current
python -m alembic heads
python -m alembic upgrade head
python -m alembic check
```

The expected checked-in head is `0002_financial_workflow`, following `0001_profiles_workspaces`. Earlier documentation records both applied to the configured Supabase database. Recheck the actual target revision. Use the dashboard-provided connection details in a SQLAlchemy `postgresql+psycopg` URL with `sslmode=require` and URL-encoded credentials. Inspect the API and worker pool use before adding replicas. Each process has a pool of 2 connections and at most 1 overflow connection. Pool waits are bounded. Roll back the application to a compatible revision if necessary. Database downgrade requires its own recovery plan and authorization.

## Vercel deployment

Set framework preset **Next.js**, Root Directory **frontend**, Node **24.x**, install command `npm ci`, build command `npm run build` and default output directory. App Router pages, proxy, cookies and callbacks require Vercel's Next.js server runtime. Use the existing public assets and Next.js defaults. The production and preview build guard requires HTTPS API and Supabase origins and a Supabase publishable key. Verify all three values before building. If preview builds are enabled, isolate them from live production data or restrict access. Vercel Hobby terms restrict use to personal or noncommercial projects. Confirm eligibility and quotas for the hackathon. A custom domain and paid Vercel plan are optional subject to eligibility and usage. [Vercel Node runtimes](https://vercel.com/docs/functions/runtimes/node-js/node-js-versions) · [Vercel terms](https://vercel.com/legal/terms)

Local builds retain the existing loopback defaults. The runtime API URL fallback remains for localhost development and the hosted build rejects missing and loopback values. Asset paths are same-origin. The build passed locally with the current assets and lockfile. Production cookie creation uses HTTPS Secure and SameSite=Lax. Supabase browser session cookies remain readable by the Supabase JavaScript client. Treat XSS protection as essential and smoke-test first refresh and provider callbacks through Vercel's TLS proxy.

## Environment inventory

Local presence below refers to nonempty keys in `backend/.env` and `frontend/.env.local` inspected during this audit. Values are omitted. Server configuration is private to its service even where the source is a public identifier.

| Exact name | Scope and sensitivity | Source / requirement | Local | Production |
| --- | --- | --- | --- | --- |
| `NEXT_PUBLIC_API_BASE_URL` | Frontend, public | Render API HTTPS origin, required | Yes | Set to `https://<api-host>` |
| `NEXT_PUBLIC_SUPABASE_URL` | Frontend, public | Supabase project URL, required | Yes | Same approved project |
| `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` | Frontend, public | Supabase publishable key, required | Yes | Same approved project, `sb_publishable_` type |
| `DATABASE_URL` | API and worker, secret | Supabase PostgreSQL connection, required | Yes | Target project connection with TLS |
| `SUPABASE_URL` | API, public identifier | Supabase project URL and JWT issuer base, required | Yes | Match frontend project |
| `APP_ENV` | API and worker, nonsecret | Application environment | Default development | Set `production` |
| `FRONTEND_URL` | API, nonsecret | Application frontend origin | Loopback default | Set `https://<frontend-host>` |
| `CORS_ORIGINS` | API, nonsecret | Comma-separated exact origins | Loopback default | Set `https://<frontend-host>` |
| `LEDGERGUARD_LIVE_GEMINI` | Worker, nonsecret | Worker process setting, required for production | Off by default | Set `1` on worker only |
| `GEMINI_API_KEY` | Worker, secret | Existing Google Gemini project, required for AI | Yes | Inject on worker only |
| `GEMINI_MODEL`, `GEMINI_VERIFIER_MODEL` | Worker, nonsecret | Models enabled for the key | Yes | Set to validated supported model names or use `gemini-3.5-flash` default |
| `GEMINI_TIMEOUT_SECONDS`, `GEMINI_MAX_OUTPUT_TOKENS` | Worker, nonsecret | Optional provider limits | Defaults 20 and 2048 | Preserve and validate under load |
| `CHAOS_EXPERIMENTS_ENABLED` | API, nonsecret | Optional authenticated simulation switch | Default false | Leave false until controls are in place |
| `APP_NAME`, `APP_VERSION`, `LOG_LEVEL` | API and worker, nonsecret | Optional metadata/logging | Defaults | Set approved version if needed, INFO |
| `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_KEY` | Backend settings, public publishable key or potentially secret legacy value | Compatibility settings, JWT verification uses JWKS | Publishable yes, legacy absent | Omit unused keys |
| `GEMINI_FALLBACK_MODEL`, `SECONDARY_PROVIDER`, `SECONDARY_API_KEY`, `SECONDARY_BASE_URL`, `SECONDARY_MODEL` | Backend, only API key secret | Optional standalone resilience settings. Persistent worker does not configure a secondary provider from these settings | Defaults | Omit |
| `MAX_MODEL_CALLS`, `MAX_INVESTIGATION_SECONDS`, `MAX_TOOL_CALLS`, `MAX_INVESTIGATION_ATTEMPTS` | Backend, nonsecret | Optional settings with defaults 8, 45, 4, 1. Persistent execution uses stored per-run reservation limit and orchestrator defaults | Defaults | Do not use these as public usage quotas |
| `PYTHON_VERSION`, `PORT` | Render, nonsecret | Python version selector and platform port | Local interpreter and explicit port | Pin Python, leave port platform-managed |
| `VERCEL_ENV`, `NODE_ENV` | Frontend platform, nonsecret | Build target and framework runtime | Framework defaults | Platform-managed |
| `LEDGERGUARD_SKIP_PG`, `ANCHORS_ONLY` | Tests and artwork scripts, nonsecret | Optional local tooling flags | Not required | Omit |

OAuth client credentials and Brevo SMTP credentials belong in Supabase provider settings. Neither belongs in Vercel or Render variables. The frontend has three public environment variables. Database and model credentials stay server-side.

## Supabase and provider configuration

1. Set the Supabase **Site URL** to `https://<frontend-host>`. Allow the exact frontend callback routes `https://<frontend-host>/auth/confirm`, `https://<frontend-host>/reset-password` and `https://<frontend-host>/auth/callback`. The OAuth flow appends a validated `next` query. Verify provider round trips with it on the deployed origin. If allowlisting matches the query as well, allow only the callback query shape on the exact production host, and retain the app route allowlist. Preserve localhost entries while local testing is needed. Avoid global or all-preview wildcards. [Supabase redirect URLs](https://supabase.com/docs/guides/auth/redirect-urls)
2. Use the existing Google web OAuth client. Its authorized redirect URI is the Supabase dashboard callback `https://<project-ref>.supabase.co/auth/v1/callback`. Confirm branding, publishing state and the judges' ability to consent. For GitHub, use that same Supabase callback and set the homepage to the approved frontend origin. The OAuth services redirect to Supabase, which redirects to LedgerGuard. [Google setup](https://supabase.com/docs/guides/auth/social-sign-in/auth-google) · [GitHub setup](https://supabase.com/docs/guides/auth/social-sign-in/auth-github)
3. Confirm Brevo SMTP authentication and sender/domain status, and that Supabase confirmations remain enabled. Templates must deliver allowed redirect links, choosing the existing PKCE flow or the matching token-hash route and type. Recovery must finish at `/reset-password`. Test actual emails from a fresh browser on the approved origin and check spam. [Supabase custom SMTP](https://supabase.com/docs/guides/auth/auth-smtp)
4. Confirm Supabase JWT issuer `https://<project-ref>.supabase.co/auth/v1`, audience `authenticated`, and signing keys compatible with the backend verifier. Confirm CORS and migration/RLS above before activating public traffic.

## Tests and evidence

| Check | This audit |
| --- | --- |
| Backend `python -m pytest -q` | 132 passed, one live Gemini test skipped. Isolated PostgreSQL with real migrations, controlled model responses and fixture identities. Includes ingestion-to-review, integrity, concurrent decisions, isolation, worker interruption recovery and new worker startup checks. |
| Evaluation harness, dataset generator and chaos tests | 44 passed with local fixtures |
| Frontend `npm test` | 65 passed |
| TypeScript, ESLint, Next.js production build | Passed on Node 24 |
| Production-build Playwright | 102 passed across Chromium and WebKit. Provider-dependent cases use mocked responses. |
| Dashboard Playwright | 30 passed across Chromium and WebKit using development-only preview fixtures, including desktop and mobile |
| Production route and configuration checks | Landing returned 200, both development routes returned 404 and unsigned dashboard returned 307. Separate configuration checks rejected a localhost API origin and accepted test HTTPS origins. |
| Live provider test in this audit | None. The earlier real Google Safari session and prior provider handoff checks are documented in testing status. |
| Hosted speed and capacity | Pending real deployment. The previous local Safari timing was roughly 2–3 seconds and is specific to that setup. |

## Owner actions after approval

1. Approve the release diff and hosting budget after public job, spend and body limits are ready. Confirm Vercel plan eligibility and the public hostname.
2. Authorize the Vercel project, Render API and worker, and inject credentials from their existing providers. Confirm database backup and authorize any pending migration.
3. Update Supabase redirect URLs and verify Google, GitHub and Brevo dashboard settings. Use disposable accounts and finish real provider consent and inbox steps.
4. Run the release smoke on localhost and the deployed origin. Confirm signup, resend, password reset, fresh login, session refresh, logout denial and two-account isolation. Create a sample workspace, upload CSV and JSON, run deterministic and AI scenarios, take a review action, inspect audit entries, restart the worker during a synthetic run and measure dashboard navigation. Test rate limits and blocked preview routes. Record observable results before sharing the judge URL.

## Files changed during this audit

- `backend/app/routes/finance.py` limits multipart reads and closes parsed upload handles.
- `backend/app/workers/__main__.py` requires explicitly enabled live AI and a key for production workers.
- `backend/app/finance/execute.py` passes configured model names into the persistent execution path.
- `backend/tests/test_worker_config.py` tests production and local provider selection.
- `frontend/next.config.ts` validates hosted build inputs.
- `frontend/lib/supabase/browser.ts`, `frontend/lib/supabase/server.ts`, `frontend/lib/supabase/route-client.ts` and `frontend/proxy.ts` set consistent hosted cookie attributes.
- `docs/production-readiness.md` and `docs/testing-status.md` record the deployment settings, test evidence and release gates.

The service settings above use Render's dashboard and the existing requirements file and npm lockfile.
