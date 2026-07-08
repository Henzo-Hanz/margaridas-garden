# [MFA] Fix redirect to dashboard after MFA key creation

## What's wrong

After successfully creating an MFA key (TOTP, FIDO2, or Recovery), the user is redirected to the MFA key list page (`/mfa/`) instead of the dashboard (`/dashboard/`). This breaks the expected post-setup flow.

## Current behavior

There are two creation flows:

### Standard flow (`MFACreateView` from django-mfa2)
Used by: `mfa:create` URL pattern (`/mfa/create/TOTP/`, etc.)
- `MFACreateView.get_success_url()` returns `reverse('mfa:list')` → `/mfa/`
- After creating a key, user lands on the key list page

### Semi-authenticated flow (`SemiAuthMFACreateView` — custom)
Used by: `mfa:semi_create_totp` URL pattern (`/mfa/create/TOTP/semi/`)
- This view's `post()` method returns `HttpResponseRedirect('/dashboard/')`
- After creating a key, user is logged in and lands on dashboard — **this works correctly**

## Desired behavior

After creating an MFA key through ANY flow, the user should be redirected to `/dashboard/`:

### Standard flow fix
Override the `MFACreateView` from django-mfa2 to customize `get_success_url()`:
```python
class CustomMFACreateView(MFACreateView):
    def get_success_url(self):
        return '/dashboard/'
```

### Semi-authenticated flow
Already works correctly — no change needed.

## Additional consideration
- When a user creates a key from their profile page (`/meu_perfil/`), should the redirect go back to profile or to dashboard? Current behavior (mfa:list) is confusing.
- Consider adding a `next` parameter support for contextual redirects

## Suggested implementation
- Replace the `MFACreateView` import in `urls.py` with a custom subclass
- Or monkey-patch the success_url via URL kwargs
- Update tests to expect `/dashboard/` instead of `/mfa/`
