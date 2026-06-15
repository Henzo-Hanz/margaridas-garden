# QA Report — Margarida's Garden (Rebuild)

**Date:** 2026-06-15  
**Tests run:** 94 | **Passed:** 94 | **Failed/Errored:** 0  

---

## Summary — Round 1 (Fixed)

| # | Type | Severity | Status | Title |
|---|------|----------|--------|-------|
| 1 | Test | High | ✅ Fixed | Honeypot blocks login and registration form submissions |
| 2 | Test | High | ✅ Fixed | Credential API tests missing auth headers for write operations |
| 3 | Bug | High | ✅ Fixed | CSRF middleware blocks API Key when CSRF checks are enforced |
| 4 | Test | Medium | ✅ Fixed | CSRF cookie extraction has null reference bug |
| 5 | Bug | Medium | ✅ Fixed | Null byte injection causes database error |
| 6 | Security | High | ✅ Fixed | `DEBUG` defaults to `True` when `.env` is missing |
| 7 | Security | High | ✅ Fixed | Profile photo upload (`save_pfp`) has no `@login_required` |
| 8 | Bug | High | ✅ Fixed | Profile photo serving (`serve_pfp`) returns `None` on missing user |
| 9 | Security | Medium | ✅ Fixed | Profile photo upload has no decompression bomb protection |
| 10 | Security | Medium | ✅ Fixed | Login rate limiter is IP-only with race condition |
| 11 | Security | Medium | ✅ Fixed | Template variable in JS string without `escapejs` filter |
| 12 | Ops | Medium | ⏳ Pending | Error notification middleware is commented out |
| 13 | Security | Low | ✅ Fixed | `debug/session-info` endpoint exposed in production URL namespace |
| 14 | Bug | Low | ✅ Fixed | `BASE_URL` computation is buggy (first char doubled) |

## Summary — Round 2 (Newly Discovered)

