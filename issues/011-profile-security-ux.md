# [Profile] Missing individual device removal and input validation crash on security modal

## What's wrong

Three issues in the security section of "Meu Perfil" (`/meu_perfil/`):

**1. Missing "remover apenas um dispositivo" button** — The trusted devices list shows each device's expiry date, method, and interval, but there is no per-device delete button. Users can only "Revogar todos os dispositivos" (revoke all), which is destructive. There is no way to remove a single trusted device (e.g. an old phone the user no longer uses).

**2. Trusted device info is incomplete** — The display shows only `expires_at`, `trusted_at`, `method`, and `interval_days`. It does not show device-identifying information (e.g. browser name, IP prefix, or last-used timestamp context), making it impossible for the user to identify which device is which in the list.

**3. `mfa_trust_days` input crashes on unexpected values** — The security modal's interval selector sends the raw POST value to `int()` without try/except validation. If a manipulated or unexpected value is sent (non-numeric), the view crashes with a 500 error instead of returning a user-friendly error message.

## What I expected

1. Each trusted device row should have a "Remover" button that calls a per-device revocation endpoint (e.g. `DELETE /mfa/device/<id>/`).
2. Each device row should show identifying information (browser, IP prefix, or device name) so the user knows which device they are removing.
3. The interval submit handler should wrap `int()` in a try/except and return `messages.error` instead of crashing.

## Steps to reproduce

**For issue 1 (missing individual removal):**
1. Log in and navigate to `/meu_perfil/`.
2. Click "Meus padrões de segurança" to open the security modal.
3. Look at a trusted device entry — there is no "Remover" or "Excluir" button on individual items.
4. Only "Revogar todos os dispositivos" is available, which deletes all devices.

**For issue 2 (missing device identification):**
1. Register multiple devices (e.g. from different browsers or computers).
2. Open the security modal in `/meu_perfil/`.
3. All devices show the same limited info — there is no way to distinguish which device is which.

**For issue 3 (crash on invalid input):**
1. Send a POST to `/meu_perfil/` with `mfa_trust_days=abc` (non-numeric).
2. The view crashes with `ValueError` and returns HTTP 500.

## Additional context

The frontend `<select>` dropdown limits values to 7, 14, or 30, so the crash would not occur via normal usage. But a malicious request or future frontend change without corresponding backend hardening would trigger a 500. The revoke-all is the only device management action available today; there is no single-device-revoke endpoint or URL registered in the URL configuration.
