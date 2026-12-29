# Spec: Terms, Privacy and Support Contact (`legal-pages`)

> Task 9 of `tasks/plan-report-block.md`, part of the `trust-and-safety` module in
> `SPEC-production-launch.md`. `SPEC.md` (closed-beta deployment) is unchanged.
> Status: **DRAFT: awaiting approval.**

## Objective

Before inviting people to watchd, publish Terms and a Privacy Policy, give users a way
to reach the owner, and record that each user agreed. App Store review of user-generated
content apps also expects published contact details and terms that forbid objectionable
content (verify the current wording of guideline 1.2 before submission).

**Users:** visitors (can read both pages), new users (must agree to sign up), existing
users (asked once), the owner (support contact, evidence of agreement).

**Out of scope:** legal review, cookie banners, data export tooling, moderation email and
runbook (Task 10), invite gating, server-side refusal of API calls from users who have not
agreed (the gate is in the app).

## Decisions

1. Existing users are **asked once**, on their next visit.
2. Agreement is stored on the server as **time and version**.
3. Sign-up gets a **second checkbox**, unticked, separate from the 16+ one:
   "I agree to the Terms and Privacy Policy", with both names linking to the pages.
4. The support contact is the owner's personal address **for now**. It comes from
   `EXPO_PUBLIC_SUPPORT_EMAIL` and is never written into the repo (the repo is public).
   It will still be visible to anyone using the app.
5. Operator name, country and jurisdiction are **filled in later**.

## Assumptions

- The app is called "watchd" in user-facing text (as in the nav bars).
- The version is the "last updated" date of the documents (`YYYY-MM-DD`). Both documents
  share one version. It changes only for changes users should agree to again.
- This builds on `feat/rate-limiting` (new endpoint gets a throttle scope).

## Behaviour

### Pages
- `/terms` and `/privacy`: readable signed in or out, on web and native, with a Back action.
- Text starts from `docs/legal/TERMS.md` and `PRIVACY.md`, moves into `frontend/src/legal/`
  so there is one copy, and the two Markdown drafts are then removed.
- Two edits to the drafts: drop the "invite-only" sentence until gating exists, and use
  "watchd" as the app name. The 24-hour report review commitment stays.

### Support contact
- "Contact support" (a `mailto:` link) in Settings and on the sign-in screen, and the
  address shown in both documents.
- If the variable is unset, the links are hidden, the documents say "contact address not
  configured", and nothing crashes.

### Sign-up
- The checkbox appears on all three account creation paths: `sign-up.tsx` (email and
  Google), `AccountSheet.tsx` (landing page, email and Google) and `choose-username.tsx`
  (new Google user). Create/Continue/Google stay disabled until both boxes are ticked.
- Following a link must not lose what the user typed, nor the pending log.
- The tick is held on the device for up to 24 hours and reported after sign-in, following
  `useAgeConfirmationSync`.
- Settings gets Terms and Privacy links; sign-in shows both.

### Existing users
- A signed-in user whose recorded version is missing or older than the current one, and who
  has no held tick waiting to be sent, sees a blocking prompt: links to both pages, an
  agree action, Sign out, and a way to delete the account instead.
- `/terms`, `/privacy` and account deletion stay reachable while blocked.
- It never flashes for someone who agreed during sign-up.
- If the profile cannot be loaded, the app does not block; it checks again next open.
- If saving agreement fails, the prompt stays and shows an error with retry.

### API

| Method and path | Behaviour |
|---|---|
| `POST /api/users/terms-acceptance/` `{version}` | Signed in only. `200 {terms_version, terms_accepted_at}`. `400` for a missing, malformed or future-dated version. A newer version updates both fields; the same or an older one changes nothing. Time is the server's. |
| `GET /api/users/profile` | Adds `terms_version` for the caller's own profile. |

Other users' profiles never expose either field. Limit: 10 per minute per user.

Schema: `Profile.terms_version` and `Profile.terms_accepted_at`, both nullable, one new
migration, no backfill.

## Tech stack

