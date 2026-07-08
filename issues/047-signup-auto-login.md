# [Auth] Auto-login after successful registration

## What's wrong

After completing the registration form (`/cadastro/`), the user is redirected to `/login/` instead of being automatically logged in and redirected to the appropriate post-registration page.

## Current behavior

In `views.py` `cadastro()`:
```python
def cadastro(request):
    if request.method == "POST":
        form = UserForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect("/login/")       # <-- redirects to login page
        return render(request, "cadastro.html", {"form": form})
    else:
        form = UserForm()
    return render(request, "cadastro.html", {"form": form})
```

The user must manually enter their credentials again on `/login/` after just creating their account.

## Desired behavior

After successful registration, automatically log the user in and redirect them to the MFA setup flow (since MFA is enforced):

```python
if form.is_valid():
    user = form.save()
    auth_login(request, user)
    # Redirect to MFA checkin (since new users need MFA setup)
    return redirect("/mfa/checkin/")
```

Or, if MFA enforce middleware (issue #002) handles this, redirect directly to `/dashboard/`.

## Suggested implementation

1. Import `from django.contrib.auth import login as auth_login` (already imported in views.py)
2. In `cadastro()`, after `form.save()`, call `auth_login(request, user)`
3. Redirect to `/mfa/checkin/` (which will detect no MFA keys and prompt creation) or `/mfa/create/TOTP/semi/` directly
4. Update the test that expects redirect to `/login/` to expect the new redirect

## Related issues
- #002 — MFA enforce middleware (determines whether we redirect to checkin or dashboard)
- #008/#046 — MFA create redirect flow

## Out of scope
- OAuth2 social registration flow
- Password reset flow
