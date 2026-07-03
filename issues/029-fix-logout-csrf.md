## What to build

O endpoint `/logout/` em `views.py` aceita GET requests, permitindo Logout CSRF (atacante força logout da vítima com `<img src="/logout/">`).

Mudar para exigir POST com CSRF token. No frontend, `logout()` em `redirect.js` e a chamada em `garden.html` devem usar fetch POST com token CSRF.

## Acceptance criteria

- [ ] `views.py:logout()` decorado com `@require_POST`
- [ ] `redirect.js:logout()` usa `apiRequest('POST', '/logout/')` ou fetch com `X-CSRFToken`
- [ ] `garden.html:onclick="logout()"` continua funcionando sem quebrar o fluxo
- [ ] Logout via GET retorna 405 (Method Not Allowed)
- [ ] Logout via POST com CSRF válido desloga e redireciona

## Blocked by

- #027 (segredos limpos primeiro para evitar expor nova lógica em repo sujo)
