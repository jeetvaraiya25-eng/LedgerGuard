# Free deployment

**Status: deployed on the free hosts.** The frontend is `https://ledgerguard-snowy.vercel.app`. The API is `https://ledgerguard-api-6sp4.onrender.com`. The hosted database revision is `0005_native_currency`. The deployed application revision for native currency support is `92b49dae6efd60a844e9ddc9fe25f07355e0764c`. Production live Gemini runs used `gemini-3.6-flash`. Billing was not changed.

The application can run as one Vercel Hobby frontend and one Render Free web service. The existing Supabase Free database and authentication, and the existing Brevo Free email delivery, stay in place. Gemini is allowed only while the Google project remains on the Free tier with no billing account.

## Architecture

| Piece | Free service | Role |
| --- | --- | --- |
| Frontend | Vercel Hobby, personal non-commercial use | Next.js site |
| API and reconciliation | One Render Free web service | FastAPI plus the optional combined worker |
| Database and auth | Existing Supabase Free project | PostgreSQL and Supabase Auth |
| Email | Existing Brevo Free SMTP | Supabase Auth messages |
| Model | Gemini Free tier only | Investigation and verification when a run requests model calls |

Render Free provides 512 MB RAM and 0.1 CPU, sleeps after 15 minutes without inbound traffic, and does not include a free background worker. The standalone worker command remains available for a later host. Free deployment sets `LEDGERGUARD_COMBINED_WORKER=1` so the API process starts one worker thread.

Do not add a second Render instance, a paid worker, a keep-alive ping, or a cron job that exists only to prevent sleep.

## Combined worker

`LEDGERGUARD_COMBINED_WORKER` defaults to off. When it is on, application startup starts one thread. A second start in the same process is ignored. The thread uses the existing `claim_next` fence, so two workers cannot hold the same active job. It finishes one job before claiming the next.

While the queue is empty, the thread waits up to `WORKER_IDLE_SECONDS` (default 15) and wakes after a committed run insert. It does not poll every second. A heartbeat extends the 120 second lease while a job is running. Job state, checkpoints, and model-attempt reservations stay in PostgreSQL. The process does not depend on a persistent local disk.

On SIGTERM the API stops claiming, waits for the current job, and exits the worker thread. If Render kills the process first, the lease expires and a later start reclaims the job until `MAX_ATTEMPTS`. An interrupted run stays `PROCESSING` or is failed after the attempt limit. It is not marked complete by the interruption.

Production still refuses to start the worker unless `LEDGERGUARD_LIVE_GEMINI=1` and `GEMINI_API_KEY` are set. A run with `model_call_limit` 0 does not call Gemini.

Run one web process only. Do not also start `python -m app.workers` against the same database.

## Measured resources

Measurements used synthetic data and an isolated PostgreSQL database. They are local measurements. They are not hosted Render or Vercel timings, and they are not Gemini latency or live Gemini performance.

Local macOS process, combined API and worker, model calls 0:

| State | RSS | CPU sample | Time |
| --- | ---: | ---: | ---: |
| Idle after startup | 100464 KB | 1.5% | — |
| 6-record demonstration | 102288 KB peak | 0.9% | 0.875 s |
| 999-record medium sample | 114176 KB peak | 41.8% | 2.607 s |

The same 999-record run inside Docker with `--memory=512m` and `--cpus=0.1`:

| State | Result |
| --- | --- |
| Ready | yes |
| Idle cgroup memory | 133517312 bytes |
| Idle process RSS | 104480 KB |
| Run status | COMPLETED |
| Elapsed | 20.294 s |
| Peak cgroup memory | 173510656 bytes |
| Peak process RSS | 116964 KB |
| Cgroup OOM events | 0 |
| `/health` successes during the run | 34 |

The backend virtual environment is 256 MB on disk. The largest installed packages are pandas 79 MB, numpy 34 MB, SQLAlchemy 20 MB, and the Google SDK tree 19 MB. The database pool stays at 2 connections plus 1 overflow. During the local combined run, PostgreSQL reported 2 connections for that database.

