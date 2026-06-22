# [MFA] Fix FIDO2 domain — invalid underscore in `MFA_DOMAIN` and externalize to env var

**Type:** AFK  
**Severity:** 🟠 HIGH  
**Blocked by:** None — can start immediately

---

## What to build

Fix `MFA_DOMAIN` in `Rebuild/settings.py` which currently contains an underscore in the hostname (`margaridas_garden.vercel.app`). Underscores are not permitted in domain names per RFC 1123, and the FIDO2/WebAuthn standard requires the Relying Party ID to be a valid registrable domain. Browsers enforce this strictly — key registration and authentication both fail when the RP ID is invalid.

The actual Vercel deployment domain uses a hyphen: `margaridas-garden.vercel.app`.

Additionally, externalize this setting to an environment variable so it can be correctly configured per environment (local dev vs. staging vs. production) without hardcoding.

Current (broken):
```python
MFA_DOMAIN = "https://margaridas_garden.vercel.app"
```

Fixed:
```python
MFA_DOMAIN = env.str('MFA_DOMAIN', default='https://margaridas-garden.vercel.app')
```

Also update `.env.example` to document the new `MFA_DOMAIN` variable.

## Acceptance criteria

- [ ] `MFA_DOMAIN` no longer contains an underscore in the hostname
- [ ] `MFA_DOMAIN` is read from the `MFA_DOMAIN` environment variable with a sensible default
- [ ] `.env.example` documents `MFA_DOMAIN` with an example value
- [ ] FIDO2 key registration does not immediately fail with an RP ID error in a browser
- [ ] Existing TOTP and recovery code flows are unaffected by this change

## Blocked by

None — can start immediately
