# 🟡 [MEDIUM] `.env` local com secrets de produção — risco de exposição local

**Type:** AFK  
**Severity:** 🟡 MEDIUM  
**Blocked by:** None — can start immediately

---

## O Problema

Os arquivos `rebuild_margaridas_garden/.env` e `rebuild_margaridas_garden/.env.backup` contêm **todas as credenciais de produção** em texto puro no filesystem local.

### Contexto de Risco

- **Repositório é PRIVADO** — não houve vazamento público
- **`.env` está no `.gitignore`** — nunca foi commitado
- **`.env.backup` NÃO está coberto pelo `.gitignore`** (`*.backup*` cobre, mas é um risk residual)
- **Vercel já tem as Environment Variables** configuradas separadamente
- O risco real é **acesso não autorizado à máquina local** ou **commit acidental** do `.env.backup`

### Secrets no `.env`

| Secret | Impacto se vazar |
|--------|-----------------|
| `SECRET_KEY` | Forjar sessões, CSRF, salt de criptografia |
| `CREDENTIALS_ENCRYPT_KEY` | Decifrar TODAS as senhas do cofre |
| OAuth secrets (Google, GitHub, Discord) | Account takeover nos OAuth apps |
| `STEAM_API_KEY` | Acesso à API Steam |
| `EMAIL_HOST_PASSWORD` | Acesso ao SMTP Gmail |
| `DATABASE_URL` | Acesso direto ao banco PostgreSQL |

### `.env.backup` contém secrets ADICIONAIS mais antigas:
- Google: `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`
- GitHub: `8af017035533b6f3cb1260ffebf4512b6455d2bd`
- Steam: `76415410765761DEE1172393A2851FAA`
- Discord: `5EB-3G0HIkJNZ0B_MhNwElItmiOYQ5ni`
- DB e email: mesmas do `.env`

**Nota:** Durante o pentest de 13/07, estas credenciais foram usadas localmente para testar o acesso ao banco (repositório privado, sem vazamento).

---

## Ações Recomendadas

### 1. Deletar `.env.backup` (prioridade média)
O arquivo `.env.backup` é o maior risco — está no diretório do projeto com secrets redundantes. Deletar elimina o risco de commit acidental.

### 2. Verificar `.gitignore`
Já cobre `.env`, `.env*.local`, `*.backup*`. Confirmar que `*.backup*` realmente cobre `.env.backup`.

### 3. Opcional: mover `.env` para fora do projeto
```powershell
Move-Item .env $env:USERPROFILE\.secrets\margaridas-garden.env
```
E criar um script `load_env.ps1` ou usar as Vercel Environment Variables (já configuradas).

### 4. Pre-commit hook (opcional)
Adicionar hook que bloqueia commit de qualquer arquivo `.env*`:

```bash
# .git/hooks/pre-commit
if git diff --cached --name-only | Select-String -Pattern "\.env" ; then
    echo "ERROR: .env files cannot be committed"
    exit 1
fi
```

---

## Nota sobre rotação de secrets

Não é necessário rotacionar secrets **a menos que**:
- A máquina local tenha sido comprometida
- O repositório tenha sido público em algum momento
- O `.env.backup` tenha sido commitado ou exposto

Atualmente o risco é puramente local. As Vercel Environment Variables já estão configuradas separadamente.

---

## Acceptance Criteria

- [ ] `.env.backup` deletado
- [ ] `.gitignore` verificado e confirmado cobrindo `.env*`, `*.backup*`
- [ ] (Opcional) `.env` movido para fora do diretório do projeto

---

## Blocked by

None.
