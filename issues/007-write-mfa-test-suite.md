# [MFA] Write MFA test suite — full coverage of authentication and management flow

**Type:** AFK  
**Severity:** 🟡 MEDIUM  
**Blocked by:** #001 — Fix MFA URL configuration, #002 — Enable MFA enforce middleware

---

## What to build

Add a `MFAFlowTest` (and related test classes) to `core/tests.py` covering the complete MFA lifecycle end-to-end. Currently zero MFA tests exist across 2006 lines of tests — all MFA bugs went undetected by the test suite.

The test suite should cover at minimum:

**Authentication guard tests:**
- Unauthenticated `GET /mfa/` redirects to login
- Unauthenticated `GET /mfa/create/TOTP/` redirects to login
- Unauthenticated `GET /mfa/delete/<pk>/` redirects to login
- Authenticated user `GET /mfa/` returns 200 with `mfa/mfakey_list.html` template
- Semi-authenticated user (post-password, pre-MFA) `GET /mfa/auth/TOTP/` returns 200

**Optional MFA / skip flow tests:**
- User with MFA key who clicks "Pular" is redirected to dashboard with `mfa_skipped = True` in session
- User who skipped MFA sees the âmbar warning banner on dashboard
- User who completes MFA correctly does NOT have `mfa_skipped` in session

**TOTP flow tests:**
- Correct TOTP code → redirected to `LOGIN_REDIRECT_URL`
- Incorrect TOTP code → stays on `/mfa/auth/TOTP/` with error message
- Rate limiting: after 5 failed attempts, further attempts are rejected

**Management tests:**
- User can list their own MFA keys
- User cannot delete another user's MFA key (ownership check)
- MFA key creation requires full authentication

**Redirect tests:**
- Already-authenticated user visiting `/login/` is redirected (not shown the form)
- `next` parameter is preserved through the full credential + MFA flow

## Acceptance criteria

- [ ] `MFAFlowTest` test class exists in `core/tests.py` (or a dedicated `core/tests_mfa.py`)
- [ ] All scenarios listed above have at least one passing test
- [ ] `python manage.py test core` passes with all new tests green
- [ ] No existing tests are broken by the new test class

## Blocked by

- [#001 — Fix MFA URL configuration](001-fix-mfa-url-configuration.md)
- [#002 — Enable MFA enforce middleware](002-enable-mfa-enforce-middleware.md)
