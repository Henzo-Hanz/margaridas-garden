# [MFA] Fix MFA URL configuration — `@public` placement and empty `template_name`

**Type:** AFK  
**Severity:** 🔴 CRITICAL  
**Blocked by:** None — can start immediately

---

## What to build

Fix two critical misconfigurations in `core/urls.py` inside the `mfa_patterns` list that make the MFA management page completely broken and expose MFA key management to unauthenticated users.

**Problem 1 — `template_name=''`:**  
`MFAListView` is instantiated with `template_name=''` (empty string). Django's template loader raises `TemplateDoesNotExist` with an empty path on every visit to `/mfa/`, resulting in a 500 error. The correct template (`mfa/mfakey_list.html`) exists and is fully implemented — it just isn't referenced.

**Problem 2 — `@public` on the wrong views:**  
The `public()` decorator from `django-mfa2` marks a route as accessible in the pre-MFA semi-authenticated state (i.e., the user has passed the password step but not yet the MFA challenge). It is currently applied to `MFAListView`, `MFADeleteView`, and `MFACreateView` — the management views that must require full authentication. It is **not** applied to `MFAAuthView`, which is the one view that legitimately needs it. This is backwards.

As a consequence, an attacker who knows a user's password can:
1. Log in with credentials only.
2. Navigate to `/mfa/create/TOTP/` to register a new MFA key under the victim account.
3. Use that key to pass the MFA challenge and take over the account.

The fix moves `public()` exclusively to `MFAAuthView` and removes it from the management views, and sets the correct `template_name`.

## Acceptance criteria

- [ ] `MFAListView` is instantiated with `template_name='mfa/mfakey_list.html'`
- [ ] `public()` is applied only to `MFAAuthView`
- [ ] `MFAListView`, `MFADeleteView`, and `MFACreateView` have no `public()` decorator
- [ ] `GET /mfa/` returns HTTP 200 for an authenticated user
- [ ] `GET /mfa/` returns a redirect to login for an unauthenticated user
- [ ] `GET /mfa/create/TOTP/` returns a redirect to login for an unauthenticated user
- [ ] `GET /mfa/delete/<pk>/` returns a redirect to login for an unauthenticated user
- [ ] `GET /mfa/auth/TOTP/` is accessible during the MFA challenge step (semi-authenticated session)

## Blocked by

None — can start immediately
