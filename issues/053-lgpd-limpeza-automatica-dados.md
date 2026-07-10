# #053 — [LGPD] Agendamento automático de limpeza de dados expirados

**Type:** AFK  
**Blocked by:** None — can start immediately

---

## O que foi feito

O management command `cleanup_expired_data` já foi criado em `core/management/commands/cleanup_expired_data.py`. Ele remove:

- `LoginSession` com `last_activity` > 90 dias
- `RateLimitAuditLog` com `timestamp` > 180 dias
- `CredentialAccessLog` com `timestamp` > 365 dias

**O que falta:** agendar este comando para rodar automaticamente no ambiente de produção (Vercel).

## Como implementar

No Vercel, a abordagem recomendada é criar um serverless function que executa o management command via chamada HTTP autenticada, acionada por cron job externo (cron-job.org, GitHub Actions, ou Vercel Cron Jobs se disponível no plano).

Opções viáveis:

1. **GitHub Actions (recomendado)** — workflow semanal que faz SSH no banco (se PostgreSQL) ou chama um endpoint protegido por API Key.
2. **Vercel Cron Jobs (Pro)** — `vercel.json` com `crons: [{ "path": "/api/cron/cleanup", "schedule": "0 0 * * 0" }]`.
3. **Serviço externo (cron-job.org)** — chama `https://seusite.com/api/cron/cleanup` a cada domingo 00:00 com header `X-API-Key`.

## Critério de aceite

- [ ] O comando `python manage.py cleanup_expired_data` executa sem erro no ambiente CI
- [ ] Um endpoint ou schedule está configurado no ambiente de produção
- [ ] O schedule roda pelo menos 1x por semana
- [ ] Logs confirmam a execução periódica

## Blocked by

None — can start immediately.