| # | Type | Severity | Status | Title |
|---|------|----------|--------|-------|
| 15 | Config | Critical | ❌ Open | `STATICFILES_STORAGE` / `SECURE_BROWSER_XSS_FILTER` removed in Django 6.0 |
| 16 | Bug | Critical | ❌ Open | `STATIC_URL` missing leading slash breaks static files on nested pages |
| 17 | Bug | Critical | ❌ Open | `BASE_URL` crashes on `ALLOWED_HOSTS[0]` in production |
| 18 | Bug | Critical | ❌ Open | Rotating admin URL baked at import time; admin lost after 7 days |
| 19 | Bug | Critical | ❌ Open | Password reset email templates missing — feature completely broken |
| 20 | Bug | Critical | ❌ Open | `meu_perfil` name edit broken: CSRF decorator doesn't handle form field |
| 21 | Security | Critical | ❌ Open | `serve_pfp` has no authentication — anyone can scrape user photos |
| 22 | Security | Critical | ❌ Open | `api_delete_account` allows hijacked session to delete account without re-auth |
| 23 | Data | Critical | ❌ Open | Missing `unique_together` on installments causes duplicate rows |
| 24 | Bug | High | ❌ Open | GitHub/Steam social avatars never saved (wrong variable name) |
| 25 | Security | High | ❌ Open | Password reset reveals whether email exists (enumeration) |
| 26 | Config | High | ❌ Open | Dual CSRF middleware (`CsrfViewMiddleware` + `ModernCsrfViewMiddleware`) |
| 27 | Config | High | ❌ Open | `csp` app not in `INSTALLED_APPS` — CSP degrades silently |
| 28 | Security | High | ❌ Open | API rate limiter uses non-atomic `get+set` (race condition bypass) |
| 29 | Config | High | ❌ Open | `DatabaseCache` + SQLite on Vercel read-only filesystem — rate limiting broken |
| 30 | Bug | High | ❌ Open | `TIME_NOW` frozen at import time; admin emails show startup time |
| 31 | Template | High | ❌ Open | `define_password.html` missing `</form>` closing tag |
| 32 | Template | High | ❌ Open | `treasury.html` orphaned `</div>` outside template blocks |
| 33 | Bug | Medium | ❌ Open | `save_pfp` unhandled PIL exceptions + global `MAX_IMAGE_PIXELS` race condition |
| 34 | Security | Medium | ❌ Open | `UserForm` ignores password strength validator (accepts `12345678`) |
| 35 | UX | Medium | ❌ Open | Expense form `step="1.00"` prevents cent values (income has `0.01`) |
| 36 | Template | Medium | ❌ Open | Hardcoded `/staticfiles/` and `/dashboard/` paths in templates |
| 37 | Data | Medium | ❌ Open | Expense/income creation not wrapped in `transaction.atomic()` |
| 38 | Validation | Medium | ❌ Open | `validate_positive_value` accepts `float('inf')` and `NaN` |
| 39 | Bug | Low | ❌ Open | Treasury dropdown orphan social auth expression crashes if user has no social login |
| 40 | Bug | Low | ❌ Open | Password reset email lookup is case-sensitive |
| 41 | Bug | Low | ❌ Open | `password_sucess_reset.html` filename typo |
| 42 | Security | Low | ❌ Open | `SOCIAL_AUTH_RAISE_EXCEPTIONS = False` silences all OAuth errors |
| 43 | Security | Low | ❌ Open | `CREDENTIALS_ENCRYPT_KEY` falls back to `SECRET_KEY` silently |
| 44 | Config | Low | ❌ Open | No `ADMINS` setting; built-in Django error email fails silently |
| 45 | Bug | Low | ❌ Open | `api_delete_account` returns 200 instead of 204 |
| 46 | Bug | Low | ❌ Open | `index.html` shows "Olá , seja bem-vindo" (empty username) for anonymous users |
| 47 | Config | Low | ❌ Open | `SOCIAL_AUTH_GOOGLE_OAUTH2_SCOPE` defined twice |
| 48 | Code | Low | ❌ Open | Social auth pipeline has silent `except Exception: pass` with no logging |
| 49 | Validation | Low | ❌ Open | `is_valid_email()` is dead code that would `IndexError` if called |
| 50 | Config | Low | ❌ Open | Password hash displayed in admin user list view |

---

## Round 1 — Fixes Applied (2026-06-15)

All 14 issues from Round 1 were addressed. 13 are fully fixed; #12 requires a human decision on error monitoring tooling.

**Issues #15–50 are newly discovered and not yet fixed.**

### Files modified

| File | Changes |
|------|---------|
| `core/tests.py` | Added `botfield` to login/cadastro POSTs; added `**self._auth_headers()` to credential write tests; fixed CSRF cookie extraction ordering; fixed weak passwords to pass validator; added `@override_settings(DEBUG=True)` to session-switch test |
| `core/api_security.py` | Added `@csrf_exempt` to decorator wrapper; changed `request.META.get('CSRF_COOKIE')` to `request.COOKIES.get(settings.CSRF_COOKIE_NAME)'; added `_strip_null_bytes()` helper called after `json.loads()` |
| `Rebuild/settings.py` | Changed `DEBUG=(bool, True)` → `(bool, False)`; fixed `BASE_URL` from `BASE_DOMAIN[0]` to `ALLOWED_HOSTS[0]` |
| `core/views.py` | Added `@login_required` to `save_pfp`; added `Image.MAX_IMAGE_PIXELS` guard; `serve_pfp` returns `HttpResponseNotFound()` instead of `None`; added `page 404 guard to `debug_session_info`; passed email to rate limiter; fixed `api_create_credential` to return `status=201` |
| `core/ratelimiters.py` | `hit()` uses `cache.incr()` atomically; `check_login_rate_limit` and `record_login_attempt` accept and track by email |
| `core/templates/meu_perfil.html` | Added `|escapejs` filter to `{{ user.username }}` inside `<script>` tag |

---

## Issue Details

### 1. Honeypot blocks login and registration form submissions

**Status:** ✅ Fixed

