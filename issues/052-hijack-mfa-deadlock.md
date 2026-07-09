# #052 — Hijack+MFA deadlock impede release da impersonação

## Problema

Ao personificar um usuário sem MFA, o admin fica preso em um deadlock:

1. Admin faz hijack de `user_b` (sem MFA)
2. `MFAEnforceMiddleware` deveria liberar via `is_hijacked`, mas se a guarda falha, redireciona pra `/mfa/checkin/`
3. `/hijack/release/` também não está em `EXEMPT_URLS` → redirecionado antes de executar o release
4. Admin não consegue sair da impersonação — deadlock

## O que foi feito

Duas mudanças em `core/middleware.py`:

**a) `^/hijack/` adicionado ao `EXEMPT_URLS`** — Garante que o release path (`/hijack/release/`) nunca seja interceptado pelo MFA check. Admin sempre consegue escapar da impersonação.

**b) Session-based hijack detection como fallback** — Além do atributo `is_hijacked` (setado pelo `HijackUserMiddleware`), a guarda agora também checa a sessão diretamente via `request.session.get('hijack_history', [])`. Isso cobre edge cases onde o atributo dinâmico não se propaga corretamente através do `SimpleLazyObject` / `copy.copy`.

## Arquivo alterado

- `core/middleware.py`: `EXEMPT_URLS` + guarda `__call__`

## Critério de aceite

- [ ] Admin consegue personificar qualquer usuário (com ou sem MFA)
- [ ] Admin consegue navegar pelo dashboard enquanto personificado
- [ ] Admin consegue clicar em "Parar de se passar por {user}" e retornar ao estado original
- [ ] Usuários não personificados continuam sujeitos ao MFA check normalmente

## Blocked by

None — can start immediately.
