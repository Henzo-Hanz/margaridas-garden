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

## Positive Security Features Noted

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