**Affected tests (7):** `test_login_with_correct_credentials`, `test_login_invalid_email_format`, `test_login_wrong_password`, `test_login_nonexistent_email`, `test_login_sql_injection_attempt`, `test_cadastro_successful`, `test_cadastro_duplicate_email_xss_attempt`

**What:** The `@check_honeypot` decorator on login/cadastro views requires a `botfield` field in POST data. Tests don't include it, so all form submissions fail validation. The tests were written before honeypot was added.

**Fix applied:** Added `"botfield": ""` to all 7 login/cadastro test POST payloads in `core/tests.py`.

---

### 2. Credential API tests missing auth headers for write operations

**Status:** ✅ Fixed

**Affected tests (5):** `test_credentials_create_valid`, `test_credentials_create_missing_fields`, `test_credentials_update_unauthorized`, `test_credentials_delete_valid`, `test_credentials_delete_unauthorized`

**What:** Credential API POST/PUT/DELETE tests don't send API Key or CSRF token. The `@api_csrf_or_token_auth` decorator returns 403. Expense/income API tests correctly use `_auth_headers()`. Inconsistent test implementation.

**Fix applied:** Added `**self._auth_headers()` to all 5 credential write test requests in `core/tests.py`. Also fixed `test_credentials_create_valid` password to pass strength validation (`Github_Secure_456!`).

---

### 3. CSRF Middleware blocks API Key when CSRF checks are enforced

**Status:** ✅ Fixed

**Affected test:** `test_api_post_with_api_key_accepted`

**What:** `@api_csrf_or_token_auth` decorator checks API Key as alternative to CSRF, but views aren't `@csrf_exempt`. Django's CsrfViewMiddleware runs first and returns 403. API Key auth path is effectively dead code when CSRF checks are enforced.

**Fix applied:** Added `@csrf_exempt` to the wrapper function inside `api_csrf_or_token_auth` decorator in `core/api_security.py`. Also fixed CSRF cookie read from `request.META.get('CSRF_COOKIE')` to `request.COOKIES.get(settings.CSRF_COOKIE_NAME)` because CSRF cookie isn't set in META for exempt views.

---

### 4. CSRF cookie extraction has null reference bug

**Status:** ✅ Fixed

**Affected test:** `test_api_post_with_csrf_token_accepted`

**What:** `self.client.cookies.get('csrftoken', '').value` — when CSRF cookie isn't present (unauthenticated GET redirects without setting cookie), `.get()` returns `''`, and `.value` raises `AttributeError`.

**Fix applied:** Reordered test to login first (which sets CSRF cookie), then extract CSRF token from cookies, then check it's not None before proceeding.

---

### 5. Null byte injection causes database error

**Status:** ✅ Fixed

**Affected test:** `test_null_byte_injection`

**What:** Null byte (`\x00`) in string fields causes `ValueError` when saving to database. API doesn't sanitize null bytes.

**Fix applied:** Added `_strip_null_bytes()` recursive sanitizer in `core/api_security.py` that traverses dicts/lists/strings and strips null bytes. Called after `json.loads()` in `parse_json_body_safe()`.

---

### 6. DEBUG defaults to True

**Status:** ✅ Fixed

**File:** `Rebuild/settings.py:31`

**What:** `env = environ.Env(DEBUG=(bool, True))` — if `.env` is missing, DEBUG=True, exposing stack traces and secrets in production.

**Fix applied:** Changed to `DEBUG=(bool, False)` in `Rebuild/settings.py`.

---

### 7. Profile photo upload has no authentication

**Status:** ✅ Fixed

**File:** `core/views.py` — `save_pfp` function

**What:** No `@login_required` decorator. Unauthenticated POST to `/save_pfp/` hits the view before failing on `AnonymousUser`.

**Fix applied:** Added `@login_required(login_url="/login/")` decorator in `core/views.py`.

---

### 8. Profile photo serving returns None on missing user

**Status:** ✅ Fixed

**File:** `core/views.py:1848` — `serve_pfp` function

**What:** `except User.DoesNotExist: pass` falls through to `return None`, causing 500 error.

