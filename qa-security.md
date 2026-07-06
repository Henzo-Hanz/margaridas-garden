# Security Penetration Test Report

**Target:** `https://rebuild-margaridas-garden.vercel.app/`  
**Date:** 2026-07-06  
**Methodology:** Grey-box penetration testing (source code available, no credentials provided)  

---

## Summary

| Category | Status |
|----------|--------|
| Authentication Bypass | ✅ Protected |
| SQL Injection | ✅ Protected |
| XSS (Reflected) | ✅ Protected |
| CSRF | ✅ Protected |
| Rate Limiting | ✅ Active |
| Session Hijacking | ✅ Protected |
| Information Disclosure | ✅ Protected |
| Path Traversal | ✅ Protected |
| Open Redirect | ✅ Protected |
| CORS Misconfiguration | ✅ Protected |
| Host Header Injection | ✅ Protected |

---

## 1. Reconnaissance

### Mapped Endpoints

| Endpoint | Status | Notes |
|----------|--------|-------|
| `/` | 200 | Landing page |
| `/login/` | 200 | Login form (honeypot + CSRF) |
| `/cadastro/` | 200 | Registration form (honeypot + CSRF + CAPTCHA) |
| `/dashboard/` | 302 -> `/login/` | Requires auth |
| `/api/passwords` | 401 | Requires auth |
| `/api/treasury/expenses` | 401 | Requires auth |
| `/api/treasury/incomes` | 401 | Requires auth |
| `/admin/` | 200 | Django admin (requires auth to use) |
| `/logout/` | 405/401 | POST only |
| `/mfa/` | 302 -> `/login/` | Requires auth |
| `/temas/` | 302 -> `/login/` | Requires auth |
| `.env`, `.git/`, `Procfile`, etc. | 404 | Not exposed |

### Security Headers

| Header | Value | Verdict |
|--------|-------|---------|
| `Strict-Transport-Security` | `max-age=31536000; includeSubDomains; preload` | ✅ |
| `X-Frame-Options` | `DENY` | ✅ |
| `X-Content-Type-Options` | `nosniff` | ✅ |
| `Referrer-Policy` | `same-origin` | ✅ |
| `Content-Security-Policy` | Present (see details below) | ⚠️ |
| `Permissions-Policy` | MISSING | ❌ |
| `X-XSS-Protection` | MISSING | ❌ (deprecated) |
| `Set-Cookie` | `Secure; HttpOnly; SameSite=Lax` | ✅ |

---

## 2. Authentication Testing

### 2.1 SQL Injection on Login
**Result: Protected** ✅

All SQLi payloads rejected:
- `' OR '1'='1` → 200 (form re-rendered)
- `admin'--` → 200
- `'; DROP TABLE users--` → 200
- `' UNION SELECT 1,2,3,4,5--` → 200

No SQLi payload bypassed authentication (no 302 redirect on malicious input).

### 2.2 Brute Force / Rate Limiting
**Result: Protected** ✅

- After 5 failed login attempts (per email or per IP), login is blocked for 15 minutes
- Response shows: *"Muitas tentativas. Aguarde 15 minutos antes de tentar novamente."*
- Rate limiting uses DatabaseCache (PostgreSQL) which persists across Vercel cold starts
- Based on `LOGIN_RATE_LIMIT = 5`, `LOGIN_RATE_TIMEOUT = 900`

### 2.3 Timing Attack
**Result: Protected** ✅

Login uses `timing_safe_authenticate` (constant-time comparison):
- Valid email format: ~1.2s response regardless of whether user exists
- Empty email: ~0.2s (rejected early by form validation, not auth)
- No timing difference between existing and non-existing emails

### 2.4 CSRF Protection
**Result: Protected** ✅

- CSRF cookie set on first GET (`Secure, HttpOnly, SameSite=Lax`)
- Hidden form field `csrfmiddlewaretoken` validated on POST
- Referer/Origin header required matching the site origin
- POST without Referer → 403 Forbidden
- POST without CSRF token → 403 Forbidden
- POST without CSRF cookie → 403 Forbidden

### 2.5 Honeypot Protection
**Result: Protected** ✅

