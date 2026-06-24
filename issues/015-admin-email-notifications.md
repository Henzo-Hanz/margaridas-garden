# [Admin] Email notifications — duplication risk, poor formatting, and missing context

## What's wrong

Admin email notifications (`notify_error` and `init_admin_email`) have three problems:

**1. Duplication risk when cache fails** — `notify_error` relies on a DatabaseCache debounce key (`notify_error_debounce:{error_type}`) to prevent sending the same error email within 5 minutes. If the cache is unavailable or fails (e.g. cold start, cache table not yet created, rate limit on the database), every occurrence of the error sends a separate email. In a serverless environment with frequent cold starts, a recurring error can generate dozens of identical emails.

**2. Poor email formatting** — Both `notify_error` and `init_admin_email` generate plain-text emails. The `notify_error` format is a bare key=value dump with no subject-line categorization, no severity indicator, and no timestamp in an easy-to-read format. The `init_admin_email` email uses `settings.TIME_NOW()` for the timestamp and `settings.DEBUG` for the debug flag, but lacks useful context like the Vercel deployment ID or the specific admin URL.

**3. `ErrorNotificationMiddleware` is commented out** — The middleware is not active in production (line 98 of settings.py: `#'utils.midlewares.ErrorNotificationMiddleware'`), so HTTP 500 errors and unhandled exceptions are never automatically reported to the admin. Only explicit `notify_error()` calls in views produce notifications.

## What I expected

1. Cache failures should not produce email floods. A secondary debounce mechanism (e.g. in-memory set or a simple timestamp file) should back up the cache-based debounce.
2. Admin notification emails should be well-formatted with severity, timestamp, and a clear subject line. HTML formatting would improve readability.
3. The `ErrorNotificationMiddleware` should be enabled in production, with the wrong import path fixed first (see issue #018).

## Steps to reproduce

**For duplication:**
1. In a production environment, trigger multiple instances of the same error within 5 minutes (e.g. by making API calls that hit rate limits).
2. If the cache is cold or under load, observe multiple identical error emails arriving at the admin inbox.

**For middleware gap:**
1. In production (`DEBUG=False`), cause an unhandled exception on any page (e.g. by visiting a route with invalid parameters that triggers a crash).
2. No email notification is sent — the error is only logged to the console.

## Additional context

The `notify_error` function has a fallback `except Exception` that logs the email failure but does not prevent the error from being re-raised (in the middleware path) or ignored (in the explicit path). The `ErrorNotificationMiddleware.__call__` catches exceptions, calls `notify_error`, then re-raises them — this is correct behavior, but since the middleware is commented out, it never runs.
