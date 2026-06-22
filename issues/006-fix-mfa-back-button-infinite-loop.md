# [MFA] Fix "Voltar" back button — infinite redirect loop on MFA challenge pages

**Type:** AFK  
**Severity:** 🟡 MEDIUM  
**Blocked by:** None — can start immediately

---

## What to build

The "Voltar" (Back) button on all three MFA challenge templates (`auth_TOTP.html`, `auth_FIDO2.html`, `auth_recovery.html`) navigates to `/login/`. This creates an infinite redirect loop:

1. User enters credentials at `/login/` → session enters semi-authenticated state → redirected to `/mfa/auth/TOTP/`
2. User clicks "Voltar" → browser goes to `/login/`
3. `MFALoginView` detects the pending MFA session state → immediately redirects back to `/mfa/auth/TOTP/`

The user has no way to cancel the MFA challenge and return to the landing page. The only escape is closing the tab.

Fix: change the back button in all three templates to navigate to `/logout/` instead of `/login/`. This clears the session cleanly (including the pending MFA state) and returns the user to the landing/login page with a clean slate.

Affected templates:
- `core/templates/mfa/auth_TOTP.html`
- `core/templates/mfa/auth_FIDO2.html`
- `core/templates/mfa/auth_recovery.html`

## Acceptance criteria

- [ ] All three MFA challenge templates have their back/cancel button pointing to `/logout/` (or a dedicated cancel-MFA URL that calls `logout()`)
- [ ] Clicking the button from the MFA challenge page results in the user's session being cleared
- [ ] After clicking the button, the user lands on the login page (or index) in an unauthenticated state
- [ ] The user can immediately attempt a new login without any leftover session state causing issues
- [ ] No infinite redirect loop is possible via the back button

## Blocked by

None — can start immediately
