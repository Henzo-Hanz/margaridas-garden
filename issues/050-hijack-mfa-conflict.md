# #050 — Hijack (personificação) quebrado pelo MFAEnforceMiddleware

## Problema

Ao tentar personificar (hijack) um usuário no /admin/, o admin não consegue acessar a conta do usuário independente do estado de MFA dele:

1. **Usuário sem MFA:** `MFAEnforceMiddleware` detecta que `request.user.mfakey_set.exists()` é falso (para o usuário personificado) e redireciona para `/mfa/checkin/`, impedindo o admin de navegar.
2. **Usuário com MFA:** Pode funcionar parcialmente, mas a sessão hijack não foi projetada para passar pelo fluxo de verificação MFA.

## Causa

`core/middleware.py:MFAEnforceMiddleware.__call__` não considera sessões de hijack. O hijack define `request.user.is_hijacked = True` (via `HijackUserMiddleware`), mas o `MFAEnforceMiddleware` ignora esse flag e aplica a checagem de MFA ao usuário personificado.

## Solução proposta

Adicionar verificação de `request.user.is_hijacked` no `MFAEnforceMiddleware.__call__`. Quando o usuário estiver personificado, pular a checagem de MFA:

```python
if (request.user.is_authenticated
        and not getattr(request.user, 'is_hijacked', False)
        and not any(p.match(path) for p in EXEMPT_URLS)
        and not request.user.mfakey_set.exists()):
    return redirect('/mfa/checkin/')
```

## Arquivos afetados

- `core/middleware.py` (adição do `is_hijacked` check)
