# Authentication

**Status: implemented in code. One real confirmation email was delivered. A completed browser session is blocked: email confirmation is required, and there is no isolated mailbox. The existing account must not be used for automation. OAuth consent, recovery, and production are not verified.**

This document records the permanent authentication design for LedgerGuard. The application has email and password screens, Google and GitHub start buttons, confirmation and recovery routes, cookie sessions, logout, a protected `/account` page, and backend checks of Supabase access tokens. Automated tests use locally generated keys, an in-memory store, and Playwright mocks. A mocked browser flow does not prove that Supabase, Brevo, Google, or GitHub accepted a real request.

Authentication is a later milestone. It has to work end to end on localhost and on the deployed production site before the hackathon submission. Buttons that do not complete a real sign-in flow are not acceptable.

## Identity provider

Supabase Auth is the identity provider.

- LedgerGuard will not build a separate password database or a custom authentication system.
- Passwords are submitted to Supabase Auth. LedgerGuard does not store plaintext passwords.
- The frontend may hold only the Supabase publishable key (`SUPABASE_PUBLISHABLE_KEY`).
- Privileged Supabase credentials stay on the server. This phase does not introduce a service-role key.
- OAuth client secrets are configured in the Google Cloud console, the GitHub OAuth app settings, and the Supabase dashboard. They are not committed to the repository.

`SUPABASE_KEY` in `backend/.env.example` is a legacy placeholder from the project foundation. It is not a frontend key and it is not a license to store the service-role secret. A distinct server-only variable will be added later only if a concrete server-side feature needs a privileged key.

## Required product behavior

The authentication milestone must implement all of the following:

- Email and password registration.
- Email and password login.
- Google OAuth registration and login.
- GitHub OAuth registration and login.
- Email verification.
- Resend verification email.
- Forgot password.
- Password recovery through email.
- Secure password reset.
- Change password for eligible authenticated users.
- Persistent authenticated sessions.
- Automatic session refresh.
- Logout.
- Protected frontend routes.
- Backend authentication and authorization.
- User profile management.
- Handling of expired sessions, invalid or expired recovery links, cancelled OAuth flows, and provider errors.
- Strict isolation of each user's financial data.

Google and GitHub sign-in must succeed on `http://localhost:3000` and on the production website.

## Proposed architecture

```text
Browser (Next.js public site and authentication screens)
  |  Supabase client with the publishable key
  |  session persisted in the browser
  v
Supabase Auth
  |  email/password, Google, GitHub, verification, recovery
  v
LedgerGuard API
  |  Authorization: Bearer <access token>
  |  verify signature, issuer, audience, and expiration
  |  use the token subject as the user id
  v
PostgreSQL
  |  Row Level Security using auth.uid()
  |  backend ownership checks on every financial query
```

The frontend calls Supabase Auth directly for registration, login, OAuth, resend, recovery, logout, and session refresh. The backend does not accept a raw password. The API verifies the access token and authorizes that user's profile and workspaces.

Backend home: `backend/app/security/`. Access tokens are checked there. Financial routes still do not exist.

### Token verification

Every protected API request will carry `Authorization: Bearer <supabase access token>`.

The backend will validate:

- Signature, using Supabase's current signing configuration. The preferred source is the project's JSON Web Key Set at `{SUPABASE_URL}/auth/v1/.well-known/jwks.json`. If a project still signs with the legacy shared secret, that secret stays in server environment configuration and is never sent to the browser.
- Issuer, expected to be `{SUPABASE_URL}/auth/v1`.
- Audience, expected to be `authenticated` unless the Supabase project is explicitly configured otherwise.
- Expiration, and not-before when the claim is present.

The user id for authorization is the verified `sub` claim. A `user_id` in a query string, path, or body cannot select another person's data. If a route includes a user id, it must match the token subject or the request is rejected.

Invalid, expired, or malformed tokens receive an authentication error. The response uses the API error shape and does not echo the token.

### Authorization and data isolation

