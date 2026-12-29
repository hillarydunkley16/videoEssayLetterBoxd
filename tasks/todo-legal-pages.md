# Terms, Privacy and Support Contact: Task List

Plan: `tasks/plan-legal-pages.md`. Spec: `SPEC-legal-pages.md`.
Failing test first; each task ends with its Verify step. Never write the personal email into any tracked file.

## Phase 1: Foundations (T1, T2, T3 can go in any order)
- [ ] T1: `Profile.terms_version` and `terms_accepted_at`, migration, `POST /api/users/terms-acceptance/`, own-profile `terms_version`, `terms_acceptance` throttle (10/min)
  - Acceptance: records server time and version; same or older version changes nothing; newer updates; missing, malformed or future version is 400; signed out refused; own profile has the field, `ProfileDetailById` never does; 11th call in a minute is 429
  - Verify: `python manage.py test movie_csv.test_terms_acceptance`; `makemigrations --check`; full suite (also update `test_configured_rates`)
  - Files: `users/models.py`, migration, `movie_csv/views/api.py`, `urls/api.py`, `serializers.py`, `throttles.py`, `config/settings.py`, test
- [ ] T2: Support contact plumbing
  - Acceptance: `src/lib/support.ts` returns the address or null; name in `frontend/.env.example`, `render.yaml` (`sync: false`) and `DEPLOY.md`; no address in tracked files
  - Verify: jest for set and unset; `python manage.py test movie_csv.test_render_blueprint`; `git grep` finds no address
  - Files: `src/lib/support.ts`, test, `.env.example`, `render.yaml`, `DEPLOY.md`
- [ ] T3: Legal text and public pages
  - Acceptance: `/terms` and `/privacy` render signed out on web and native with Back; document version constant exported; `docs/legal/` removed
  - Verify: jest renders both; `expo export --platform web`, then open both URLs directly
  - Files: `src/legal/*`, `src/screens/LegalScreen.tsx`, `app/terms.tsx`, `app/privacy.tsx`, tests

## Phase 2: Links
- [ ] T4: Settings rows (Terms, Privacy, Contact support) and sign-in links
  - Acceptance: rows navigate; support entries absent when unset
  - Verify: jest on `SettingsScreen` and `sign-in`; manual on web
  - Files: `SettingsScreen.tsx`, `app/(auth)/sign-in.tsx`, tests

**Checkpoint A: backend suite green, pages and links work on web with and without the env var.**

## Phase 3: Agreement at sign-up
- [ ] T5: Held tick and report after sign-in
  - Acceptance: tick stored 24h, sent once after sign-in, cleared only on success, kept on failure
  - Verify: jest mirroring the age-confirmation tests
  - Files: `src/lib/termsAgreement.ts`, `src/hooks/useTermsSync.ts`, `src/api/users.ts`, `app/_layout.tsx`, tests
- [ ] T6: `TermsAgreement` checkbox on `sign-up.tsx`, `AccountSheet.tsx`, `choose-username.tsx`
  - Acceptance: unticked by default; Google, email create and Continue stay disabled until both ticks on every path; links open the pages and return without losing input or the pending log
  - Verify: jest per path; manual on web for all three
  - Files: `TermsAgreement.tsx`, the three screens, tests

**Checkpoint B: no account can be created without both ticks.**

## Phase 4: Existing users and release
- [ ] T7: Edit the text: remove "invite-only", use "watchd"
  - Acceptance: unchanged 24-hour commitment; placeholders still marked
  - Verify: read-through
- [ ] T8: `TermsGate` for existing users
  - Acceptance: shown for missing or older version with no held tick; not for current version, signed out, held tick, or failed profile load; `/terms`, `/privacy`, account deletion reachable; agree failure shows an error and retry; never flashes after sign-up
  - Verify: jest for each case and the sign-up sequence
  - Files: `TermsGate.tsx`, `app/_layout.tsx`, tests
- [ ] T9: `DEPLOY.md` section (variable, version bump procedure, deploy order); statuses updated; final gates
  - Acceptance: backend suite, `makemigrations --check`, `npm test`, `tsc --noEmit`, lint, web export pass; `git grep` for the address is empty
  - Verify: run each; manual web pass (direct URLs, email and Google sign-up, old account prompt)

**Checkpoint C (release gate): all gates pass, manual web pass recorded here, owner has filled the placeholders (operator, country, law, date, log retention).**

## Open items
- Owner: operator name, country, governing law, "last updated" date, Render log retention, lawyer review.
- Set `EXPO_PUBLIC_SUPPORT_EMAIL` in `frontend/.env` and in the Render dashboard.