Uploads and sample datasets both reject a dataset larger than `RECORDS_PER_DATASET`. The free deployment value is 1000. A 5000-record dataset was not measured. The local medium sample used for the resource measurement contained 999 records.

## Conservative free settings

These values are deployment overrides. Local defaults stay unchanged.

| Name | Free value | Reason |
| --- | --- | --- |
| `LEDGERGUARD_COMBINED_WORKER` | `1` | Render Free has no worker service |
| `WEB_CONCURRENCY` | `1` | One process, one worker thread |
| `WORKER_POLL_SECONDS` | `2` | First idle wait |
| `WORKER_IDLE_SECONDS` | `15` | Avoid continuous empty-queue polling |
| `WORKER_HEARTBEAT_SECONDS` | `30` | Keep the lease alive on 0.1 CPU |
| `RECORDS_PER_DATASET` | `1000` | Measured medium sample was 999 records |
| `ACTIVE_PER_USER` | `1` | One reconciliation at a time per user |
| `QUEUE_CAPACITY` | `5` | Bound waiting work on one small instance |
| `MAX_MODEL_CALLS` | `8` | Existing per-run ceiling |
| `AI_USER_CALLS` | `20` | Application cap, not a provider quota |
| `AI_GLOBAL_CALLS` | `40` | Application cap, not a provider quota |
| `CHAOS_EXPERIMENTS_ENABLED` | `false` | Keep the lab off on the public free host |

Check the live Gemini free quota in Google AI Studio before raising the AI caps. Official rate-limit pages do not publish a guaranteed free RPM or RPD for the Flash models.

## Gemini free-tier protection

Official pages checked on 25 December 2026:

