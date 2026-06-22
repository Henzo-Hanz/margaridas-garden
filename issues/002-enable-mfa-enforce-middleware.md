# [MFA] Implement optional MFA skip — "Pular" button with session warning

**Type:** AFK  
**Severity:** 🟠 HIGH  
**Blocked by:** #001 — Fix MFA URL configuration

---

## What to build

MFA deve ser **completamente opcional**. O `MFAEnforceMiddleware` (que estava comentado) **não deve ser habilitado** — ele bloqueia o acesso a qualquer rota protegida se o usuário ainda não completou o passo MFA, o que contraria o design desejado.

O fluxo correto é:

```
Login com senha
    ├── usuário TEM chaves MFA  →  redireciona para /mfa/auth/<method>/
    │                                   ├── código correto  → dashboard ✅
    │                                   └── clica "Pular"   → warning flash → dashboard ⚠️
    └── usuário NÃO tem MFA    →  dashboard direto (ver issue #009 para o nudge banner)
```

O `CustomLoginView` (que herda de `MFALoginView`) já cuida do redirecionamento para `/mfa/auth/<method>/` quando o usuário tem chaves cadastradas — essa parte funciona sem o middleware.

O que precisa ser implementado é o **botão "Pular verificação MFA"** nas páginas de desafio:

1. Adicionar um botão "Pular por agora" nas templates `auth_TOTP.html`, `auth_FIDO2.html` e `auth_recovery.html`.
2. Criar uma view `SkipMFAView` (ou URL separada como `/mfa/skip/`) que:
   - Verifica que o usuário está em estado semi-autenticado válido (tem sessão de login, mas não completou MFA).
   - Define `request.session['mfa_skipped'] = True` para que o banner de aviso (issue #009) possa exibi-lo.
   - Chama `mfa.utils.set_mfa_verified(request)` **não** — deixa sem verificar, apenas sinaliza o skip.
   - Redireciona para `LOGIN_REDIRECT_URL` com uma mensagem flash de aviso (`messages.warning`): _"Você pulou a verificação MFA. Sua conta está menos protegida."_
3. A URL `/mfa/skip/` deve ser decorada com `@public` (assim como `MFAAuthView`) pois o usuário ainda não é completamente autenticado nesse ponto.

**Importante:** o `MFAEnforceMiddleware` deve permanecer **comentado** em `settings.py`. A autenticação completa via MFA continua sendo incentivada, mas nunca bloqueante.

## Acceptance criteria

- [ ] `MFAEnforceMiddleware` permanece **comentado** em `MIDDLEWARE`
- [ ] As templates `auth_TOTP.html`, `auth_FIDO2.html` e `auth_recovery.html` exibem um botão "Pular por agora"
- [ ] Clicar em "Pular" redireciona para `/mfa/skip/`
- [ ] `SkipMFAView` define `request.session['mfa_skipped'] = True` e emite `messages.warning`
- [ ] Após pular, o usuário chega ao dashboard autenticado com um flash de aviso visível
- [ ] Usuários sem chaves MFA não são afetados — entram no dashboard normalmente
- [ ] Usuários que completam o MFA corretamente **não** têm `mfa_skipped` na sessão
- [ ] O botão "Pular" é visualmente diferenciado do botão de confirmar (ex: link discreto, não um botão primário)

## Blocked by

- [#001 — Fix MFA URL configuration](001-fix-mfa-url-configuration.md)
