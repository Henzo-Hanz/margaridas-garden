## What to build

Duas configurações de segurança estão frouxas:

1. **CSP**: `'unsafe-inline'` para scripts e styles anula proteção contra XSS
2. **`CSRF_COOKIE_HTTPONLY = False`**: permite JS ler o token CSRF do cookie — necessário para o padrão SPA atual, mas qualquer XSS rouba o token

**CSP**: Migrar de `'unsafe-inline'` para nonce ou hash nos scripts inline. Os event handlers `onclick=""` no HTML precisam ser movidos para JS ou substituídos por `addEventListener`. `style` inline similares.

**CSRF cookie**: Avaliar viabilidade de `CSRF_COOKIE_HTTPONLY = True` com o frontend obtendo token via endpoint `/api/csrf` (GET) em vez de ler do cookie JS.

## Acceptance criteria

- [ ] CSP sem `'unsafe-inline'` — usar `'nonce-{random}'` nos `<script>` tags
- [ ] `onclick` handlers no HTML movidos para `addEventListener` no JS
- [ ] `CSRF_COOKIE_HTTPONLY = True` e frontend lê token via fetch de `/api/csrf`
- [ ] Tudo testado: garden, dashboard, treasury, profile continuam funcionando
- [ ] `getCsrfToken()` em `auth.js` atualizado para buscar via fetch em vez de cookie

## Blocked by

- #027 (repo limpo antes de mudanças de config)
