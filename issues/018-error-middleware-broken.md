# [Infra] Error notification middleware has broken import and is commented out

## What's wrong

The `ErrorNotificationMiddleware` in the utils module has a critical import error that would crash the entire application if it were enabled.

**Problem 1 — Wrong import in `utils/midlewares.py`:**
The file imports settings with:
```python
from Rebuild import settings
```
Instead of the correct:
```python
from django.conf import settings
```

The incorrect import tries to import the `Rebuild.settings` module directly, which is a Python module (not the Django settings LazyObject). This would cause `AttributeError` when accessing `settings.DEBUG`, `settings.EMAIL_ADMIN`, and other Django settings attributes, because the module doesn't have these as module-level attributes — they're evaluated at runtime by django-environ.

**Problem 2 — Middleware is commented out:**
The middleware is commented out in `MIDDLEWARE` (line 98 of settings.py):
```python
#'utils.midlewares.ErrorNotificationMiddleware',
```
This means HTTP 500 errors and unhandled exceptions in production are never reported to the admin via email. Only explicit `notify_error()` calls in views produce notifications.

**Problem 3 — `notify_error` also uses the same settings import:**
The `notify_error` function at the top of `midlewares.py` also has `from Rebuild import settings`, which means any call to `notify_error()` from production code (including from ratelimiters and api_security) would also crash during `settings.DEBUG` evaluation.

## What I expected

1. The import should be `from django.conf import settings` — the standard Django pattern.
2. The `ErrorNotificationMiddleware` should be uncommented and active in production so that server errors are reported.
3. The import fix must be applied before enabling the middleware, otherwise it would crash all requests.

## Steps to reproduce

1. Add `'utils.midlewares.ErrorNotificationMiddleware'` back to the `MIDDLEWARE` list.
2. Deploy and visit any page.
3. The application crashes on startup or on the first request with `AttributeError` because `Rebuild.settings.DEBUG` doesn't exist as a module attribute — Django sets it on the `django.conf.settings` LazyObject, not on the module itself.

## Additional context

The typo in the filename (`midlewares.py` instead of `middlewares.py`) was already noted in the settings reference, both in the import path and the filename itself. Renaming the file would require updating the reference in settings.py and in any other files that import from it (e.g. `ratelimiters.py` and `api_security.py` import `notify_error` from `utils.midlewares`).
