# Spec: API rate limiting and public-write lockdown

Status: draft for review. SPEC.md is the deployment spec, so this lives beside it.

## Objective

Protect the Django/DRF API from floods and abuse during the closed beta, without bothering real testers.

Today only `POST /api/search/` is limited (30 per IP per minute, hand-rolled in `movie_csv/views/api.py:395`). Every other endpoint has no limit, and two public endpoints accept writes from signed-out visitors:

- `VideoEssays` (`ListCreateAPIView`, `AllowAny`) lets anyone create video essay rows.
- `CollectionList` (`ListCreateAPIView`, `AllowAny`) lets anyone POST a collection. `perform_create` saves `owner=request.user`, which is an `AnonymousUser` when signed out, so that request errors instead of being refused cleanly.

Users: closed-beta testers (real users, must never notice the limits) and anyone hitting the public API directly (what we guard against).

Success looks like: a flood from one IP gets 429s before it can exhaust the single free-tier instance's 4 threads, signed-out visitors cannot write, and normal use of the app never trips a limit.

## Decisions (from the review)

1. **Public writes require sign-in.** `VideoEssays` and `CollectionList` keep public reads and require `IsAuthenticated` for POST. Confirmed no frontend code posts to either signed out: the app's `createVideoEssay` and collection calls all pass a Clerk token, and the signed-out home screen only calls `GET /VideoEssays/popular/`, `POST /search/` and the database search.
2. **Generous limits.** Anonymous 60 per minute per IP, signed-in 300 per minute per user.
3. **In-memory counters for the beta.** No `REDIS_URL` in production, so DRF throttles use the existing `LocMemCache`. Counters are per process and reset on restart or deploy. Redis (Render Key Value, about $10 a month) is the documented upgrade, see Boundaries.

## Tech stack

Django, DRF 3.16 (`rest_framework.throttling`), Django cache (`LocMemCache`, or `django-redis` when `REDIS_URL` is set), Render free web service (1 instance, gunicorn with 4 threads).

## Commands

```
cd backend
python manage.py test                                 # full suite
python manage.py test movie_csv.test_rate_limiting    # this feature's tests
python manage.py test movie_csv.test_search_routes    # existing search limiter must still pass
python manage.py check --deploy
```

Frontend, only if the 429 handling task is built:

```
cd frontend
npx jest src/api src/screens
npx tsc --noEmit
```

## Project structure

```
backend/config/settings.py                 REST_FRAMEWORK throttle classes and rates
backend/movie_csv/throttles.py             (new) custom throttle classes
backend/movie_csv/views/api.py             permissions on VideoEssays and CollectionList, scoped throttles
backend/movie_csv/test_rate_limiting.py    (new) one file for this concern
backend/movie_csv/test_public_writes.py    (new) signed-out POSTs are refused
frontend/src/api/client.ts                 (maybe) readable message for a 429
DEPLOY.md                                  note the limits and the Redis upgrade path
```

## Design

**Default throttles** in `REST_FRAMEWORK`:

```python
"DEFAULT_THROTTLE_CLASSES": [
    "movie_csv.throttles.ClientIPAnonThrottle",   # anonymous: keyed by client IP
    "rest_framework.throttling.UserRateThrottle", # signed in: keyed by user id
],
"DEFAULT_THROTTLE_RATES": {
    "anon": "60/min",
    "user": "300/min",
},
```

- `ClientIPAnonThrottle` subclasses `AnonRateThrottle` and takes its key from the same last-`X-Forwarded-For` rule as `_client_ip` in `views/api.py`. DRF's default uses the first entry, which a client can spoof. Reuse one helper for both so the search limiter and DRF agree on who the client is (move `_client_ip` to `throttles.py` and import it back).
- `NUM_PROXIES` is not used: it assumes a fixed proxy count, and the last-entry rule is already tested.

**Stricter scopes** where abuse is cheapest or costliest, via `throttle_scope` on the view:

| Scope | Rate | Applies to |
|---|---|---|
| `writes` | 30/min per user | `POST` on logs, collections, comments, follows |
| `age_confirmation` | 10/min per user | `POST /users/age-confirmation/` |

**Search stays as it is.** `youtube_search` is a plain Django view and keeps its own limiter (30 per IP per minute, covered by existing tests). This spec does not change it. Its 429 body (`{"error": "rate limit exceeded"}`) differs from DRF's (`{"detail": "Request was throttled. Expected available in N seconds."}`); both are 429, and the frontend already treats 429 as "try again in a minute".

