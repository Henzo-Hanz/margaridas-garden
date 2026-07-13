# [INFO] Database Access via Local `.env` Credentials (Repo Privado, Sem Vazamento)

**Parent issue:** #058 (`.env` local com secrets)
**Severity:** ⬜ INFORMATIONAL (risco condicionado a acesso local)
**Type:** AFK

---

## Contexto

Durante o pentest local (repositório privado), usei as credenciais do `.env` para conectar ao banco Supabase e inspecionar a estrutura. **Isso só é possível com acesso local à máquina.**

### Dados acessíveis (se alguém tiver acesso local)

| Tabela | Conteúdo |
|--------|----------|
| `core_user` | 20 usuários (nomes, emails, hashes de senha) |
| `django_session` | 79 sessões ativas |
| `mfa_mfakey` | Chaves MFA por usuário |
| `core_credential` | Metadados do cofre de senhas (criptografado) |
| `core_loginsession` | ~150 registros de login com IPs, user agents |
| `social_auth_usersocialauth` | Mapeamento de providers OAuth |
| `core_ratelimitauditlog` | 108 eventos de rate limit |
| `core_credentialaccesslog` | 80 logs de acesso a credenciais |

### Usuários encontrados

- **Hanz** (ID=1) — **superuser** (admin)
- 19 outros usuários (testes + reais)
- 6 usuários com `!` no hash (social auth apenas, sem senha)

---

## Risco Real

| Cenário | Probabilidade | Impacto |
|---------|--------------|---------|
| Máquina local comprometida | Baixa | 🔴 Crítico — acesso total |
| Commit acidental do `.env` | Muito baixa (já no `.gitignore`) | 🔴 Crítico |
| Backup/CI expõe `.env` | Baixa | 🔴 Crítico |

**Sem vazamento ocorrido. Repositório privado. `.env` no `.gitignore`.**

---

## O que fazer

Nada urgente. Apenas:
1. Deletar `.env.backup` (cobertura extra contra erro humano)
2. Manter `.gitignore` atualizado (já está)
3. (Opcional) Migrar para Vercel Environment Variables como única fonte de secrets