- Hidden field `botfield` present on all forms (login, registration)
- `HONEYPOT_VALUE = ''` — field must be sent AND empty
- Field omitted from POST → 400 "Honey Pot Error"
- Field filled with value → 403

### 2.6 CAPTCHA on Registration
**Result: Protected** ✅

- `django-simple-captcha` image-based CAPTCHA on `/cadastro/`
- Server-side validation (cannot bypass)
- Captcha hash tied to session (cannot reuse from different session)
- Empty/wrong answer → form re-rendered with "Campo inválido" error

### 2.7 Session Hijacking / Fixation
**Result: Protected** ✅

- Session ID cookie: `Secure, HttpOnly, SameSite=Lax`
- Fake session ID → redirected to login (session rejected)
- No session ID in URL

---

## 3. API Security Testing

### 3.1 Authentication Required
**Result: Protected** ✅

All API endpoints return `401 {"detail": "Autenticacao necessaria"}` without valid session.

### 3.2 CSRF / API Key Enforcement
**Result: Protected** ✅

`@api_csrf_or_token_auth` decorator:
- Safe methods (GET, HEAD, OPTIONS): requires authentication
- Mutating methods (POST, PUT, DELETE): requires `X-CSRFToken` header matching cookie, or `X-API-Key`
- Invalid API key → `403 {"detail": "API Key invalida"}`
- Missing CSRF/API key → `403 {"detail": "CSRF token ou API Key necessario..."}`

### 3.3 API Rate Limiting
**Result: Protected** ✅

- Default: 100 requests per 60 seconds per action
- Password reveal: 5 requests per 60 seconds (`action='reveal_credential'`)
- Rate limited response: `429 {"detail": "Limite de requisicoes excedido."}` with `Retry-After` header
- Cache failures → 429 with error notification

### 3.4 JSON Body Validation
**Result: Protected** ✅

`parse_json_body_safe`:
- Max body size: 1 MB
- Max JSON depth: 10
- Null byte stripping (`\x00` removed from strings)
- Invalid JSON → returns `None`

---

## 4. Injection Testing

### 4.1 SQL Injection
**Result: Protected** ✅

- Login: uses Django ORM + `timing_safe_authenticate`
- API: Django ORM with parameterized queries
- All tested SQLi payloads rejected

### 4.2 Cross-Site Scripting (XSS)
**Result: Protected** ✅

- `<script>alert(document.cookie)</script>` in username: not reflected in response
- Django template auto-escape (HTML entity encoding)
- CSP helps mitigate any bypass: `script-src 'self' 'unsafe-inline' https:`

### 4.3 Path Traversal
**Result: Protected** ✅

- `../../../etc/passwd` → 404/400
- Static files not directly accessible from web root
- Static files served via Django staticfiles (urls.py routing)

---

## 5. Information Disclosure

### 5.1 Sensitive Files
**Result: Protected** ✅

All tested paths return 404:
- `.env`, `.git/config`, `.git/HEAD`, `Procfile`, `vercel.json`
- `runtime.txt`, `requirements.txt`, `manage.py`, `db.sqlite3`
- `package.json`, `package-lock.json`

### 5.2 Error Messages
**Result: Protected** ✅

- No stack traces in production
- Form validation errors don't reveal internal details
- Login errors are generic (no "user not found" vs "wrong password")

### 5.3 Admin Page
**Result: Protected** ✅

- `/admin/` renders Django admin login page
- No version info exposed
- Requires authentication to use admin functionality

---

## 6. Transport & Network Security

### 6.1 CORS
**Result: Protected** ✅

No `Access-Control-Allow-Origin` header — browsers will block cross-origin reads.

### 6.2 Host Header Injection
**Result: Protected** ✅

- Malicious Host headers → 400 or 404
- No password reset or redirect URL generation using Host header

### 6.3 Open Redirect
**Result: Protected** ✅

- `?next=https://evil.com` on login → does NOT redirect
- Next parameter validated by Django's `redirect_authenticated_user` logic

---

## 7. Issues Found

