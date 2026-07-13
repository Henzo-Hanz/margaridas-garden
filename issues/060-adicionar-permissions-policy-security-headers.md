# [Security] Add missing `Permissions-Policy` header and tighten security headers

**Severity:** 🟡 Medium  
**Type:** AFK  
**Blocked by:** None

---

## What's missing

The following security headers are either missing or could be improved:

### 1. Missing `Permissions-Policy` header
Currently absent from all responses. Should restrict browser APIs that this application doesn't need. Recommended minimum:

```
Permissions-Policy: camera=(), microphone=(), geolocation=(), interest-cohort=(), browsing-topics=()
```

### 2. `Cross-Origin-Opener-Policy` could be stricter
Currently `same-origin-allow-popups`. Since this app doesn't need cross-origin popup window access, it should be:

```
Cross-Origin-Opener-Policy: same-origin
```

### 3. `Cross-Origin-Resource-Policy` is missing
Recommended to prevent other sites from embedding resources:

```
Cross-Origin-Resource-Policy: same-origin
```

---

## How to implement

Add these headers in Django middleware or in `settings.py` using `django-csp` or custom middleware:

Option A — Custom middleware in `core/middleware.py`:
```python
class SecurityHeadersMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response['Permissions-Policy'] = 'camera=(), microphone=(), geolocation=(), interest-cohort=(), browsing-topics=()'
        response['Cross-Origin-Resource-Policy'] = 'same-origin'
        return response
```

Then add `'core.middleware.SecurityHeadersMiddleware'` to `MIDDLEWARE` in `settings.py`.

Option B — Configure via Vercel's `vercel.json`:
```json
{
  "headers": [
    {
      "source": "/(.*)",
      "headers": [
        { "key": "Permissions-Policy", "value": "camera=(), microphone=(), geolocation=(), interest-cohort=()" },
        { "key": "Cross-Origin-Resource-Policy", "value": "same-origin" }
      ]
    }
  ]
}
```

---

## Acceptance criteria

- [ ] `Permissions-Policy` header is present on all responses
- [ ] `Cross-Origin-Resource-Policy: same-origin` header is present
- [ ] `Cross-Origin-Opener-Policy` is `same-origin` (not `same-origin-allow-popups`)
- [ ] Verified with `curl -s -D - -o nul https://.../ | Select-String -Pattern "Permissions|Resource-Policy|Opener"`

---

## Blocked by

None — can start immediately.
