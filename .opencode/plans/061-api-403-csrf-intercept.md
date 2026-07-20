# [API] 403 Forbidden em todos os endpoints `/api/passwords` e `/api/treasury/*`

## What to build

Os endpoints de API protegidos por `@api_csrf_or_token_auth` estão retornando 403 Forbidden, impedindo completamente o uso dos serviços Garden (senhas) e Treasury (finanças).

**Sintoma no console do navegador:**
```
api/passwords:1  Failed to load resource: the server responded with a status of 403 (Forbidden)
api/treasury/expenses:1  Failed to load resource: the server responded with a status of 403 (Forbidden)
```

**Causa raiz identificada:** O middleware `modern_csrf.middleware.ModernCsrfViewMiddleware` está na cadeia (`Rebuild/settings.py:99`) e **não honra** o `@csrf_exempt` do Django usado por `api_csrf_or_token_auth`. Como resultado, toda requisição a endpoints de API — incluindo GET (listagens) — passa por uma segunda validação de CSRF baseada em headers `Sec-Fetch-*`. Quando esses headers estão ausentes ou são inesperados (ex.: Vercel proxy, certos navegadores), o middleware retorna 403 antes mesmo da view executar.

**Efeito colateral:** O `api_csrf_or_token_auth` (`core/api_security.py:229`) já implementa proteção CSRF própria via double-submit cookie + API Key. O `ModernCsrfViewMiddleware` é redundante e conflitante para estes endpoints.

## Acceptance criteria

- [ ] Requisições GET para `/api/passwords` retornam 200 (não 403)
- [ ] Requisições POST/PUT/DELETE para `/api/passwords` e `/api/treasury/expenses` retornam 201/200/204 (não 403)
- [ ] Proteção CSRF existente (double-submit cookie + API Key) continua funcionando
- [ ] `ModernCsrfViewMiddleware` continua protegendo páginas HTML (formulários) contra CSRF
- [ ] Testes manuais: criar senha, criar despesa, listar, editar, deletar — todos funcionam

## Suggested fix

**Opção A (recomendada):** Fazer `@api_csrf_or_token_auth` usar o mecanismo de `csrf_exempt` do `modern_csrf` em vez do Django:
```python
from modern_csrf.decorators import csrf_exempt as modern_csrf_exempt
```
Ou verificar se `modern_csrf` oferece um `@api_view` decorator que combina com `@csrf_exempt` próprio.

**Opção B:** Adicionar os paths de API (`/api/`) à lista de paths ignorados pelo `modern_csrf` (se o pacote suportar configuração).

**Opção C:** Se `ModernCsrfViewMiddleware` for puramente redundante, removê-lo da `MIDDLEWARE` e deixar apenas o `CsrfViewMiddleware` do Django + `api_csrf_or_token_auth`.

## Blocked by

None — can start immediately
