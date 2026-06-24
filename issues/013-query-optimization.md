# [Performance] Query optimization — N+1 patterns and redundant database hits

## What's wrong

Several code paths make redundant or N+1 database queries, causing unnecessary latency on page loads, especially on Vercel serverless where database connections are cold more frequently.

**Identified hotspots:**

1. **MFA nudge context processor queries MFA keys on every authenticated page** — The `mfa_nudge` context processor runs `MFAKey.objects.filter(user=request.user).exists()` on every single authenticated page render (dashboard, garden, treasury, temas, meu_perfil). This is a database hit that could be cached per-session.

2. **Trusted device check queries on every login** — The `TrustedDevice.is_trusted()` classmethod queries the database on every login form submission, including users who have no trusted devices and will never have any.

3. **No prefetching of related objects in views** — The `meu_perfil` view renders trusted devices with no prefetching or select_related on the User object.

4. **Treasury analytics endpoints re-query expense/income parents on every call** — Analytics endpoints query `_expense_parents()` and `_income_parents()` on every request, which themselves filter by `installment_number=1`. Multiple analytics endpoints are called by the frontend on page load, each making independent queries.

5. **`NoKeyCheckinView` queries MFA keys twice** — Once in the GET method (`MFAKey.objects.filter(user=user).exists()`) and again if the user has keys, when it redirects to `/mfa/auth/TOTP/`.

6. **`OAuth2CheckinView` queries `TrustedDevice.is_trusted()` then `MFAKey.objects.filter()` sequentially** — Two back-to-back database queries that could be batched or cached.

## What I expected

Page loads should minimize database round-trips:
- The MFA nudge context processor result should be cached per session (e.g. in `request.session`) to avoid querying MFA keys on every page.
- `TrustedDevice.is_trusted()` should use a lightweight cache layer.
- Analytics endpoints should share a cached snapshot of expense/income data within the same request.
- Related model instances should use `select_related` or `prefetch_related` where applicable.

## Steps to reproduce

1. Enable SQL query logging (`DEBUG=True` with `django.db.backends` logger).
2. Log in and navigate to `/dashboard/`.
3. Observe the number of database queries made just for the MFA nudge check and profile sidebar.
4. Navigate to `/treasury/` with the DevTools Network tab open.
5. Observe multiple parallel analytics API calls, each making its own set of installment expansion queries.
6. Count the total queries — many are redundant and could be consolidated.

## Additional context

The DatabaseCache backend (PostgreSQL via Supabase) means every cache hit also touches the database. For the rate limiter this is acceptable, but for high-frequency checks like the nudge context processor, a session-based cache would avoid unnecessary DB hits entirely. The `mfa_nudge` context processor could store its result in `request.session['mfa_nudge_type']` and only re-check once per session.
