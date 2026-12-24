# LedgerGuard after sign-in

Design review only. The routing repairs and minimal first-workspace form are implemented. The visual concepts remain separate from the app.

## Journey

Email sign-in, Google and GitHub share the same destination policy. A valid protected path wins over the default /app. The allowed paths include run details. Arbitrary query strings, external URLs, auth routes and unknown paths fall back to /app. Confirmation enters /app. Recovery stays on /reset-password. The old /account bookmark leads to Overview. Settings remains available from the profile menu.

The app checks the session and loads owned workspaces. An empty list opens setup in place, retaining the requested page. A failed lookup offers retry. Settings and benchmarks can open without a workspace. Setup requests a company or team name and uses the current creation endpoint only on submission. It loads the profile first and initializes it only on a missing profile. One workspace opens directly. With several, the app uses the last selection on this browser if still owned, otherwise the first returned workspace. The header selector remains available. Switching from run details returns to the runs list.

Proposed first visit after setup — one upload action, supported formats and a plain explanation of when reviews appear. Once activity exists, replace the introduction with exceptions requiring attention, latest runs and decisions. Never display example balances or sample decisions in a live workspace.

## Page audit

Based on the current working tree, including uncommitted changes. The authentication shell and parts of the workspace have already been restyled. The most visible mismatch was the standalone Account screen and the account controls it shared with Settings.

| Surface | Current state | Proposed change after approval |
| --- | --- | --- |
| Sign in | New light AuthShell, provider marks and payment illustration | Keep the split layout and use frosted glass only over the illustration. Keep form text opaque. |
| Create account | Same shell, longer form, resend feedback | Place the length rule beside the field. Give the confirmation action a distinct success state without implying delivery. |
| Forgot password | Shared shell with request feedback | Retain neutral feedback, resend timing and a clear way back. |
| Reset password | Shared shell, checking and invalid-link states | Keep the form stable as verification finishes. Offer a fresh link on failure. |
| Email confirmation | Redirect handler and login messages, no independent screen | Reuse the same shell for pending and expired states. No extra stop on success. |
| Account and application settings | Old standalone route now redirects. AccountPanel retains older stacked controls. | Group profile, eligible password controls, workspaces and session actions. Keep logout easy to find. |
| Onboarding | Functional single-field setup inside the workspace shell | Focused panel with the shield and one action. Hide irrelevant workspace controls during setup. |
| Workspace selection | Native header select, per-user preference | Keep keyboard support, show active workspace and provide more room for long names. |
| Overview | Restyled metrics, decision breakdown and activity | Introduce the empty state in the mockups. Retain compact working views for populated accounts. |
| New reconciliation | Shared shell, operational upload form | Show file state and validation beside each input. Preserve errors during correction. |
| Runs and detail | List, tabbed detail and evidence | Prioritize status, run identifier and outstanding review. Keep tab selection visible on narrow screens. |
| Transactions | Source records tab within run detail, no separate route | Right-align amounts with tabular numerals. Keep source, direction and reference together on mobile. |
| Agent activity | Shared shell and execution events | Group related steps by run and distinguish waiting from failure. |
| Human review | Existing queue and evidence controls | Put evidence before the decision, with explicit pending and submitted states. |
| Resilience Lab | Operational lab in shared shell | Separate simulated cases from run events with visible labels. |
| Benchmarks | Existing comparison view | Keep dataset context and measured results together. Distinguish unavailable results from zero. |
| Audit logs | Shared shell and event list | Align timestamps and preserve readable event detail on mobile. |

## Visual system

Use the existing monochrome shield and Inter Tight headings with regular-weight body text. Use 14–16 px controls, 12–13 px metadata and tabular numerals. The public site and auth stay light. The workspace keeps independent themes. Light uses mist #F4F6F5, white panels and ink #141D1E. Dark uses #101516, raised #192122 surfaces and #F1F6F5 text. Mint marks selected items. Pair status colors with labels and icons. Verify contrast separately in both themes.

Use an 8 px spacing grid with 4 px adjustments, 1 px borders, 12 px fields, larger grouped panels and a single high-contrast primary action per task. Reuse the existing icon library. Keep tables opaque. Use 140–180 ms opacity and transform transitions with reduced-motion support. Reserve skeleton space while loading, replace failed regions with actionable retries and never infer empty results from a failed request.

The desktop study explores compact primary navigation with secondary tools under More. Compare it with the existing collapsible sidebar before replacing navigation. Mobile uses a drawer, a persistent workspace control, 44 px targets and stacked record details. The mockups are static views of proposed empty states. Workspace and avatar controls are placeholders.

## Implementation order after approval

1. Align shared typography, focus rings, control states and light/dark tokens. Apply them to authentication, setup and Settings first.
2. Refine shell navigation, workspace switching and the empty dashboard. Test keyboard use, long names and narrow screens.
3. Apply the same controls to uploads, runs, records and review. Regression-test submission, retry and workspace changes.
4. Finish activity, resilience, benchmarks and audit. Check Chromium and WebKit at 320, 390, 768 and 1440 px in both workspace themes, including reduced motion. Track provider consent and inbox checks separately.
