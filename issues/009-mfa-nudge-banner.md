# [MFA] Nudge banner — incentivar configuração de MFA sem obrigar

**Type:** AFK  
**Severity:** 🟡 MEDIUM  
**Blocked by:** None — can start immediately

---

## What to build

Usuários sem MFA configurado (ou que pularam o desafio via issue #002) devem receber um **aviso não-bloqueante** incentivando a configuração. O aviso deve aparecer no dashboard e em outras páginas autenticadas, mas nunca impedir o acesso.

**Dois cenários de aviso:**

### Cenário A — Usuário sem nenhuma chave MFA cadastrada
Exibir um banner informativo (dismissível) no topo do dashboard:
> 🔒 _Sua conta não tem autenticação de dois fatores. [Configurar MFA →]_

O banner some ao ser fechado (flag no localStorage ou na sessão para não repetir na mesma sessão). Deve reaparecer na próxima sessão.

### Cenário B — Usuário que pulou o desafio MFA na sessão atual
Quando `request.session['mfa_skipped'] == True`, exibir um aviso mais urgente (cor âmbar/laranja):
> ⚠️ _Você pulou a verificação MFA nesta sessão. Sua conta está menos protegida. [Verificar agora →]_

Esse banner não deve ser dismissível enquanto `mfa_skipped` estiver ativo na sessão.

**Implementação sugerida:**
- Criar um template tag ou context processor (`mfa_nudge_context`) que injeta `mfa_nudge_type` (`'no_mfa'` | `'skipped'` | `None`) em qualquer view autenticada.
- Adicionar o banner ao template base (`base.html` ou equivalente) consumindo essa variável.
- O banner deve linkar para `/mfa/` (lista de chaves) ou `/mfa/create/TOTP/` diretamente.

## Acceptance criteria

- [ ] Um context processor ou template tag fornece `mfa_nudge_type` para templates autenticados
- [ ] Usuário sem MFA vê o banner informativo (azul/cinza) no dashboard
- [ ] Usuário com `mfa_skipped = True` na sessão vê o banner de aviso (âmbar/laranja)
- [ ] O banner informativo (cenário A) tem um botão de fechar que suprime o aviso na sessão
- [ ] O banner de aviso (cenário B) não tem botão de fechar — permanece até o usuário verificar o MFA ou encerrar a sessão
- [ ] Usuários com MFA verificado não veem nenhum banner
- [ ] O banner é responsivo e não quebra o layout em mobile

## Blocked by

None — can start immediately (depende conceitualmente do #002 para o cenário B, mas pode ser implementado antes)