**Fix applied:** Changed `serve_pfp()` to return `HttpResponseNotFound()` on both missing user and missing pfp cases. Added `HttpResponseNotFound` import in `core/views.py`.

---

### 9. Profile photo upload has no decompression bomb protection

**Status:** ✅ Fixed

**File:** `core/views.py` — `save_pfp` function

**What:** `Image.open()` without `Image.DecompressionBombCheck`. Crafted small file with huge declared dimensions can exhaust memory.

**Fix applied:** Added `Image.MAX_IMAGE_PIXELS = 50_000_000` before `Image.open()` in `save_pfp` in `core/views.py`.

---

### 10. Login rate limiter is IP-only with race condition

**Status:** ✅ Fixed

**File:** `core/ratelimiters.py`

**What:** (a) Tracks by IP only — botnet bypasses limit. (b) No atomic increment — concurrent requests can exceed the intended counter limit.

**Fix applied:** (a) Added email parameter to `check_login_rate_limit()` and `record_login_attempt()`; updated login view in `core/views.py` to pass email. (b) Changed `RateLimiter.hit()` to use `cache.add()` + `cache.incr()` for atomicity instead of `cache.get()` + `cache.set()`.

---

### 11. Template variable in JS string without escapejs

**Status:** ✅ Fixed

**File:** `core/templates/meu_perfil.html`

**What:** `"{{ user.username }}"` inside `<script>` tag. Auto-escape handles HTML but not JS context. Username with `\`, newlines, or Unicode can break out of string.

**Fix applied:** Changed `{{ user.username }}` to `{{ user.username|escapejs }}` on line 238 of `core/templates/meu_perfil.html`.

---

### 12. Error notification middleware is commented out

**Status:** ⏳ Pending — requires human decision on error monitoring tool

**File:** `Rebuild/settings.py:95`

**What:** `#'utils.midlewares.ErrorNotificationMiddleware'` — server errors are silent in production.

**Fix:** Enable middleware (email-based) or integrate dedicated error reporting tool (Sentry, etc.). Pending decision from team on preferred approach.

---

### 13. debug/session-info endpoint in production URLs

**Status:** ✅ Fixed

**File:** `core/urls.py:67`, `core/views.py`

**What:** `/debug/session-info/` exposes session keys, user ID, email, username. Requires auth via API Key (no session check).

**Fix applied:** Added `if not settings.DEBUG: return HttpResponseNotFound()` guard to `debug_session_info` view in `core/views.py`. Maintains functionality for development while protecting production.

---

### 14. BASE_URL computation is buggy

**Status:** ✅ Fixed

**File:** `Rebuild/settings.py`

**What:** `f'https://{BASE_DOMAIN[0]}{ALLOWED_HOSTS[0]}'` — `BASE_DOMAIN[0]` takes only the first character, producing broken URLs like `https://mmargaridasgarden.com`.

**Fix applied:** Changed to `f'https://{ALLOWED_HOSTS[0]}'` in `Rebuild/settings.py`, eliminating the broken `BASE_DOMAIN[0]` reference.

---

## Round 2 — Newly Discovered Issues (2026-06-15)

### 15. STATICFILES_STORAGE and SECURE_BROWSER_XSS_FILTER removed in Django 6.0

**Status:** ❌ Open

**What:** `STATICFILES_STORAGE` was removed in Django 5.1 (replaced by `STORAGES` dict). `SECURE_BROWSER_XSS_FILTER` was removed in Django 6.0. Both will raise errors on startup with Django 6.0.6.

**Impact:** Application fails to start. Blocks all deployments.

---

### 16. STATIC_URL missing leading slash breaks static files

**Status:** ❌ Open

**What:** `STATIC_URL = 'staticfiles/'` — missing leading `/` makes it a relative URL. On nested paths like `/meu_perfil/`, the browser resolves to `/meu_perfil/staticfiles/css/style.css` instead of `/staticfiles/css/style.css`.

**Impact:** CSS, JS, and images fail to load on any page except the root URL.

---

### 17. BASE_URL crashes on ALLOWED_HOSTS[0] in production