### 7.1 CSP includes `unsafe-inline` on script-src
**Severity:** Low  
**File:** `Rebuild/settings.py:CSP_SCRIPT_SRC`  
**Detail:** CSP includes `'unsafe-inline'` on `script-src`, which reduces CSP's ability to prevent XSS. No `nonce` or `hash` is used. However, `'unsafe-eval'` is NOT present.

### 7.2 `Permissions-Policy` header missing
**Severity:** Informational  
**Detail:** The `Permissions-Policy` header is not set. This controls which browser APIs (camera, microphone, geolocation, etc.) the site can use.

### 7.3 No rate limiting on registration endpoint
**Severity:** Low  
**Detail:** No rate limiting was detected on `/cadastro/` — 5 rapid requests all returned 200. While CAPTCHA mitigates automated registration, there's no secondary rate limit on the endpoint itself.

### 7.4 `confirm_delete_account` uses GET for destructive action
**Severity:** Medium  
**File:** `core/views.py:2198`  
**Detail:** Account deletion confirmation uses a GET request (no `@require_POST` decorator). The endpoint is protected by a cache-based token with 1-hour expiry, but GET can be triggered by:
- Browser link preloading
- Email verification bots
- Accidentally clicking the email link

**Recommendation:** Change to `@require_POST` or add a confirmation step.

### 7.5 No rate limiting on unauthenticated API requests
**Severity:** Informational  
**Detail:** The `@api_rate_limit` decorator counts and blocks but requires the request to reach the wrapper function. Unauthenticated requests are rejected by `@api_csrf_or_token_auth` at `401` before reaching the rate limiter. This is by design but means an attacker can make unlimited 401-returning requests for DoS purposes.

---

## 8. Recommendations

### High Priority
- No high priority issues found.

### Medium Priority
1. **Change `confirm_delete_account` to use POST:** Prevents accidental/inadvertent account deletion via link preloading.
   - File: `core/views.py:2198`
   - Change: Add `@require_POST` decorator

2. **Remove `unsafe-inline` from CSP `script-src`:** Use `'strict-dynamic'` + nonce/hash pattern for CSP Level 3 compliance
   - File: `Rebuild/settings.py`
   - Change: `CSP_SCRIPT_SRC = ["'strict-dynamic'", "'nonce-...'", "https:"]`

### Low Priority
3. **Add `Permissions-Policy` header:**
   - Add `Permissions-Policy: geolocation=(), camera=(), microphone=()` (or appropriate restrictions)

## 9. Test Commands Used

```bash
# Endpoint recon
python -c "import requests; base='https://rebuild-margaridas-garden.vercel.app'; [print(f'{ep:40s} {r.status_code}') for ep in ['/','/login/','/cadastro/','/dashboard/','/.env','/admin/','/api/passwords','/api/treasury/expenses'] for r in [requests.get(base+ep, timeout=15)]]

# Rate limiting test (10 rapid login attempts)
python -c "
import requests, re, time
s = requests.Session()
for i in range(10):
    r = s.get('https://rebuild-margaridas-garden.vercel.app/login/', timeout=15)
    csrf = re.search(r'name=\"csrfmiddlewaretoken\" value=\"([^\"]+)\"', r.text)
    r = s.post('https://rebuild-margaridas-garden.vercel.app/login/', data={
        'csrfmiddlewaretoken': csrf.group(1), 'username': 'test@test.com',
        'password': 'wrong', 'botfield': '',
    }, headers={'Referer': 'https://rebuild-margaridas-garden.vercel.app/login/'}, timeout=15)
    if 'Muitas tentativas' in r.text: print(f'RATE LIMITED at attempt {i+1}'); break
"

# SQLi test
import requests, re
s = requests.Session()
for payload in [\"' OR '1'='1\", \"admin'--\"]:
    r = s.get('https://rebuild-margaridas-garden.vercel.app/login/')
    csrf = re.search(r'name=\"csrfmiddlewaretoken\" value=\"([^\"]+)\"', r.text)
    r = s.post('https://rebuild-margaridas-garden.vercel.app/login/', data={
        'csrfmiddlewaretoken': csrf.group(1), 'username': payload,
        'password': payload, 'botfield': '',
    }, headers={'Referer': base + '/login/'})
    print(f'Payload: {payload[:20]:20s} Status: {r.status_code}')
```
