## What to build

Em `profile-menu.js:mostrar_menu()`, `classList.toggle("hidden")` retorna `true` se a classe foi ADICIONADA (menu fechou), mas o código interpreta como aberto. O atributo `aria-expanded` fica invertido — leitores de tela anunciam estado errado.

## Acceptance criteria

- [ ] `aria-expanded` reflete corretamente: `true` quando menu VISÍVEL, `false` quando OCULTO
- [ ] Funcionalidade do menu não regredida

## Blocked by

None — pode começar imediatamente.
