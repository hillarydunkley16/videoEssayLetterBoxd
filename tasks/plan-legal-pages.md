# Plan: Terms, Privacy and Support Contact

Spec: `SPEC-legal-pages.md` (approved). Task list: `tasks/todo-legal-pages.md`.
Branch: cut from `feat/rate-limiting` once that work is committed (new endpoint reuses its throttle module).
Python: `backend/.venv/bin/python`.

## Dependency graph

```
T1 backend field + endpoint ──┐
                              ├─> T5 held tick + report after sign-in ─> T6 checkbox on 3 sign-up paths ─> T8 gate for existing users
T2 support.ts + env wiring ───┤                                                                              │
T3 legal text + public pages ─┴─> T4 Settings + sign-in links                                                 └─> T9 docs, device pass
T7 text edits (placeholders) runs alongside T3, must finish before merge to main
```

T1, T2 and T3 are independent. T4 needs T2 and T3. T5 needs T1. T6 needs T3 and T5. T8 needs T1, T3 and T5.

## Slices

1. **T1 Backend** (S, ~5 files): two `Profile` fields and one migration; `POST /api/users/terms-acceptance/`; `terms_version` on the caller's own profile only; throttle scope `terms_acceptance` 10/min. Highest risk is leaking the field on other profiles, so the test for that comes first.
2. **T2 Support contact** (S): `src/lib/support.ts`, `.env.example` name only, `render.yaml` `sync: false` entry, `DEPLOY.md` table row, update `test_render_blueprint` if it lists env vars. Owner then sets the value in `frontend/.env` (gitignored) and in the Render dashboard.
3. **T3 Pages** (M): move the drafts into `src/legal/` (version constant plus two documents as data), `LegalScreen`, routes `terms` and `privacy`, then delete `docs/legal/*.md`. Check the web build serves `/terms` by direct URL.
4. **T4 Links** (S): Settings rows (Terms, Privacy, Contact support), sign-in links. Support rows hidden when unset.
5. **T5 Held tick** (S): `termsAgreement.ts` and `useTermsSync` mirroring the age versions, mounted next to `useAgeConfirmationSync`; `recordTermsAcceptance` in `src/api/users.ts`.
6. **T6 Checkbox** (M): `TermsAgreement` component; add to `sign-up.tsx`, `AccountSheet.tsx` (also gates `EmailSignUpSteps` entry) and `choose-username.tsx`; every create/Google control needs both ticks.
7. **T7 Text edits** (S): drop the invite-only sentence, use "watchd", keep the 24-hour line. Blanks stay as `[BRACKETS]`.
8. **T8 Gate** (M): `TermsGate` mounted in `_layout.tsx`; reads own profile `terms_version`; rules from the spec (no flash after sign-up, fail open, exempt `/terms`, `/privacy` and account deletion).
9. **T9 Docs and verification** (S): `DEPLOY.md` section, spec/plan status, web manual pass, final gates.

## Checkpoints

- **After T1:** backend suite green, `makemigrations --check` clean.
- **After T4:** pages and links work on web with and without the env var.
- **After T6:** a new account cannot be created through any path without both ticks.
- **After T8 (release gate):** all gates pass, manual web pass done, placeholders filled.

## Risks

| Risk | Mitigation |
|---|---|
| Gate flashes for a user who just agreed at sign-up | Gate waits for the held-tick sync to finish; jest test for the sequence |
| Gate locks everyone out when the profile call fails | Fail open; test |
| Terms link on sign-up loses typed form data or the pending log | Open the page as a normal route push and return with back; manual check on all three paths |
| Own-profile field leaks via `ProfileDetailById` | Field added only for the owner in the serializer; test on both endpoints |
| Blank placeholders deployed | Merge to `main` is blocked until filled (spec boundary); grep for `\[` placeholders in `src/legal/` before merge |
| Personal email committed | Env only; final grep of tracked files for the address |
| Frontend deploys before backend | Backend accepts the call first (deploy order in DEPLOY.md); the gate fails open |

## Decisions log

- Version string is the last-updated date, e.g. `2026-12-15`; the same constant is exported from `src/legal/`.
- Backend accepts any well-formed, non-future version rather than hard-coding the current one, so the two services need no lockstep deploy.
