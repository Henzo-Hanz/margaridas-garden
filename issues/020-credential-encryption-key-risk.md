# [Security] Credential encryption key falls back to SECRET_KEY — rotation permanently locks vault

## What's wrong

The credential vault encryption (`core/security.py`) has a fallback mechanism: if `CREDENTIALS_ENCRYPT_KEY` environment variable is not set, it derives the Fernet encryption key from `settings.SECRET_KEY`:

```python
if hasattr(settings, 'CREDENTIALS_ENCRYPT_KEY') and settings.CREDENTIALS_ENCRYPT_KEY:
    return _derive_fernet_key(settings.CREDENTIALS_ENCRYPT_KEY)
return _derive_fernet_key(settings.SECRET_KEY)
```

This creates two problems:

**1. SECRET_KEY rotation destroys the credential vault** — Django recommends periodic rotation of `SECRET_KEY`. If `SECRET_KEY` is rotated without first setting `CREDENTIALS_ENCRYPT_KEY` to the original derived key, all encrypted credentials become permanently undecipherable. Every `decrypt_password()` call will raise `InvalidToken`, and the user will lose access to all stored passwords.

**2. No key rotation mechanism** — There is no way to re-encrypt existing credentials with a new key. If the key needs to change (security incident, team member departure, compliance requirement), every credential must be decrypted with the old key and re-encrypted with the new key — but there is no such migration script or management command.

**3. SECRET_KEY is not documented as a sensitive encryption key** — `.env.example` does not document `CREDENTIALS_ENCRYPT_KEY`, so a new developer setting up the project will default to the `SECRET_KEY` fallback without realizing that changing `SECRET_KEY` later will lock the credential vault.

## What I expected

1. `CREDENTIALS_ENCRYPT_KEY` should be **required** (no fallback to `SECRET_KEY`). The credential vault key should be independent from the session/auth key.
2. If an existing deployment falls back to `SECRET_KEY`, a migration plan should be documented: set `CREDENTIALS_ENCRYPT_KEY` to the current derived key value, then verify all credentials can be decrypted, then rotate `SECRET_KEY` separately.
3. A management command should exist to re-encrypt all credentials with a new key (key rotation).
4. `.env.example` should document `CREDENTIALS_ENCRYPT_KEY` as a required variable.

## Steps to reproduce

1. Deploy the application without setting `CREDENTIALS_ENCRYPT_KEY`.
2. Create some credentials via the Garden (password vault).
3. Change `SECRET_KEY` in the environment.
4. Restart the application.
5. Try to reveal or use any stored credential — every decryption fails with `InvalidToken`.
6. The credential vault is permanently locked with no recovery path.

## Additional context

This is acknowledged in the codebase with a comment in settings.py: "Fallback intencional para SECRET_KEY quando CREDENTIALS_ENCRYPT_KEY nao for definido". The `security.py` module also warns: "Se CREDENTIALS_ENCRYPT_KEY for alterada, todas as senhas existentes se tornam indecifraveis". The `PASSWORD_HASHERS` fallback comment "fix this later" signals a pattern of deferred security hardening.
