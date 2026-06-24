# [Security] Signup error message leaks registered email addresses

## What's wrong

During user registration (`/cadastro/`), the error message returned when a user tries to sign up with an already-registered email is "E-mail inválido" (returned from the `clean_email` validator). While the message itself is generic, the **behavior differs** depending on whether the email exists:

- **Email exists** → `clean_email()` fails with "E-mail inválido". The password validation never runs, so only email-related errors appear.
- **Email does not exist** → `clean_email()` passes, `clean_password()` runs. Password validation errors (like "Senha deve ter pelo menos 8 caracteres" or strength criteria) are shown.

An attacker can distinguish these two error patterns by submitting an email with a valid format but weak/no password — if they get a password error, the email is not registered; if they get "E-mail inválido", the email IS registered.

This is an email enumeration vulnerability.

## What I expected

The registration form should always show the same error behavior regardless of whether the email exists. A single generic error message should cover both cases — e.g. "Não foi possível criar a conta. Verifique os dados e tente novamente." — without revealing whether the specific email is already registered.

## Steps to reproduce

1. Navigate to `/cadastro/`.
2. Enter a known-existing email address (e.g. one you've already registered).
3. Enter any password (valid or invalid) and submit.
4. Observe the error message: "E-mail inválido" — only on the email field.
5. Now enter a non-existent email address.
6. Enter a short password (e.g. "abc") and submit.
7. Observe the error message: "Senha deve ter pelo menos 8 caracteres" — a different error on a different field.
8. The difference in error type reveals which emails are registered.

## Additional context

This is a well-known security issue (CWE-204: Observable Response Discrepancy). The fix should ensure the validation order is consistent: always validate both email and password before returning any error, or return a single generic "registration failed" message regardless of which specific validation failed. The `clean()` method instead of separate `clean_email()` and `clean_password()` would allow unified error handling.