Django 5 / DRF, Expo SDK 57 / expo-router, Clerk. No new dependencies.

## Commands

```
cd backend && .venv/bin/python manage.py makemigrations users
cd backend && .venv/bin/python manage.py makemigrations --check
cd backend && .venv/bin/python manage.py test
cd backend && .venv/bin/python manage.py test movie_csv.test_terms_acceptance
cd frontend && npm test
cd frontend && npx tsc --noEmit && npm run lint && npx expo export --platform web
cd frontend && npx expo start --web
```

## Project structure

```
backend/users/models.py                     two Profile fields + migration
backend/movie_csv/views/api.py, urls/api.py TermsAcceptance endpoint
backend/movie_csv/serializers.py            own-profile field
backend/movie_csv/throttles.py, config/settings.py   throttle scope
backend/movie_csv/test_terms_acceptance.py  (new)
frontend/app/terms.tsx, privacy.tsx         thin public routes
frontend/src/legal/                         version, terms and privacy text
frontend/src/screens/LegalScreen.tsx        renders a document
frontend/src/components/TermsAgreement.tsx  checkbox
frontend/src/components/TermsGate.tsx       prompt for existing users
frontend/src/lib/termsAgreement.ts          held tick
frontend/src/hooks/useTermsSync.ts          report after sign-in
frontend/src/lib/support.ts                 reads EXPO_PUBLIC_SUPPORT_EMAIL
render.yaml, DEPLOY.md, frontend/.env.example   the variable (name only)
```

## Code style

Follow the age confirmation code: functional components, `@/` alias, theme tokens,
guarded storage, comments that say why.

```ts
// Read in one place. Unset is allowed (local dev), so callers must handle null.
export const SUPPORT_EMAIL: string | null =
  process.env.EXPO_PUBLIC_SUPPORT_EMAIL?.trim() || null;
```

## Testing strategy

Failing test first.

- **Backend** (`test_terms_acceptance.py`): records time and version; repeat and older
  version change nothing; newer updates; bad input 400; signed out refused; own profile
  includes the version, other profiles never do; throttled. Account deletion still passes.
- **Frontend** (jest, nearest `__tests__/`): each of the three sign-up paths stays disabled
  until both boxes are ticked; held tick is sent once and kept on failure; gate shows for a
  missing or old version, not for a current one, a held tick, a signed-out visitor or a
  failed profile load; both pages render signed out; support links hide when unset.
- **Manual, web:** open `/terms` and `/privacy` directly in a private window; sign up by
  email and by Google; sign in with an old account and agree. Native device pass is Task 11.

## Boundaries

- **Always:** keep the support address in env vars; start both checkboxes unticked; label
  the documents as the owner's, not as legal advice; run all gates before committing.
- **Ask first:** any schema change beyond the two fields above; new dependencies; bumping
  the version (it re-prompts everyone); committing, pushing, merging or running the
  migration against production; setting values in the Render dashboard.
- **Never:** commit the personal email address (including in tests, specs or examples);
  edit applied migrations; merge to `main` while the documents contain blanks (merging
  deploys, and users would be asked to agree to a draft); expose another user's agreement.

The `render.yaml` entry (`EXPO_PUBLIC_SUPPORT_EMAIL`, `sync: false`) and the one migration
are approved by approving this spec.

## Success criteria

1. `/terms` and `/privacy` load by direct URL on the web build while signed out.
2. No account can be created through the app without ticking both boxes.
3. After a new sign-up, the profile has a version and server time, with no extra prompt.
4. An existing account is prompted once, and not again after agreeing.
5. Settings and sign-in show a working support link when the variable is set.
6. A search of tracked files finds no personal email address.
7. Backend suite, `makemigrations --check`, `npm test`, `tsc --noEmit`, lint and the web
   export pass.

## Open questions (needed before release, not before building)

1. Operator name, country and governing law.
2. "Last updated" date, which is also the first version.
3. How long Render keeps logs on your plan.
4. Logs and comments are readable without an account, and the Privacy Policy says so. Is
   that intended?
5. Who reviews the text? A lawyer is advisable before a public launch.
