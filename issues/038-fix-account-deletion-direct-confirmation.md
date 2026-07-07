# [SECURITY] Fix account deletion for social login — direct confirmation

**Type:** AFK  
**Severity:** 🟡 MEDIUM  
**Blocked by:** #037 (MFA bypass fix — ensures mfa_completed session pattern is established first)

---

## What to build

### Problem

- Social login users (Google, GitHub, Steam, Discord) have `has_usable_password() = False`
- The delete account modal in `meu_perfil.html` requires a password field
- Social users can't provide a valid password → the backend either returns "Senha incorreta" or falls through to the email confirmation flow (token expires in 1h, email can fail, confusing UX)
- The existing issue #030 proposed email confirmation, but the user chose **direct confirmation** instead

### Solution — direct confirmation (no email, no password)

For users without a usable password, replace the password requirement with a simple two-step confirmation:
1. User types their username to confirm identity
2. User types "DELETAR" to confirm intent

#### Implementation

**1. Backend — `api_delete_account` in `core/views.py`:**

```python
@api_csrf_or_token_auth
@api_rate_limit(action="delete_account")
def api_delete_account(request):
    if request.method != "POST":
        return JsonResponse({"detail": "Método não permitido"}, status=405)

    data = parse_json_body_safe(request)

    if request.user.has_usable_password():
        password = data.get("password", "") if data else ""
        if not request.user.check_password(password):
            return JsonResponse({
                "detail": "Senha incorreta. A exclusão requer confirmação da senha."
            }, status=403)
        user = request.user
        auth_logout(request)
        user.delete()
        return JsonResponse({"detail": "Conta deletada com sucesso"}, status=204)

    # Social login user — direct confirmation (username + "DELETAR")
    username = data.get("username", "") if data else ""
    confirmation = data.get("confirmation", "") if data else ""

    if username != request.user.username:
        return JsonResponse({
            "detail": "Nome de usuário incorreto."
        }, status=400)

    if confirmation != "DELETAR":
        return JsonResponse({
            "detail": "Confirmação incorreta. Digite 'DELETAR' para confirmar."
        }, status=400)

    user = request.user
    auth_logout(request)
    user.delete()
    return JsonResponse({"detail": "Conta deletada com sucesso"}, status=204)
```

Remove the email confirmation flow entirely (the cache token, `send_mail`, `confirm_delete_account` view and its URL pattern).

**2. Frontend — delete modal in `meu_perfil.html`:**

The modal currently has a password field. Modify it to conditionally show either the password field or the username + "DELETAR" confirmation based on whether the user has a usable password.

Add a data attribute or template variable to signal this:

```html
{% if user.has_usable_password %}
  <label for="delete-password">Digite sua senha para confirmar:</label>
  <input type="password" id="delete-password" name="password" required>
{% else %}
  <label for="delete-username">Digite seu nome de usuário:</label>
  <input type="text" id="delete-username" name="username" required placeholder="{{ user.username }}">
  <label for="delete-confirmation">Digite <strong>DELETAR</strong> para confirmar:</label>
  <input type="text" id="delete-confirmation" name="confirmation" required placeholder="DELETAR">
{% endif %}
```

Update the JS handler to detect which flow to use and send the appropriate JSON body:

```javascript
// If no usable password, send username + confirmation instead
if (!document.getElementById('delete-password')) {
    body = JSON.stringify({
        username: document.getElementById('delete-username').value,
        confirmation: document.getElementById('delete-confirmation').value,
    });
} else {
    body = JSON.stringify({
        password: document.getElementById('delete-password').value,
    });
}
```

## Acceptance criteria

- [ ] User WITH usable password: delete modal shows password field, backend validates password
- [ ] User WITHOUT usable password (social): delete modal shows username + "DELETAR" fields
- [ ] Social user with correct username + "DELETAR" → account deleted → 204 → redirect to /
- [ ] Social user with wrong username → 400 "Nome de usuário incorreto"
- [ ] Social user with wrong confirmation → 400 "Confirmação incorreta"
- [ ] Password user with wrong password → 403 "Senha incorreta"
- [ ] Email confirmation flow removed (no more cache tokens, no more confirmation emails)
- [ ] `confirm_delete_account` view and its URL pattern removed
- [ ] CSRF + session auth still required (decorator unchanged)

## Blocked by

- #037 (MFA bypass fix) — establishes the mfa_completed session pattern; the new code should align with that pattern but doesn't strictly depend on it. Can be implemented in parallel or after.

## Supersedes

- #030 — this replaces the email confirmation approach with direct confirmation
