# [MFA] Add rate limiting to the MFA authentication endpoint

**Type:** AFK  
**Severity:** 🟠 HIGH  
**Blocked by:** None — can start immediately

---

## What to build

The MFA challenge view (`/mfa/auth/<method>/`) has no rate limiting. An attacker who has stolen or guessed a user's password can submit unlimited TOTP code guesses. Since a 6-digit TOTP has 1,000,000 possible values and typically ±1 window is valid (3 valid codes per 30-second period), a brute-force attack is feasible over several hours.

The project already has a working rate-limiting infrastructure (`core/ratelimiters.py`, `core/api_security.py`). This issue extends it to the MFA auth endpoint.

Create a `RateLimitedMFAAuthView` that subclasses `MFAAuthView` and increments a session-based failure counter on every failed TOTP/recovery attempt. After a configurable threshold (e.g., 5 failed attempts), lock out further attempts for the session and redirect the user to an error page or back to the login page with a message.

Use the `mfa/auth/` URL pattern to point to this new subclassed view instead of the raw `MFAAuthView`.

The rate limiter should:
- Track failures per session key (not just IP, since the attacker has the session from the login step)
- Reset the counter on successful MFA completion
- Store the lockout expiry in the session or cache with a configurable window (default: 15 minutes)
- Return an appropriate 429-like response or redirect with a user-facing message on lockout

## Acceptance criteria

- [ ] A new `RateLimitedMFAAuthView` class exists (in `core/views.py` or a dedicated module)
- [ ] After 5 consecutive failed MFA attempts, further POSTs to `/mfa/auth/<method>/` are rejected
- [ ] A lockout message is shown to the user
- [ ] Successful MFA completion resets the failure counter
- [ ] The rate limit threshold and lockout duration are configurable via Django settings
- [ ] The URL pattern in `core/urls.py` uses `RateLimitedMFAAuthView` instead of `MFAAuthView`
- [ ] Existing passing tests remain green

## Blocked by

None — can start immediately