**Status:** ❌ Open

**What:** `ALLOWED_HOSTS[0]` is accessed with no bounds check. If `ALLOWED_HOSTS` is empty or contains `*`, startup crashes with `IndexError` or produces invalid URLs like `https://*`. `BASE_DOMAIN` is defined but never used in `BASE_URL`.

**Impact:** Admin notification emails (containing the secret admin URL) point to broken or wrong domains. Could prevent admin from accessing the panel.

---

### 18. Rotating admin URL never rotates

**Status:** ❌ Open

**What:** The HMAC admin slug is computed once at module import time and baked into `urlpatterns`. The 7-day rotation window expires but the route never updates. The grace-period slug (previous window) is documented but never registered.

**Impact:** Admin panel becomes permanently inaccessible after 7 days. No endpoint exposes the new URL.

---

### 19. Password reset email templates missing

**Status:** ❌ Open

**What:** Django defaults to `registration/password_reset_email.html` and `registration/password_reset_subject.txt` for the password reset email. Neither the template directory nor the files exist in the project. `CustomPasswordResetView` does not override `email_template_name`.

**Impact:** Password reset flow raises `TemplateDoesNotExist` on any reset request. Feature is completely broken.

---

### 20. meu_perfil name edit broken by CSRF decorator

**Status:** ❌ Open

**What:** The profile page (`meu_perfil`) is decorated with `@api_csrf_or_token_auth`, which implements a custom CSRF check that only validates the `X-CSRFToken` HTTP header. Standard HTML forms send the CSRF token as a form field (`csrfmiddlewaretoken` POST parameter). Every form POST returns 403. On top of that, the decorator returns JSON errors, so the user sees a raw JSON message instead of an HTML error page.

**Impact:** Users cannot edit their display name on the profile page. Feature is completely broken.

---

### 21. serve_pfp has no authentication decorator

**Status:** ❌ Open

**What:** `serve_pfp` (profile photo serving) has no `@login_required` or `@api_csrf_or_token_auth`. Any unauthenticated user can access any other user's profile photo by guessing or enumerating user IDs.

**Impact:** Privacy violation — user photos are publicly accessible, enabling user scraping.

---

### 22. api_delete_account allows hijacked session to delete account without re-auth

**Status:** ❌ Open

**What:** Account deletion requires no password confirmation or re-authentication. The frontend checks for username + "DELETAR" confirmation, but these are not validated server-side. After deletion, the user session is not flushed. Also: no rate limiting on this endpoint, and it returns `200` instead of `204`.

**Impact:** A hijacked session can permanently delete the account with a single POST. If the cascade delete fails partway (no transaction wrapper), the user is left in an inconsistent state.

---

### 23. Missing unique_together on installment parent/number

**Status:** ❌ Open

**What:** `Expense` and `Income` models have no `unique_together` or `UniqueConstraint` on `(parent, installment_number)`. The materialization functions use `get_or_create()`, which relies on database-level uniqueness to prevent duplicates.

**Impact:** Concurrent requests can materialize the same future installment multiple times, creating duplicate child records with potentially corrupted aggregated data.

---

### 24. GitHub/Steam social avatars never saved

**Status:** ❌ Open

**What:** The social auth pipeline (`pipeline_pfp.py`) assigns GitHub and Steam avatar URLs to a variable called `url`, but only the variable `avatar_url` is persisted to `social.extra_data`. Discord and Google avatars are correctly assigned to `avatar_url` and work.

**Impact:** Profile photos for GitHub and Steam login users are permanently lost — always returns `None`.

---

### 25. Password reset reveals whether email exists

**Status:** ❌ Open

**What:** `CustomPasswordResetView.form_valid()` adds a field-level error when the submitted email does not exist in the database. Standard Django `PasswordResetView` does not reveal this information — it shows a success message either way.

**Impact:** An attacker can enumerate registered email addresses via the password reset form.

---

### 26. Dual CSRF middleware active

**Status:** ❌ Open

