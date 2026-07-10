# #055 — [LGPD] Template de notificação de violação de dados (Art. 48)

**Type:** HITL (requer revisão legal)  
**Blocked by:** None — can start immediately

---

## O que construir

Conforme o Art. 48 da LGPD, o controlador deve comunicar à ANPD e aos titulares qualquer incidente de segurança que possa acarretar risco ou dano relevante aos titulares.

Criar templates de comunicação para uso interno em caso de vazamento:

### 1. Comunicação à ANPD (prazo: até 3 dias úteis)

Deve conter (Art. 48, §1):
- Descrição do incidente (natureza, categorias e quantidade de titulares afetados)
- Medidas técnicas e organizacionais adotadas para proteção
- Riscos relacionados ao incidente
- Medidas que estão sendo tomadas para reverter ou mitigar os efeitos
- Contato do DPO para mais informações

### 2. Comunicação aos titulares

Deve conter:
- Explicação clara do que ocorreu
- Quais dados foram comprometidos (ex: email, senhas criptografadas)
- Medidas que o titular deve tomar (trocar senhas, ativar MFA)
- Contato do DPO

### 3. Procedimento de ativação

Documento interno definindo:
- Quem aciona o protocolo
- Como coletar as evidências forenses
- Cadeia de aprovação antes do envio
- Registro da notificação no sistema (modelo `ConsentLog` ou modelo novo `DataBreachLog`)

## Critério de aceite

- [ ] Template ANPD existe em formato editável (markdown)
- [ ] Template para titulares existe em formato editável (markdown + HTML para email)
- [ ] Procedimento de ativação documentado
- [ ] Revisado por assessoria jurídica (marcador HITL)

## Blocked by

None — can start immediately.
