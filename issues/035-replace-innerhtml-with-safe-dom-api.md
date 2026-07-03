## What to build

`garden.js` usa `card.innerHTML` extensivamente para renderizar credenciais. Embora `escapeHtml()` seja chamado nos dados do usuário, o padrão é frágil — um campo não escapado no futuro vira XSS.

Trocar `innerHTML` para construir elementos via DOM API (`document.createElement`, `textContent`, `appendChild`), ou manter `innerHTML` mas garantir que `escapeHtml()` é aplicado em **toda** variável interpolada. A abordagem DOM API é preferível por ser segura por construção.

## Acceptance criteria

- [ ] `renderCredentials()` não usa `innerHTML` com dados do usuário — ou DOM API pura, ou `innerHTML` só com `escapeHtml()` em TODAS as interpolações
- [ ] SVG icons e HTML estrutural (sem dados do usuário) podem continuar como `innerHTML` (seguro)
- [ ] Nenhum campo do usuário escapa sem `escapeHtml()`

## Blocked by

None — pode começar imediatamente.
