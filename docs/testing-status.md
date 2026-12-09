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
| Account API ownership | Implemented | Automated tests passed with an in-memory store | Live database writes are not part of the suite | Unauthenticated `GET /me` returns 401 | Pending manual verification | None in the fake-store tests | Two real users must be unable to read each other's workspace | High | Same ownership checks |
| Email and password signup | Implemented | Automated tests passed for validation | Not run against Supabase from the suite | Mocked browser tests passed for validation, mismatch, loading, and duplicate signup | Real end-to-end verified only for the first signup and the first Brevo message | None after the duplicate-signup copy fix | A new isolated signup after this fix | High | Confirmation template must use `token_hash` |
| Email confirmation link | Implemented | Automated tests passed for link codes | Invalid and consumed redirects are browser-tested locally | Mocked and local browser tests passed | Real end-to-end verified that a phone open cannot reach localhost and the same link then fails | The default Supabase template is single-use and tied to the requesting browser | Open a new link in the same browser; then switch the template and open one from another device | High | `token_hash` template and the deployed redirect URLs |
| Resend confirmation | Implemented | Automated tests passed for rate-limit copy | Not run against Brevo | Mocked browser test passed for the rate-limit failure | Pending manual verification | None in the mocked failure path | Resend for the existing unconfirmed-or-confirmed account and confirm a new message arrives only when Supabase accepts it | High | Same template and SMTP |
| Email and password sign-in | Implemented | Automated tests passed for unconfirmed and invalid-credential copy | Not run as a successful login | Mocked browser test passed for the unconfirmed error and for rejecting a fake session | Failed as a browser session during the first manual pass. The hosted user is confirmed and has a last sign-in timestamp. The browser did not remain signed in | Session loss returned to a blank form. The form now reports that the session was not kept | Sign in on this computer after the fix and land on `/account` | High | Cookies on the production origin |
| Password visibility | Implemented | Not a logic test | Not applicable | Automated tests passed for show, hide, and retained value | Pending manual verification | None | Keyboard check on each password form during the final pass | Low | None |
| Forgot and reset password | Implemented | Automated tests passed for recovery failure copy | Not run against Brevo | Mocked browser test passed for a failed recovery request | Pending manual verification | None proven | Request a reset, open the new link in this browser, and set a 12 character password | High | Recovery template must use `token_hash` |
| Change password | Implemented | Validation unit tests passed | Not run | Not covered. It requires a signed-in session | Pending manual verification | None proven | Change password from `/account` with the current password | High | Recent sign-in required by Supabase |
| Google OAuth | Implemented | Not applicable | Not run | Mocked browser test checks that Google authorization starts and consent is not completed | Pending manual verification | None proven | Test-user consent and a cancelled consent, on localhost and production | High | Production redirect URL |
| GitHub OAuth | Implemented | Not applicable | Not run | Same start path as Google, not separately asserted | Pending manual verification | None proven | Consent and a cancelled consent, on localhost and production | High | Production redirect URL |
| Logout and session refresh | Implemented | Not covered | Not run | Unsigned `/account` redirects to login | Pending manual verification | None proven | Reload `/account`, then log out | High | Cookie lifetime on the deployed site |
| Backend token checks | Implemented | Automated tests passed with locally generated RSA keys | The live JWKS is not called by the unit suite | Not a browser feature | Pending manual verification | None in the fake-key tests | Expired and tampered tokens against the running API | High | Production issuer |
| Financial reconciliation | Not implemented | Not implemented | Not implemented | Not implemented | Pending manual verification | None | Do not start until the owner asks | High | Not applicable yet |

## How to run the checks

From `backend/`, with `backend/.venv`: `python -m pytest`.

From `frontend/`, with Node.js 24: `npm test`, `npm run lint`, `npm run typecheck`, `npm run build`, and `npm run test:e2e`. Install the browser once with `npx playwright install chromium`.

Playwright reuses `http://localhost:3000` when that server is already running. Failure screenshots go to `frontend/test-results/`, which is gitignored. Traces and video are off so cookies and tokens are not written into a trace. The tests use the fake password `correct-horse-1` and never the real account password.

## What automation must not do

Do not sign in as the existing test account, send it a reset, confirm it by hand, or delete it. Do not print passwords, access tokens, refresh tokens, verification links, or cookie values. A mocked Supabase response is not evidence that Brevo, Google, or GitHub worked.
