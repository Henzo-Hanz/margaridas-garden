# [MFA] FIDO2/WebAuthn "domínio inválido" error

## What's wrong

FIDO2 key registration and authentication fails with a "domínio inválido" (invalid domain) error because the `MFA_DOMAIN` setting contains underscores or is otherwise incompatible with WebAuthn requirements.

## Current behavior

The `MFA_DOMAIN` setting in `settings.py` is:
```python
MFA_DOMAIN = 'https://margaridas-garden.vercel.app'
```

WebAuthn (FIDO2) requires the RP (Relying Party) domain to be a valid origin without path, protocol, or unsupported characters. The current value includes `https://` and a path, which may cause WebAuthn validation failures in the browser.

## Root cause

This issue is already documented in `issues/003-fix-fido2-mfa-domain.md`. The `MFA_DOMAIN` value does not conform to the WebAuthn spec requirements for valid RP domains.

## Steps to reproduce

1. Ensure FIDO2 is enabled and properly configured
2. Navigate to `/mfa/create/FIDO2/`
3. Click "Criar chave FIDO2"
4. Browser's WebAuthn prompt appears but registration fails
5. Error shown via `alert()` in `fido2.js` (line 15 `.catch(alert)`)

## Suggested fix

Follow the fix outlined in `issues/003-fix-fido2-mfa-domain.md`:
- Set `MFA_DOMAIN` to just the hostname (e.g., `margaridas-garden.vercel.app`)
- Ensure domain has no underscores (the vercel.app domain should be fine)
- Test both registration and authentication flows

## See also
- `issues/003-fix-fido2-mfa-domain.md` — detailed fix description
- `core/templates/mfa/create_FIDO2.html` — FIDO2 setup template
- `core/templates/mfa/auth_FIDO2.html` — FIDO2 auth template
- `staticfiles/mfa/fido2.js` — client-side WebAuthn handling (uses `.catch(alert)`)
