# [SECURITY] Fix MFA bypass — `mfa_completed` session flag + middleware

**Type:** AFK  
**Severity:** 🔴 CRITICAL  
**Blocked by:** #006 (MFA back button — recommended, not strictly required)

---

## What to build

### Root cause

`NoKeyCheckinView.post()` (`core/views.py`, `action='create'`) calls `auth_login()` **before** the user has created an MFA key. This creates a fully-authenticated session with no MFA protection.

**Exploit flow:**
1. User logs in → redirected to `/mfa/checkin/` (no MFA keys)
2. Clicks "Configurar MFA agora" → `auth_login()` called → redirected to `/mfa/create/TOTP/`
3. User navigates to `/` instead of creating TOTP → sees "Olá, {username}" (`user.is_authenticated` = True)
4. Clicks "Entrar no jardim" → `/login/` → `redirect_authenticated_user = True` → `/dashboard/`
5. **MFA never configured. Dashboard accessed.**

### Solution

Introduce two session flags and a middleware layer:

- `mfa_completed` (bool) — set to `True` only after MFA challenge passes OR trusted device is used
- `mfa_pending_setup` (bool) — set when user is in the "needs to create MFA key" flow
- `MFASessionMiddleware` — intercepts authenticated users without `mfa_completed` and redirects to login

#### Implementation

**1. Middleware: `MFASessionMiddleware`** in `utils/midlewares.py`

```python
class MFASessionMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated and not request.session.get('mfa_completed'):
            from django.contrib.auth import logout as auth_logout
            auth_logout(request)
            return redirect('/login/')
        return self.get_response(request)
```

Register after `AuthenticationMiddleware` and before `LoginSessionMiddleware` in `MIDDLEWARE`.

All MFA URLs are already decorated with `@public` (sets `mfa_public = True`), so they bypass this middleware — the semi-authenticated state works normally.

**2. Where `mfa_completed` is set:**

| Location | Condition |
|---|---|
| `CustomLoginView.form_valid()` | `TrustedDevice.is_trusted()` is True (trusted device skip) |
| `RateLimitedMFAAuthView.form_valid()` | After successful MFA challenge (TOTP/FIDO2/recovery completes) |
| `OAuth2CheckinView.get()` | `TrustedDevice.is_trusted()` is True (trusted device skip) |
| New custom MFA creation view (see below) | After successful MFA key creation |

In `RateLimitedMFAAuthView`, override `form_valid()` to add `request.session['mfa_completed'] = True` after the parent's `auth_login()`.

**3. Fix for `NoKeyCheckinView.post()` — the core bypass:**

Remove the `auth_login()` call. Instead:
```python
def post(self, request):
    mfa_user = request.session.get('mfa_user')
    if not mfa_user and not request.user.is_authenticated:
        return HttpResponseRedirect('/login/')

    if request.user.is_authenticated:
        user = request.user
    else:
        try:
            user = get_user_model().objects.get(pk=mfa_user['pk'])
        except Exception:
            return HttpResponseRedirect('/login/')

    action = request.POST.get('action')
    if action == 'create':
        request.session['mfa_pending_setup'] = True
        return HttpResponseRedirect('/mfa/create/TOTP/semi/')

    return HttpResponseRedirect('/mfa/checkin/')
```

**4. Custom semi-authenticated MFA creation view:**

Create a new view in `core/views.py` that loads the user from `mfa_user` session (same pattern as `MFAAuthView`) instead of requiring `request.user.is_authenticated`:

```python
@method_decorator(public, name='dispatch')
class SemiAuthMFACreateView(View):
    """MFA key creation for semi-authenticated users (post-password, pre-MFA)."""
    template_name = 'mfa/create_TOTP.html'

    @cached_property
    def _mfa_user(self):
        mfa_user = self.request.session.get('mfa_user')
        if not mfa_user:
            return None
        User = get_user_model()
        try:
            user = User.objects.get(pk=mfa_user['pk'])
            user.backend = mfa_user.get('backend', 'django.contrib.auth.backends.ModelBackend')
            return user
        except Exception:
            return None

    def dispatch(self, request, *args, **kwargs):
        if not self._mfa_user or not request.session.get('mfa_pending_setup'):
            return HttpResponseRedirect('/login/')
        return super().dispatch(request, *args, **kwargs)

    def get(self, request):
        from mfa.methods.totp import TOTP
        data, state = TOTP.register_begin(self._mfa_user)
        request.session['mfa_challenge'] = (data, state)
        return render(request, self.template_name, {
            'mfa_data': data,
            'totp_name': "Margarida's Garden",
        })

    def post(self, request):
        from django.contrib.auth import login as auth_login
        from mfa.methods.totp import TOTP
        from mfa.models import MFAKey

        code = request.POST.get('code', '')
        try:
            challenge_data, challenge_state = request.session.get('mfa_challenge', (None, None))
            data = TOTP.register_complete(challenge_state, self._mfa_user, code)
        except Exception:
            challenge = request.session.get('mfa_challenge', (None, None))
            return render(request, self.template_name, {
                'error': 'Código inválido. Tente novamente.',
                'mfa_data': challenge[0] if challenge else None,
                'totp_name': "Margarida's Garden",
            })

        MFAKey.objects.create(
            user=self._mfa_user,
            method='TOTP',
            name='Authenticator App',
            secret=data,
        )
        auth_login(request, self._mfa_user)
        request.session['mfa_completed'] = True
        request.session.pop('mfa_user', None)
        request.session.pop('mfa_pending_setup', None)
        request.session.pop('mfa_challenge', None)
        return HttpResponseRedirect('/dashboard/')
```

Register in `core/urls.py`:
```python
path('mfa/create/TOTP/semi/', SemiAuthMFACreateView.as_view(), name='semi_create_totp'),
```

## Acceptance criteria

- [ ] User WITH MFA keys: password → TOTP challenge → `mfa_completed` set → dashboard accessible
- [ ] User WITH MFA keys who navigates away from TOTP page → NOT authenticated → redirected to login
- [ ] User WITHOUT MFA keys who clicks "Configurar MFA agora" → MFA creation page → only dashboard after MFA key is created
- [ ] User WITHOUT MFA keys who navigates away from MFA creation page → NOT authenticated → redirected to login
- [ ] Trusted device (cookie valid) still bypasses MFA → `mfa_completed` set automatically
- [ ] Social login (OAuth2) + MFA → `mfa_completed` set after MFA challenge
- [ ] Middleware intercepts any authenticated session without `mfa_completed` → session cleared → redirect to login
- [ ] Back button on MFA pages goes to `/logout/` (aligns with #006)
- [ ] `@public` views (MFA pages) are still accessible in semi-authenticated state
- [ ] `redirect_authenticated_user = True` no longer enables MFA bypass

## Blocked by

- #006 (MFA back button fix) — recommended for consistent UX
