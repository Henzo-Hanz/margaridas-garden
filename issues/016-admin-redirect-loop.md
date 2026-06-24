# [Admin] Infinite redirect loop on admin URL causing error 310 (too many redirects)

## What's wrong

The admin URL path produces an infinite redirect loop. When a user (or crawler) visits the admin URL in certain conditions, the server responds with a redirect that points back to the same URL or to another URL that redirects back, creating an infinite chain. The browser eventually stops with "ERR_TOO_MANY_REDIRECTS" (error 310).

The admin routing is split into three paths:
- `/admin/` → `admin_honeypot` (fake admin, traps bots)
- `<current_secret>/` → real admin URL (derived from `SECRET_KEY`)
- `<previous_secret>/` → real admin URL (grace period for rotated keys)

The redirect loop likely occurs when:
- The admin URL secret doesn't match what the admin site expects for authentication redirects.
- A middleware or view redirects unauthenticated users to the login page, but the login page then redirects back to the same protected admin URL without progressing the auth state.
- The honeypot admin at `/admin/` may be redirecting authenticated admin users in a loop.

## What I expected

All admin URLs should serve content or return a clear error. No URL path should produce a redirect chain longer than 1 hop. Specifically:
- `/admin/` should either serve the honeypot login or return 404 silently — never redirect.
- `<current_secret>/` should serve the real admin login page for unauthenticated users, then redirect to the dashboard or admin index after login — never loop back to itself.
- `<previous_secret>/` should behave identically to `<current_secret>/`.

## Steps to reproduce

1. Navigate to `/admin/` or the real admin URL (with the secret path) in a browser.
2. The browser loads indefinitely or shows "ERR_TOO_MANY_REDIRECTS".
3. Check the Network tab — a chain of 302 or 301 redirects is visible.
4. The final URL in the chain is the same as (or cycles between) 2–3 URLs.

## Additional context

The admin URL rotation generates the secret from `SECRET_KEY`, and the URL patterns register both a `current_secret` and `previous_secret` path. If the secret derivation produces a value that conflicts with other URL patterns, or if `SECURE_SSL_REDIRECT` + `SECURE_PROXY_SSL_HEADER` cause a redirect loop (HTTP→HTTPS→HTTP), the infinite chain can occur. The `admin_honeypot` at `/admin/` may also contribute if it attempts to redirect bots in a loop.
