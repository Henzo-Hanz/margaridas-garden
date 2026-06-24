# [MFA] Amber warning banner for skipped MFA never shows — context processor uses wrong method

## What's wrong

The `mfa_nudge` context processor has two nudges:
- `'no_mfa'` — for users without any MFA keys (shows a blue "configure MFA" banner)
- `'skipped'` — for users who skipped the MFA challenge despite having keys (shows an amber warning banner)

The `'skipped'` nudge checks for `TrustedDevice.objects.filter(user=request.user, method='skip_mfa', expires_at__gt=timezone.now())`. However, the `PostponeMFAView` that creates devices with `method='skip_mfa'` is **commented out** (lines 142-176 in views.py). The only functioning skip path is `NoKeyCheckinView`, which creates devices with `method='no_key_skip'` — but users who reach `NoKeyCheckinView` have no MFA keys, so they trigger `'no_mfa'` regardless.

Additionally, the `request.session['mfa_skipped']` flag referenced in issues #002 and #009 is **never written anywhere** in the active codebase. The context processor ignores the session flag entirely and relies solely on the `TrustedDevice` query.

As a result:
- A user who has MFA keys and skips the challenge (hypothetically, if `PostponeMFAView` were enabled) would never see the amber warning banner.
- The session-based `mfa_skipped` mechanism described in the design docs does not exist in the running code.
- The `'skipped'` branch of `mfa_nudge` is effectively dead code.

## What I expected

Users who skip MFA during a session should see an amber warning banner on the dashboard and other authenticated pages, as designed in issue #002 and #009. The context processor should check for either:
- A `request.session.get('mfa_skipped')` flag set when the user skips MFA.
- OR a `TrustedDevice` with `method='skip_mfa'` created during the skip flow.

One of these mechanisms should be fully implemented end-to-end.

## Steps to reproduce

1. Register a TOTP MFA key on an account.
2. Log out, then log back in with the same account.
3. The login flow should redirect to `/mfa/auth/TOTP/` (the MFA challenge).
4. On the challenge page, there is no "Pular" button (the skip flow does not exist in the active code).
5. There is no way to trigger the skip flow at all.
6. The `mfa_nudge` context processor's `'skipped'` return path never activates.

## Additional context

Issue #002 (which describes the skip flow) appears to have been partially designed but never fully implemented. The `PostponeMFAView` class body exists but is commented out. The `mfa/skip/` URL pattern is also commented out in `core/urls.py`. The nudge context processor was written assuming the skip flow would be in place, making the `'skipped'` check a forward reference to code that doesn't exist yet.
