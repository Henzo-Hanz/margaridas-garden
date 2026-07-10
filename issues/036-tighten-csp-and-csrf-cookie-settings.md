## What to build

Duas configurações de segurança estão frouxas:

1. **CSP**: `'unsafe-inline'` para scripts e styles anula proteção contra XSS
2. **`CSRF_COOKIE_HTTPONLY = False`**: permite JS ler o token CSRF do cookie — necessário para o padrão SPA atual, mas qualquer XSS rouba o token

**CSP**: Migrar de `'unsafe-inline'` para nonce ou hash nos scripts inline. Os event handlers `onclick=""` no HTML precisam ser movidos para JS ou substituídos por `addEventListener`. `style` inline similares.

**CSRF cookie**: Avaliar viabilidade de `CSRF_COOKIE_HTTPONLY = True` com o frontend obtendo token via endpoint `/api/csrf` (GET) em vez de ler do cookie JS.

## Acceptance criteria

- [x] `CSRF_COOKIE_HTTPONLY = True` — alterado para `True` em `settings.py:401`
- [x] `getCsrfToken()` em `auth.js` lê de `<meta name="csrf-token">` (via `django.template.context_processors.csrf`) em vez do cookie
- [x] `<meta name="csrf-token">` adicionado em `base.html:7`
- [x] `CSP_INCLUDE_NONCE_IN = ('script-src',)` adicionado — nonces disponíveis para novos scripts inline
- [x] `nonce="{{ request.csp_nonce }}"` adicionado ao `<script>` inline em `base.html:8`
- [ ] CSP sem `'unsafe-inline'` — **deferido**: ~80 `onclick` handlers em 8 templates precisam ser convertidos para `addEventListener`. Atual `unsafe-inline` mantido como fallback.
- [ ] `onclick` handlers no HTML movidos para `addEventListener` no JS — **deferido**: mesma razão acima.

## Blocked by

- ~~#027 (repo limpo antes de mudanças de config)~~ — #027 já resolvido (`.env` nunca esteve no git, `.gitignore` já cobre)