**Public writes.** `VideoEssays` and `CollectionList` use a small permission, `IsAuthenticatedOrReadOnly`. `CollectionList.perform_create` no longer sees an anonymous user.

## Code style

Match the surrounding Django code: plain classes, comments that say why, one test file per concern. Example of the target shape:

```python
class ClientIPAnonThrottle(AnonRateThrottle):
    # Key on the last X-Forwarded-For entry, the one Render's proxy appended.
    # Earlier entries are client-supplied and spoofable.
    def get_ident(self, request):
        return client_ip(request)
```

## Testing strategy

Django `TestCase` with DRF `APIRequestFactory` / `APIClient`. Each test clears the cache in `setUp` so counters never leak between tests, and lowers the rate with `override_settings(REST_FRAMEWORK={...})` or `patch.object(Throttle, "THROTTLE_RATES", ...)` so a test makes 3 requests, not 61.

`test_rate_limiting.py`:

- anonymous requests over the limit get 429 with a `Retry-After` header, requests under it do not
- the limit is per IP: a second IP is unaffected
- a spoofed first `X-Forwarded-For` entry does not change the key (last entry wins)
- a signed-in user gets the higher limit and is keyed by user, not IP (two users on one IP do not share a counter)
- the `writes` scope blocks the 31st write in a minute but not reads
- the search endpoint's existing 30/min behaviour is unchanged

`test_public_writes.py`:

- signed-out `POST /VideoEssays/` and `POST /collections/` return 401 (or 403 as DRF decides), and create no rows
- signed-out `GET` on both still returns 200
- signed-in `POST` still works

Gate: full `python manage.py test` passes and `manage.py check --deploy` is clean.

## Tasks (build order)

Single capability, so no capability map. Vertical slices, each with its tests and its own commit:

1. **T1 Lock public writes.** Tests first (signed-out POSTs refused), then permissions on `VideoEssays` and `CollectionList`. Smallest change, removes the real hole.
2. **T2 Client IP helper.** Move `_client_ip` into `movie_csv/throttles.py` with `ClientIPAnonThrottle`; search keeps working. No behaviour change yet.
3. **T3 Default throttles.** Add the settings and rates (60 and 300 per minute) with tests.
4. **T4 Scoped write limits.** `writes` and `age_confirmation` scopes with tests.
5. **T5 Frontend 429 message (optional).** A readable "Too many requests, try again in a minute" when any API call returns 429. Only if the feed or sidebar surfaces a raw error today; check before building.
6. **T6 Docs.** DEPLOY.md: the limits, that they reset on deploy, and the Redis upgrade steps.

## Success criteria

- Anonymous clients get 429 after 60 requests in a minute; signed-in users after 300; both with `Retry-After`.
- Normal use never trips a limit: loading the feed, sidebar and a log flow stays well under 300 requests a minute per user (check in the browser network panel during T3).
- Signed-out `POST` to `VideoEssays` and `collections` is refused and creates nothing.
- Search keeps its own limiter and its existing tests pass.
- Full backend suite green, `check --deploy` clean.

## Boundaries

Always:
- Write the failing test first, and run the full backend suite before each commit.
- Clear the cache in tests that touch throttles.
- Key on the last `X-Forwarded-For` entry, never the first.

Ask first:
- Changing the rates after launch feedback, or adding Redis (`REDIS_URL`, about $10 a month).
- Adding a dependency such as `django-ratelimit`.
- Throttling Clerk or webhook-style endpoints.

Never:
- Throttle by a client-supplied header or any value the client can spoof.
- Remove the existing search limiter or its tests.
- Edit applied migrations (none are needed here).
- Push to `v2` without asking: both Render services deploy from it.

## Open questions

1. Rate-limit state resets on every deploy and restart. Fine for the beta, but a patient attacker can reset it by waiting for a deploy. Accept, or add Redis before the public launch?
2. A single free-tier instance can still be saturated by requests that are individually under the limit, for example from many IPs. Cloudflare or Render's network-level protection is the real answer and is out of scope here. Worth a line in `SPEC-production-launch.md`?
3. Some endpoints are routed twice, for example `VideoEssays/` and `fetch/` both use `VideoEssays`. Both pick up the change, but a cleanup of duplicate routes is a separate task.