Financial tables will include the owning user id. PostgreSQL Row Level Security will restrict rows to `auth.uid()`.

The backend will also filter and authorize by the verified user id on every read and write. This second check matters if a future server path uses a privileged database credential that bypasses Row Level Security. A privileged credential does not relax authorization.

Storage objects and reconciliation runs, when they exist, follow the same rule: one user cannot read or change another user's statements, ledgers, invoices, matches, or review decisions.

Profile data is limited to the signed-in user.

## OAuth configuration

Google and GitHub are configured as Supabase Auth providers. LedgerGuard does not implement its own OAuth code exchange.

Recommended project layout for the hackathon: one Supabase project whose redirect allow list contains both the local frontend and the production frontend. The provider sees a single Supabase callback. Supabase then returns the user to the frontend URL that started the flow.

| Purpose | Local | Production |
| --- | --- | --- |
| Site URL | `http://localhost:3000` | `https://<production-host>` |
| App callback | `http://localhost:3000/auth/callback` | `https://<production-host>/auth/callback` |
| Provider callback | `https://<project-ref>.supabase.co/auth/v1/callback` | same Supabase callback when one project is shared |

Supabase configuration:

- Enable Email, Google, and GitHub providers.
- Add both app callbacks to the additional redirect allow list.
- Set the site URL appropriately per environment, or use the redirect allow list so local development is not forced to the production URL.
- Do not use a wildcard redirect.

Google Cloud OAuth client:

- Authorized JavaScript origins: `http://localhost:3000` and `https://<production-host>`.
- Authorized redirect URI: `https://<project-ref>.supabase.co/auth/v1/callback`.
- The Google client secret is stored in Supabase, not in Git.

GitHub OAuth app:

- Authorization callback URL: `https://<project-ref>.supabase.co/auth/v1/callback`.
- A GitHub OAuth app allows one callback URL. Local and production both use that Supabase callback. The frontend destination differs through Supabase's redirect allow list.
- The GitHub client secret is stored in Supabase, not in Git.

If local and production later use separate Supabase projects, each project gets its own provider callback and its own client configuration. The application still has to be tested against both environments.

Cancelled OAuth returns the person to the frontend without a session and without a server error page. Provider errors are shown as authentication failures.

## Email and password flows

### Registration and verification

1. The person submits email and password to Supabase Auth.
2. Supabase stores the credential and sends a verification email.
3. The verification link returns to an allow-listed frontend URL.
4. The frontend completes the verification and establishes a session.
5. Resend calls Supabase's resend API for the same user and does not reveal whether an unrelated email is registered beyond what Supabase already returns.

The verification email must be deliverable for a real inbox during testing. Supabase's built-in mailer is only a development aid. Production requires custom SMTP configured in Supabase, with a sender the project controls. Templates for confirmation and recovery must use the allow-listed callback URLs.

### Forgot password and recovery

1. The person requests a reset for an email address.
2. Supabase sends a recovery email.
3. The link opens the frontend recovery page with a one-time token.
4. The frontend asks Supabase to set the new password.
5. An expired, reused, or malformed link shows a safe error and offers a new recovery email. It does not log the token.

### Change password

An authenticated user with an email password can change it from the profile area. The current session is required. OAuth-only accounts may have no password yet. The UI must treat "set a password" and "change the current password" as different cases, and it must not claim a password change succeeded for an account that has no password.

## Sessions

- The Supabase client persists the session across page reloads.
- The client refreshes the access token before it expires.
- If refresh fails, the frontend clears the session and sends the person to login.
- Logout calls Supabase sign-out and clears local session state.
- The API treats an expired or rejected access token as unauthenticated even if the browser still has a stale copy.
- If the API cannot fetch the project signing keys, it returns 503. That is not shown as a missing sign-in. The account page does not treat that failure as an empty workspace list.
- Logs and error responses never include passwords, access tokens, refresh tokens, authorization headers, or recovery tokens.

## Confirmation links

