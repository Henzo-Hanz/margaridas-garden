# QA Report — Margarida's Garden (Rebuild)

**Date:** 2026-06-12  
**Tests run:** 94 | **Passed:** 79 | **Failed/Errored:** 15  
**Security/Code Quality issues found:** 8  

---

## Summary

| # | Type | Severity | Title |
|---|------|----------|-------|
| 1 | Test | High | Honeypot blocks login and registration form submissions |
| 2 | Test | High | Credential API tests missing auth headers for write operations |
| 3 | Bug | High | CSRF middleware blocks API Key when CSRF checks are enforced |
| 4 | Test | Medium | CSRF cookie extraction has null reference bug |
| 5 | Bug | Medium | Null byte injection causes database error |
| 6 | Security | High | `DEBUG` defaults to `True` when `.env` is missing |
| 7 | Security | High | Profile photo upload (`save_pfp`) has no `@login_required` |
| 8 | Bug | High | Profile photo serving (`serve_pfp`) returns `None` on missing user |
| 9 | Security | Medium | Profile photo upload has no decompression bomb protection |
| 10 | Security | Medium | Login rate limiter is IP-only with race condition |
| 11 | Security | Medium | Template variable in JS string without `escapejs` filter |
| 12 | Ops | Medium | Error notification middleware is commented out |
| 13 | Security | Low | `debug/session-info` endpoint exposed in production URL namespace |
| 14 | Bug | Low | `BASE_URL` computation is buggy (first char doubled) |

---

## Issue Details

### 1. Honeypot blocks login and registration form submissions

**Affected tests (7):** `test_login_with_correct_credentials`, `test_login_invalid_email_format`, `test_login_wrong_password`, `test_login_nonexistent_email`, `test_login_sql_injection_attempt`, `test_cadastro_successful`, `test_cadastro_duplicate_email_xss_attempt`

**What:** The `@check_honeypot` decorator on login/cadastro views requires a `botfield` field in POST data. Tests don't include it, so all form submissions fail validation. The tests were written before honeypot was added.

**Fix:** Either include `botfield` in test POST data, or disable honeypot validation in tests (e.g. via `settings.HONEYPOT_ENABLED`).

---

### 2. Credential API tests missing auth headers for write operations

**Affected tests (5):** `test_credentials_create_valid`, `test_credentials_create_missing_fields`, `test_credentials_update_unauthorized`, `test_credentials_delete_valid`, `test_credentials_delete_unauthorized`

**What:** Credential API POST/PUT/DELETE tests don't send API Key or CSRF token. The `@api_csrf_or_token_auth` decorator returns 403. Expense/income API tests correctly use `_auth_headers()`. Inconsistent test implementation.

**Fix:** Add `**self._auth_headers()` to credential write test requests.

---

### 3. CSF Middleware blocks API Key when CSRF checks are enforced

**Affected test:** `test_api_post_with_api_key_accepted`

**What:** `@api_csrf_or_token_auth` decorator checks API Key as alternative to CSRF, but views aren't `@csrf_exempt`. Django's CsrfViewMiddleware runs first and returns 403. API Key auth path is effectively dead code when CSRF checks are enforced.

**Fix:** Add `@csrf_exempt` to API views that use `@api_csrf_or_token_auth`, or refactor decorator to handle middleware interaction.

---

### 4. CSRF cookie extraction has null reference bug

**Affected test:** `test_api_post_with_csrf_token_accepted`

**What:** `self.client.cookies.get('csrftoken', '').value` — when CSRF cookie isn't present (unauthenticated GET redirects without setting cookie), `.get()` returns `''`, and `.value` raises `AttributeError`.

**Fix:** Check cookie exists before accessing `.value`, or login before fetching CSRF token.

---

### 5. Null byte injection causes database error

**Affected test:** `test_null_byte_injection`

**What:** Null byte (`\x00`) in string fields causes `ValueError` when saving to database. API doesn't sanitize null bytes.

**Fix:** Strip or reject null bytes in `parse_json_body_safe()` or input validators.

---

### 6. DEBUG defaults to True

**File:** `Rebuild/settings.py:31`

**What:** `env = environ.Env(DEBUG=(bool, True))` — if `.env` is missing, DEBUG=True, exposing stack traces and secrets in production.

**Fix:** Change default to `False`.

---

### 7. Profile photo upload has no authentication

**File:** `core/views.py` — `save_pfp` function

**What:** No `@login_required` decorator. Unauthenticated POST to `/save_pfp/` hits the view before failing on `AnonymousUser`.

**Fix:** Add `@login_required(login_url="/login/")` decorator.

---

### 8. Profile photo serving returns None on missing user

**File:** `core/views.py:1848` — `serve_pfp` function

**What:** `except User.DoesNotExist: pass` falls through to `return None`, causing 500 error.

**Fix:** Return `HttpResponseNotFound()` (404) instead of `None`.

---

### 9. Profile photo upload has no decompression bomb protection

**File:** `core/views.py` — `save_pfp` function

**What:** `Image.open()` without `Image.DecompressionBombCheck`. Crafted small file with huge declared dimensions can exhaust memory.

**Fix:** Verify pixel dimensions before loading full image data.

---

### 10. Login rate limiter is IP-only with race condition

**File:** `core/ratelimiters.py`

**What:** (a) Tracks by IP only — botnet bypasses limit. (b) No atomic increment — concurrent requests can exceed the intended counter limit.

**Fix:** Add per-email tracking, use `cache.incr()` atomic operation.

---

### 11. Template variable in JS string without escapejs

**File:** `core/templates/meu_perfil.html`

**What:** `"{{ user.username }}"` inside `<script>` tag. Auto-escape handles HTML but not JS context. Username with `\`, newlines, or Unicode can break out of string.

**Fix:** Use `{{ user.username|escapejs }}`.

---

### 12. Error notification middleware is commented out

**File:** `Rebuild/settings.py:95`

**What:** `#'utils.midlewares.ErrorNotificationMiddleware'` — server errors are silent in production.

**Fix:** Enable middleware or integrate error reporting tool (Sentry, etc.).

---

### 13. debug/session-info endpoint in production URLs

**File:** `core/urls.py:67`

**What:** `/debug/session-info/` exposes session keys, user ID, email, username. Requires auth via API Key (no session check).

**Fix:** Gate behind `DEBUG=True` check, or remove from production URL patterns.

---

### 14. BASE_URL computation is buggy

**File:** `Rebuild/settings.py`

**What:** `f'https://{BASE_DOMAIN[0]}{ALLOWED_HOSTS[0]}'` — `BASE_DOMAIN[0]` takes only the first character, producing broken URLs like `https://mmargaridasgarden.com`.

**Fix:** Use `f'https://{ALLOWED_HOSTS[0]}'` or proper domain extraction.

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
