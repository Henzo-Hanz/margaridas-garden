# #054 — [LGPD] Notificação de alterações nas políticas de privacidade e termos

**Type:** AFK  
**Blocked by:** None — can start immediately

---

## O que construir

Quando a Política de Privacidade ou os Termos de Uso forem atualizados (versão incrementada), o sistema deve notificar os usuários ativos para que tomem ciência e, se necessário, renovem o consentimento.

O versionamento já existe no model `ConsentLog` (campo `version`).

## Comportamento esperado

1. Uma variável de ambiente `PRIVACY_VERSION` e `TERMS_VERSION` (ou uma config no `SiteConfig`) define a versão vigente.
2. Ao fazer login ou ao acessar o dashboard, o sistema compara a versão no `ConsentLog` do usuário com a versão vigente.
3. Se desatualizado, exibe um banner no dashboard com link para a política/termos atualizados e um botão "Li e aceito".
4. Ao clicar, registra um novo `ConsentLog` com a versão mais recente.
5. Opcionalmente, envia um email para usuários que não logaram recentemente.

## Critério de aceite

- [ ] Banner de notificação aparece no dashboard quando a versão aceita é menor que a vigente
- [ ] Banner desaparece após o usuário aceitar a nova versão
- [ ] `ConsentLog` registra a nova versão com timestamp e IP
- [ ] Variáveis de versão são configuráveis via `SiteConfig` ou `.env`

## Blocked by

None — can start immediately.
