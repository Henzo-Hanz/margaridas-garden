## Parent issue

Reported during QA session

## What's wrong

The `LoginSessionMiddleware` that tracks user session activity has two problems:

1. **No session key correlation** — The `LoginSession` model has no field to store the Django session key, so the middleware cannot identify which `LoginSession` record belongs to the current request.

2. **User-agent-based filtering** — The middleware filters `LoginSession` records by `(user, user_agent)` instead of by session. This means all sessions sharing the same browser/OS (same user-agent string) have their `last_activity` timestamp updated simultaneously on every request.

If a user logs in twice from the same browser (e.g., two tabs, or two different accounts), the most recent session activity pollutes the other session's timestamp, making it impossible to distinguish which session was actually active.

## What I expected

Each `LoginSession` record should be uniquely associated with the Django session that created it, and only that session's `last_activity` should be updated on each request. The profile page should show accurate per-session activity timestamps.

## Steps to reproduce

1. Log in as a user from Chrome browser
2. Note the `logged_in_at` and `last_activity` timestamps on `/meu_perfil/`
3. Wait a few minutes, then make any request (refresh any page)
4. The `last_activity` is updated for ALL sessions from that browser, not just the current one
5. Open another browser and log in as the same user — the first session's `last_activity` stops updating

## Additional context

The fix would require adding a `session_key` field to the `LoginSession` model (populated at login time from `request.session.session_key`), then filtering by that key in the middleware instead of by user-agent. The `record_login` method in `models.py` already has access to `request` but doesn't store the session key.

This issue has limited practical impact because the "last activity" shown on the profile page is only informational — it doesn't gate any security decisions. But it means the displayed activity timestamps can be misleading.
