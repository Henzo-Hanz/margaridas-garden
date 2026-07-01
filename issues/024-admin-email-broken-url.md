## Parent issue

Reported during QA session

## What's wrong

The server startup notification email (`init_admin_email`) constructs the admin URL incorrectly, producing a completely unusable link.

The function reads `settings.ALLOWED_HOSTS` which is a **list** (e.g., `['localhost:8000', '127.0.0.1:8000', 'testserver']`), but uses it directly in string interpolation as if it were a single host string:

```python
allowed_host = settings.ALLOWED_HOSTS  # this is a list
base_url = f"{settings.BASE_URL}{allowed_host}/"
admin_url = f"{base_url}{allowed_host}/{_current_secret}/"
```

When `ALLOWED_HOSTS` is cast to string, Python renders it as `['localhost:8000', '127.0.0.1:8000', 'testserver']` including brackets and quotes. The resulting admin URL in the email becomes something like:

```
http://localhost:8000['localhost:8000', '127.0.0.1:8000']/['localhost:8000', '127.0.0.1:8000']/secret-slug/
```

This is effectively broken — the link cannot be clicked or used to reach the admin panel.

## What I expected

The startup email should contain a valid, clickable admin URL using the first allowed host (or the `BASE_DOMAIN` setting), similar to how `BASE_URL` is constructed in `settings.py`.

## Steps to reproduce

1. Deploy the application or start the server locally
2. The `init_admin_email` function runs during startup
3. An email is sent with the admin URL
4. The URL contains the string representation of the ALLOWED_HOSTS list instead of a proper hostname

## Additional context

This is likely a regression from the fix for issues #14 and #17. Before those fixes, `settings.py` used `ALLOWED_HOSTS[0]` directly in `BASE_URL`. The fix moved `BASE_URL` to use `BASE_DOMAIN` but the `init_admin_email` function in `utils/email_admin.py` was not updated to match the new approach.

The fix should either extract a single host from `ALLOWED_HOSTS` or use `settings.BASE_DOMAIN` consistently. Note that `BASE_DOMAIN` already defaults to `'localhost'` when not set.