- [Gemini 3.5 Flash](https://ai.google.dev/gemini-api/docs/models/gemini-3.5-flash) lists `gemini-3.5-flash` as deprecated and automatically routed to `gemini-3.6-flash`.
- [Gemini 3.6 Flash](https://ai.google.dev/gemini-api/docs/models/gemini-3.6-flash) lists Free tier input and output as free of charge.
- [Pricing](https://ai.google.dev/gemini-api/docs/pricing) says the Free tier includes free input and output tokens for eligible models, and that free usage may be used to improve Google products.
- [Rate limits](https://ai.google.dev/gemini-api/docs/rate-limits) say limits are per project, visible in AI Studio, and not guaranteed. Exceeding a limit returns HTTP 429. The Free tier spend-rate limit is listed as not applicable.
- [Billing](https://ai.google.dev/gemini-api/docs/billing) says new accounts begin on the Free tier. Moving to a paid tier requires setting up billing. A prepaid paid account returns HTTP 402 when its credit balance is exhausted. This phase did not set up billing.

Set `GEMINI_MODEL=gemini-3.6-flash` and `GEMINI_VERIFIER_MODEL=gemini-3.6-flash` on the free deployment. The code default remains `gemini-3.5-flash` until a later approved change.

A 429 is classified as `rate_limit`. After the existing retries, the run falls back to deterministic decisions and leaves unresolved rows for review. A 402 is classified as `payment_required` and is not retried. Application counters in `usage_limits` and the per-run reservation cap are separate from Google billing. They do not prevent charges if a billing account is attached. The billing protection is: do not attach billing, do not enable paid Gemini, and treat quota exhaustion as fallback rather than an upgrade.

No live Gemini request was made in this phase.

## Cold start

Render Free can take longer than a normal request after sleep. The frontend waits up to 20 seconds per attempt and keeps retrying a GET that times out or gets a 502, 503 or 504 for up to about a minute. Workspace loading waits up to 90 seconds and offers retry. A queued or processing run stays labelled queued or processing and is polled until the API reports a terminal state. A timeout is shown as an unanswered request, not as a completed reconciliation. Creating a run keeps the same request id, so a manual retry does not create a second run.

The public design is unchanged.

## Render Free

Use the repository root.

| Setting | Value |
| --- | --- |
| Runtime | Python 3 |
| Build command | `python -m pip install -r backend/requirements.txt` |
| Start command | `cd backend && python -m uvicorn app.main:app --host 0.0.0.0 --port "$PORT" --workers 1 --no-access-log` |
| Health check path | `/health` |
| Instance | Free, 512 MB, 0.1 CPU |
| Instances | 1 |

Environment:

| Name | Value |
| --- | --- |
| `PYTHON_VERSION` | `3.12.16` |
| `WEB_CONCURRENCY` | `1` |
| `APP_ENV` | `production` |
| `LEDGERGUARD_COMBINED_WORKER` | `1` |
| `LEDGERGUARD_LIVE_GEMINI` | `1` |
| `DATABASE_URL` | Existing Supabase session pooler URL, TLS required |
| `SUPABASE_URL` | Existing project HTTPS origin |
| `SUPABASE_PUBLISHABLE_KEY` | Existing publishable key |
| `GEMINI_API_KEY` | Existing key, only if the Google project has no billing |
| `GEMINI_MODEL` | `gemini-3.6-flash` |
| `GEMINI_VERIFIER_MODEL` | `gemini-3.6-flash` |
| `FRONTEND_URL` | `https://<vercel-host>` |
| `CORS_ORIGINS` | `https://<vercel-host>` |
| `CHAOS_EXPERIMENTS_ENABLED` | `false` |
| `RECORDS_PER_DATASET` | `1000` |
| `ACTIVE_PER_USER` | `1` |
| `QUEUE_CAPACITY` | `5` |
| `AI_USER_CALLS` | `20` |
| `AI_GLOBAL_CALLS` | `40` |

Do not set `MIGRATION_PROJECT_REF` on the web service. Do not put secrets in the build log. `/health` is liveness. `/health/ready` checks the database and returns 503 when it cannot connect.

## Vercel Hobby

| Setting | Value |
| --- | --- |
| Root directory | `frontend` |
| Framework | Next.js |
| Node | 24.x |
| Install | `npm ci` |
| Build | `npm run build` |
| Plan | Hobby, personal non-commercial hackathon use |

Set `NEXT_PUBLIC_API_BASE_URL`, `NEXT_PUBLIC_SUPABASE_URL`, and `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` before the build. Do not add backend secrets to Vercel public variables.

## Billing protection

- Use only Hobby, Free, and existing free provider tiers.
- Do not add a card, start a trial, or enable automatic reload.
- Leave Render, Vercel, Supabase, Brevo, and Google billing unset.
- Do not upgrade the Gemini project.
- If any dashboard asks for payment details, stop.

## Free-tier limitations

- The API sleeps after 15 minutes idle. The next request waits for a cold start.
- 0.1 CPU makes a 999-record deterministic run slower than the local measurement. The constrained measurement took 20.294 seconds.
- There is no free persistent disk. Uploaded files must already be stored in PostgreSQL, which they are.
- Free instances are a single small process. A restart interrupts an in-flight job; recovery depends on the lease and checkpoint.
- Supabase Free, Brevo Free, Vercel Hobby, and Gemini Free can each enforce their own quotas.
- Gemini free rate limits are not published as guaranteed numbers.
- Render Free sleeps after idle time. A cold start was not remeasured in the latest pass. Warm `/health` and `/health/ready` responses were measured instead.
- Live inbox, OAuth consent completion, password reset, and logout-then-deny are still unverified.
- A signed-in hosted reconciliation and one supported human approval were verified on the production site.

## What remains unverified

Render and Vercel are deployed. No billing change was made. The hosted schema is `0005_native_currency`. Hosted jobs have been processed by the combined worker. Hosted cold start, live inbox, OAuth consent completion, and several production authentication flows still need a later check.