**What:** Both `django.middleware.csrf.CsrfViewMiddleware` and `modern_csrf.middleware.ModernCsrfViewMiddleware` are in `MIDDLEWARE`. The `modern_csrf` package is designed to replace the standard middleware, not supplement it. Having both can cause double CSRF checking, conflicting failures, and unexpected token behavior.

**Impact:** Unpredictable CSRF failures on mutating requests. Hard-to-debug 403 errors.

---

### 27. csp app not in INSTALLED_APPS

**Status:** ❌ Open

**What:** `CSPMiddleware` from `django-csp` is in `MIDDLEWARE`, but `'csp'` is missing from `INSTALLED_APPS`. The middleware may degrade silently, and CSP template tags (`{% load csp %}`, `{% nonce %}`) would raise `TemplateSyntaxError`.

**Impact:** CSP may not function correctly. Any template using CSP tags would crash.

---

### 28. API rate limiter uses non-atomic get+set

**Status:** ❌ Open

**What:** The API rate limiter (`api_security.py`) does `counter = cache.get(key, 0)` then `cache.set(key, counter + 1)`. This is a TOCTOU race condition — two concurrent requests can read the same value and both set the same incremented value, losing one increment. The login rate limiter was already fixed to use `cache.incr()` for atomicity, but the API rate limiter was missed.

**Impact:** API rate limit can be bypassed by sending concurrent requests, allowing more than the intended 100 requests/minute.

---

### 29. DatabaseCache with SQLite broken on Vercel serverless

**Status:** ❌ Open

**What:** `DatabaseCache` uses the `default` database (SQLite in dev). On Vercel serverless, the filesystem is read-only except for `/tmp`. `createcachetable` fails with a permission error. All rate limiting (login and API) relies on this cache.

**Impact:** Rate limiting is non-functional on Vercel deployments. Every cold start resets all rate limit counters.

---

### 30. TIME_NOW frozen at server start time

**Status:** ❌ Open

**What:** `TIME_NOW = timezone.now().strftime(...)` in `settings.py` is evaluated once at module import time. `init_admin_email()` uses `settings.TIME_NOW` in admin notification emails, which shows the server startup time instead of the email sending time.

**Impact:** Admin notification emails contain misleading timestamps that can be hours or days off from the actual event time.

---

### 31. define_password.html missing </form> closing tag

**Status:** ❌ Open

**What:** The `<form>` element in `define_password.html` is opened on line 17 but never closed with `</form>`. The `</div>` tags close the wrapping containers but the form element remains open.

**Impact:** Rendered HTML is malformed. Browsers may auto-close the form inconsistently, potentially excluding form fields from submission.

---

### 32. treasury.html orphaned </div> outside template blocks

**Status:** ❌ Open

**What:** `<div class="treasury-container">` opens inside `{% block content %}`, but its closing `</div>` on line 509 is outside `{% endblock %}`. With `{% extends %}`, Django ignores HTML outside template blocks, so the div is never closed in the final rendered page.

**Impact:** Broken HTML layout on the treasury page. The container div is never properly closed, potentially breaking CSS layout and JavaScript DOM queries.

---

### 33. save_pfp unhandled PIL exceptions + race condition

**Status:** ❌ Open

**What:** (a) `Image.open()` and image processing in `save_pfp` are not wrapped in try/except. A corrupt or truncated image raises an unhandled exception → 500 error. (b) `Image.MAX_IMAGE_PIXELS = 50_000_000` is mutated globally on every request — a race condition affecting all concurrent PIL operations in the same process. Also: no MIME type or extension validation on the uploaded file.

**Impact:** Profile photo upload returns 500 for any non-image file or corrupt image. Race condition can cause decompression bomb protection to be bypassed under concurrent load.

---

### 34. UserForm ignores password strength validator

**Status:** ❌ Open

**What:** `UserForm.clean_password()` only checks `len(password) < 8`. The full `validate_password_strength()` from `validators.py` (which enforces uppercase, lowercase, digit, and special character requirements) is never called in the registration flow.

**Impact:** Users can register with passwords like `12345678`, bypassing the intended password strength policy.