Supabase email links are single-use. With the default template, the message opens `https://<project>.supabase.co/auth/v1/verify` and then redirects to this site with a `code`. That code can be exchanged only in the browser that requested it, because the PKCE verifier stays in that browser. Opening the link on a phone while the site is `localhost` still consumes the link: the phone reaches Supabase, then cannot load `localhost`. A second open on the computer is rejected.

The account can already be confirmed after that first Supabase visit. Signing up again with the same email returns an empty `identities` array and does not send another message. The form must not say that a new message was sent in that case. Resend is a separate action. A rate limit or other failure must say that no message was sent.

For production, and for any device other than the one that requested the message, change the Supabase email templates to the token-hash form. Signup:

`{{ .SiteURL }}/auth/confirm?token_hash={{ .TokenHash }}&type=signup`

Recovery:

`{{ .SiteURL }}/reset-password?token_hash={{ .TokenHash }}&type=recovery`

`/auth/confirm` and `/reset-password` already accept `token_hash`. That path does not need the original browser. The dashboard template is not changed by this repository.

A successful password grant returns the session to the browser, then posts it to `/auth/session` on this site. That route checks the session with Supabase and sets the auth cookie on the redirect to `/account`. The cookie is not trusted from `document.cookie` alone, and the access token is not put in the redirect URL. If the browser keeps a small cookie but drops the session cookie, the sign-in page says the session was not kept. If a session cookie is present but Supabase does not accept it, the page says sign-in could not be verified. It does not return to a blank form.

## Protected routes

`/account` redirects unsigned visitors to `/login`. The API rejects `/me` and `/workspaces` without a valid access token. Health routes stay public.

## Testing checklist

The current result for each item is in [testing-status.md](testing-status.md). These checks are required before submission, on localhost and on production. A mocked Playwright run does not close an item.

- Register with email and password.
- Reject a duplicate registration in a controlled way.
- Log in with a correct password and reject a wrong password.
- Block or limit unverified users according to the chosen verification policy.
- Resend a verification email and complete verification from the link.
- Request a password reset, open a valid recovery link, and set a new password.
- Reject an expired recovery link and a reused recovery link.
- Change the password while signed in.
- Sign in with Google on localhost, including a cancelled consent screen.
- Sign in with GitHub on localhost, including a cancelled consent screen.
- Repeat the Google and GitHub flows on the production website.
- Reload the browser and confirm the session is still present.
- Confirm the access token refreshes without asking the person to log in again.
- Log out and confirm protected pages and API calls fail closed.
- Call the API with a missing token, an expired token, and a tampered token.
- Confirm a client-supplied user id cannot override the token subject.
- Confirm one user cannot read or modify another user's financial records.
- Confirm logs and responses do not contain passwords, tokens, or provider secrets.

## What exists today

`user_profiles.id` is the Supabase Auth user id and references `auth.users`. The table does not store passwords or session tokens. `workspaces.owner_id` references that profile. Row Level Security lets `authenticated` reach only its own rows. `GET` and `PUT /me` and the `/workspaces` routes use the verified token subject. The SQLAlchemy session still uses the `postgres` pooler role, which bypasses Row Level Security, so those routes filter by that subject in application code.

Google OAuth, GitHub OAuth, email delivery, and password recovery are wired to Supabase and have not been exercised against a real inbox or consent screen in this repository. Production redirect URLs are not configured. `frontend/.env.example` keeps the public Supabase names empty. A local untracked `frontend/.env.local` may hold the publishable key. Those names must never hold a database URL, service-role key, Gemini key, or OAuth client secret.

Frontend routes:

- `/login` and `/signup` for email and password.
- `/auth/callback` for Google and GitHub, with cancellation handled explicitly.
- `/forgot-password` and `/reset-password` for recovery.
- A protected application area that redirects unsigned visitors away.
- Safe validation of post-login redirects.

`/dev/shell` is a development layout preview and is not an authenticated route. Production returns 404 for it. Theme preference in `localStorage` is not an authentication session.
