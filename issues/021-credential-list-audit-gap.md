## Parent issue

Reported during QA session

## What's wrong

The credential list endpoint (`GET /api/passwords?show_password=true`) returns all user passwords in plain text but does NOT register any entry in the access audit log (`CredentialAccessLog`). The reveal endpoint (`/api/passwords/<id>/reveal`) correctly logs each reveal or copy action with IP address and timestamp.

This means a compromised session can silently export every stored password of the user without leaving any trace for the user or admin to detect.

## What I expected

When passwords are decrypted and returned through the list endpoint (with `show_password=true`), each decryption should be logged to the access audit log just like the reveal endpoint does — at minimum recording which user accessed which credentials and from which IP.

## Steps to reproduce

1. Log in as any user
2. Call `GET /api/passwords?show_password=true` (with CSRF token)
3. Observe that all passwords are returned in plain text
4. Check the `CredentialAccessLog` table — no entries are created
5. Repeat with `GET /api/passwords/<id>/reveal` — an entry IS created in the audit log

## Additional context

The `api_list_credentials` view (`core/views.py`) decrypts every credential's password when `show_password=true` but has no loop calling `CredentialAccessLog.objects.create()`. The reveal view has this call. Both endpoints should be consistent in their audit logging behavior.

The severity is Medium because the endpoint still requires authentication and CSRF/API-Key protection, so it's not accessible without a valid session. But once an attacker has session access, they can dump all passwords silently.