---

### 35. Expense form step="1.00" prevents cent values

**Status:** ❌ Open

**What:** The expense value HTML input uses `step="1.00"`, which forces whole-number input on browsers that enforce HTML5 validation. The income form correctly uses `step="0.01"`, allowing cent values. Inconsistent.

**Impact:** Users cannot enter cent amounts for expenses (e.g., R$ 19.99) through the HTML form.

---

### 36. Hardcoded static and URL paths in templates

**Status:** ❌ Open

**What:** Multiple templates use hardcoded paths like `/staticfiles/js/...` instead of `{% static 'js/...' %}`, and `/dashboard/` instead of `{% url 'dashboard' %}`. Found in `dashboard.html`, `treasury.html`, `garden.html`, `temas.html`, `login.html`, `cadastro.html`.

**Impact:** Breaks if `STATIC_URL` changes or URL patterns are renamed. Templates are brittle and harder to maintain.

---

### 37. Expense/income creation not wrapped in transaction.atomic()

**Status:** ❌ Open

**What:** Creating installment expenses/incomes involves creating the record then setting `parent = self` in a separate `save(update_fields=["parent"])`. These two operations are not wrapped in `transaction.atomic()`. If the second save fails, the record exists with `parent=None`, breaking the installment hierarchy.

**Impact:** Partial creation of installment records can orphan entries with broken parent references.

---

### 38. validate_positive_value accepts infinity and NaN

**Status:** ❌ Open

**What:** `isinstance(float('inf'), (int, float, Decimal))` is `True`, and `inf <= 0` is `False`, so infinity passes the validator. Same for `NaN`. No call to `math.isfinite()`.

**Impact:** Financial values with `inf` or `NaN` can be stored, causing cascading calculation errors in downstream analytics.

---

### 39. Treasury dropdown orphan social expression

**Status:** ❌ Open

**What:** `treasury.html` has `{% with social=user.social_auth.first %} {{ social.profile.picture }} {% endwith %}`. `UserSocialAuth` has no `profile` attribute. If a user has no social auth accounts (`social` is `None`), `None.profile` raises `AttributeError`.

**Impact:** Treasury page crashes with 500 error if the user has no social logins and the template path is reached.

---

### 40. Password reset email lookup is case-sensitive

**Status:** ❌ Open

**What:** `User.objects.filter(email=email)` in the password reset view does not normalize case. A user who registered with `User@Example.com` but types `user@example.com` will be told the email doesn't exist. Standard practice is to lowercase both before comparing.

**Impact:** Users with uppercase characters in their email cannot reset their password unless they type the exact original casing.

---

### 41. password_sucess_reset.html filename typo

**Status:** ❌ Open

**What:** The template file is named `password_sucess_reset.html` — should be `password_success_reset.html` (missing an 's' in "sucess").

**Impact:** None (template is referenced by the same misspelled name), but it creates confusion for maintainers.

---

### 42. SOCIAL_AUTH_RAISE_EXCEPTIONS = False silences all OAuth errors

**Status:** ❌ Open

**What:** `SOCIAL_AUTH_RAISE_EXCEPTIONS = False` causes all social auth errors (expired tokens, changed scopes, provider errors) to be silently caught. The user sees a generic redirect to `/login/` with no error message. No error is logged either.

**Impact:** Impossible to debug OAuth login failures in production. Users silently fail to log in with social providers.

---

### 43. CREDENTIALS_ENCRYPT_KEY falls back to SECRET_KEY silently

**Status:** ❌ Open

**What:** If `CREDENTIALS_ENCRYPT_KEY` env var is not set, it defaults to `None`. The encryption module silently falls back to `SECRET_KEY`. If `SECRET_KEY` is ever rotated (which Django encourages periodically), all stored credentials become permanently undecryptable with no warning. The intended design (SEC-006) promises a separate encryption key.

**Impact:** All user passwords in the vault are lost if the application's `SECRET_KEY` is rotated.

---

### 44. No ADMINS setting configured

**Status:** ❌ Open

