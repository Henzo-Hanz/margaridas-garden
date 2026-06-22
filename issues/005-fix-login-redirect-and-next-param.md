# [MFA] Fix login redirect: `redirect_authenticated_user` and missing `next` field

**Type:** AFK  
**Severity:** 🟡 MEDIUM  
**Blocked by:** None — can start immediately

---

## What to build

Fix two separate issues in the login flow that both relate to how the user is redirected after completing the credential + MFA steps.

**Problem 1 — Already-authenticated users see the login form:**  
`CustomLoginView` sets `redirect_authenticated_user = False`, which means a fully authenticated user who visits `/login/` is shown the login form again instead of being redirected to the dashboard. The `MFALoginView` parent class defaults this to `True`. The override should be changed to `True` (or removed entirely to use the parent default).

**Problem 2 — `next` parameter is not forwarded through the MFA challenge:**  
Django's `LoginView` supports a `next` query parameter (e.g., `/login/?next=/garden/`) to redirect the user back to where they were trying to go after login. The `login.html` template has no `<input type="hidden" name="next" value="{{ next }}">` field, so the `next` value is lost when the form is submitted. After completing the full credential + MFA flow, the user is always redirected to `LOGIN_REDIRECT_URL` (`/dashboard/`) regardless of where they were originally heading.

Add the `next` hidden field inside the `<form>` in `login.html`, guarded by `{% if next %}`.

## Acceptance criteria

- [ ] `CustomLoginView` has `redirect_authenticated_user = True` (or the override is removed)
- [ ] An already-authenticated user visiting `GET /login/` is redirected to the dashboard, not shown the login form
- [ ] `login.html` includes `<input type="hidden" name="next" value="{{ next }}">` inside the form
- [ ] A user who visits a protected page while unauthenticated (e.g., `/garden/`) is redirected to `/login/?next=/garden/` and after completing login + MFA is redirected to `/garden/`

## Blocked by

None — can start immediately
