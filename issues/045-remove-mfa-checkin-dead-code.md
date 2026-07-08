# [MFA] Remove dead code: checkin_prompt.html + NoKeyCheckinView

## What was reported

The "Sua conta ainda nao tem autenticacao de dois fatores (MFA)" message in `checkin_prompt.html` appears to be dead code, since all users are now required to use two-factor authentication.

## Investigation findings

**`checkin_prompt.html` is NOT currently dead code.** It is still reachable through three code paths:

1. `CustomLoginView.form_valid()` (views.py:132) — redirects to `/mfa/checkin/` if the user has no MFA keys
2. `NoKeyCheckinView.post()` (views.py:282) — fallback redirect
3. `OAuth2CheckinView.get()` (views.py:394) — redirects OAuth2 users with no keys to checkin

The reason: MFA enforce middleware is **not enabled** (`issues/002-enable-mfa-enforce-middleware.md`). Users CAN still exist without MFA keys.

## When it becomes dead code

Once `issues/002-enable-mfa-enforce-middleware.md` is implemented:
- All users will have MFA keys (or be forced to create them before accessing any page)
- The `NoKeyCheckinView` will never receive users without keys
- The checkin prompt becomes unreachable

## Recommended action

**Do not remove yet.** This issue depends on #002. Once MFA enforcement middleware is active:

1. Remove `NoKeyCheckinView` class from `views.py` (lines 220-282)
2. Remove the URL pattern for `checkin/` from `urls.py`
3. Delete `core/templates/mfa/checkin_prompt.html`
4. Update `CustomLoginView.form_valid()` to redirect directly to MFA auth instead of checkin
5. Update `OAuth2CheckinView.get()` to redirect directly to MFA auth instead of checkin
6. Run tests to verify nothing breaks

## Out of scope
- The MFA nudge banners in `base.html` and `dashboard.html` (they link to `mfa:list`, not checkin)
- Changing the MFA enforcement middleware itself (that's #002)