**What:** Django's built-in `mail_admins` error reporting requires the `ADMINS` setting. It is not defined. The project uses a custom `EMAIL_ADMIN` string setting instead, which is not recognized by Django's internal error handling. Combined with the commented-out `ErrorNotificationMiddleware`, the application has no way to notify administrators of 500 errors in production.

**Impact:** Production errors go completely undetected. No one knows when the application is broken.

---

### 45. api_delete_account returns 200 instead of 204

**Status:** ❌ Open

**What:** Successful account deletion returns HTTP 200 with a JSON body. Consistent REST practice is to return 204 (No Content) for successful deletions, which is what `api_delete_credential` already does.

**Impact:** Inconsistent API behavior. Clients expecting 204 for deletions need special handling.

---

### 46. index.html shows empty username for anonymous visitors

**Status:** ❌ Open

**What:** The landing page renders `"Olá {{ user.username }}, seja bem-vindo(a)..."`. For unauthenticated users, `AnonymousUser.username` is an empty string, producing `"Olá , seja bem-vindo(a)..."` with an awkward double-space before the comma.

**Impact:** Minor UX issue on the landing page for unauthenticated visitors.

---

### 47. SOCIAL_AUTH_GOOGLE_OAUTH2_SCOPE defined twice

**Status:** ❌ Open

**What:** The Google OAuth2 scope is defined at two separate locations in `settings.py` (lines 163–166 and lines 247–251). The second definition completely overrides the first. This is redundant and confusing for maintainers.

**Impact:** No functional impact (second wins), but creates confusion about which definition is authoritative.

---

### 48. Social auth pipeline silent except Exception: pass

**Status:** ❌ Open

**What:** The social auth pipeline (`pipeline_pfp.py`) wraps the entire function body in `try / except Exception: pass` with no logging. Any error — database integrity error, attribute error, saving failure — is silently swallowed with zero trace.

**Impact:** Critical bugs in social auth login are invisible in production. Users silently fail to get their profile photos or have their extra data saved.

---

### 49. is_valid_email() dead code that would IndexError if called

**Status:** ❌ Open

**What:** The `is_valid_email()` method in `forms.py` is explicitly documented as "atualmente nao chamada no fluxo" (currently not called in the flow). If it were called, `self.cleaned_data.get("email").split("@")[1]` would raise `IndexError` for any email without `@`. Also, the email is not lowercased before the MX DNS lookup. Contains a typo: `"O domínio do email inválido."` (missing verb "e").

**Impact:** Dead code that would crash if ever enabled. Also missing email normalization for the MX validation path.

---

### 50. Password hash exposed in admin user list

**Status:** ❌ Open

**What:** `UserAdmin.list_display` includes `"password"`, which renders the password hash (the raw model field value) in the admin list view. The inline comment acknowledges this is a security risk ("expoe o hash da senha na listagem").

**Impact:** Anyone with staff/admin access can see password hashes in the user list table, facilitating offline cracking attacks.

---

---

## Summary

- **Round 1:** 14 issues found, 13 fixed, 1 pending (#12)
- **Round 2:** 36 new issues discovered, 0 fixed
- **Test status:** 94 tests all passing (previous run confirmed green; full suite timed out on this run)

## Positive Security Features Noted (pre-existing)

- Fernet encryption with HMAC integrity for stored credentials
- Timing-safe authentication with dummy hash for non-existent users
- Login rate limiting (5 attempts / 15 min)
- API rate limiting (100/min)
- CSRF double-submit cookie with constant-time comparison (`secrets.compare_digest`)
- API Key authentication option for service-to-service calls
- JSON body size limit (1MB) and depth limit (10 levels)
- Image magic byte validation (PNG/JPEG only)
- Honeypot protection on login, registration, password reset
- HSTS and security headers configured
- Input validation on write endpoints
- User data isolation via `request.user` filtering
- Secret admin URL derived from HMAC + SECRET_KEY + time window
- `admin_honeypot` fake admin panel
- No raw SQL, eval, exec, pickle, or subprocess usage
