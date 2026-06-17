# Análise de Rate Limiting — Margaridas Garden vs django-axes

## Visão Geral do Sistema Atual

O projeto usa uma solução **100% customizada**, composta por três camadas bem definidas:

| Camada | Arquivo | Escopo |
|---|---|---|
| **Login** | `ratelimiters.py` | 5 tentativas / 15 min, por IP + por e-mail |
| **APIs REST** | `api_security.py` | 100 req / 60s, por `user_id` ou IP, por `action` |
| **Honeypot** | `django-honeypot` (lib) | Detecção de bots em formulários |

O backend de cache configurado é o **`DatabaseCache`** (`django_cache_table` no mesmo PostgreSQL/SQLite).

---

## Workflow Completo do Rate Limiter

### 1. Login (`/login/` — POST)

```
Request POST /login/
   │
   ▼
@check_honeypot                   ← campo oculto; bots que preenchem = bloqueio imediato
   │
   ▼
check_login_rate_limit(request, email)
   ├─ extrai IP do X-Forwarded-For (ou REMOTE_ADDR)
   ├─ is_allowed(ip)   → cache.get("login:<sha256(ip)[:16]>")
   └─ is_allowed(email)→ cache.get("login:<sha256(email)[:16]>")
        │
        ├─ BLOQUEADO → retorna erro "Aguarde 15 min"
        │
        └─ PERMITIDO
              │
              ▼
        timing_safe_authenticate(email, password)   ← SEC-001: dummy hash equaliza timing
              │
              ├─ SUCESSO → record_login_attempt(success=True)
              │              → reset(ip) + reset(email)
              │
              └─ FALHA  → record_login_attempt(success=False)
                           → hit(ip) + hit(email)
                           → cache.add(key, 0, 900s) + cache.incr(key)
```

> **Duplo rastreamento (IP + email):** impede cenário de botnet onde múltiplos IPs  
> atacam um único e-mail (rastreamento por e-mail) e também o cenário inverso  
> (credential stuffing de um IP contra muitos e-mails).

---

### 2. APIs REST (`/api/treasury/*`, `/api/garden/*`)

```
Request GET|POST /api/<recurso>/
   │
   ▼
@api_csrf_or_token_auth        ← 401 se não autenticado; verifica CSRF ou X-API-Key
   │
   ▼
@api_rate_limit(action='<nome>')
   ├─ identifier = "user_<id>_<action>"   (autenticado)
   │              ou "ip_<ip>_<action>"   (anônimo)
   ├─ cache_key  = "api_ratelimit:<identifier>"
   ├─ cache.incr(cache_key)   ← incremento atômico (evita TOCTOU)
   │    └─ ValueError → cache.add(key, 1, 60s)  (primeira vez)
   │
   ├─ counter > 100  → HTTP 429
   └─ counter ≤ 100  → view_func(request, ...)
```

> Cada `action` tem seu **próprio contador independente** por usuário/IP.  
> Isso significa que `list_expenses` e `write_expense` têm janelas separadas,  
> impedindo que operações de leitura consumam quota de escrita.

---

## Análise de Efetividade

### ✅ Pontos Fortes

**1. Atomicidade real com `cache.incr()`**  
O decorator de API usa `cache.incr()` antes de verificar o limite, eliminando o clássico race condition TOCTOU (check-then-act). O `ratelimiters.py` usa a sequência `cache.add() → cache.incr()` que também é atomicamente segura no DatabaseCache e Redis.

**2. Duplo vetor de rastreamento no login**  
Rastrear IP **e** e-mail simultaneamente é uma defesa que a maioria das implementações simples não faz. Cobre:
- Botnet distribuída (mesmo e-mail, IPs diferentes) → bloqueado pelo rastreamento de e-mail
- Spray de um único IP (mesmo IP, e-mails diferentes) → bloqueado pelo rastreamento de IP

**3. Particionamento por `action`**  
Cada endpoint de API tem sua própria janela de contagem. Não há "starvation" entre recursos diferentes.

**4. Timing-safe + rate limit juntos**  
A combinação de `timing_safe_authenticate` (anti-enumeration via dummy hash) com rate limiting cria uma defesa em profundidade genuína. Um atacante não consegue nem enumerar usuários via timing, nem fazer força bruta.

**5. Fallback gracioso em caso de falha de cache**  
Se o cache falhar, o sistema loga o erro, notifica o admin via e-mail (`notify_error`) e **deixa a requisição passar** em vez de quebrar a aplicação. Correto para disponibilidade — embora signifique que rate limiting fica inativo temporariamente.

**6. Hashing da chave (`SHA-256`)**  
Endereços IP e e-mails não ficam expostos em texto claro no cache. Previne key injection e vaza menos PII em caso de acesso indevido ao backend de cache.

**7. Reset em login bem-sucedido**  
Contador zerado após sucesso evita que um usuário legítimo que errou a senha 4 vezes fique bloqueado.

---

### ❌ Limitações e Gaps

**1. Janela fixa (Fixed Window) — não é Sliding Window**  
O mecanismo usa TTL absoluto no `cache.add()`. Isso cria o problema clássico da "double burst": um atacante pode disparar 5 tentativas no último segundo de uma janela + 5 no primeiro segundo da próxima = **10 tentativas em 2 segundos** sem bloqueio.

```
Janela 1 [0s … 900s]:  tentativas 1-5 no segundo 899 → bloqueado
Janela 2 [900s … …]:   tentativas 6-10 no segundo 901 → permitido
```

**2. Sem bloqueio permanente ou progressivo**  
Após 15 minutos, o contador some. Um atacante paciente pode tentar indefinidamente com pausas de 15 min entre cada salvo de 5. Não há escalation: `5 falhas → 15min`, independente de quantos ciclos já ocorreram.

**3. X-Forwarded-For sem validação de confiança**  
```python
ip = request.META.get('HTTP_X_FORWARDED_FOR', request.META.get('REMOTE_ADDR', '0.0.0.0'))
ip = ip.split(',')[0].strip()
```
Se o proxy reverso não sanitizar o header, um atacante pode forjar `X-Forwarded-For: 1.2.3.4, realip` e rotacionar IPs fictícios, contornando o rate limit por IP. (Não é um risco se o Vercel/proxy garantir o header, mas o código não valida isso.)

**4. Sem logging de tentativas bloqueadas**  
O sistema bloqueia silenciosamente. Não há registro de "IP X foi bloqueado N vezes", o que limita a capacidade de análise post-mortem e detecção de ataques em andamento.

**5. Sem interface administrativa**  
Não há como visualizar ou resetar contadores via Django Admin sem acessar diretamente o banco. Gerenciamento de incidentes é manual.

**6. Sem feedback de `Retry-After`**  
A resposta 429 não inclui o header `Retry-After`, que é recomendado pela RFC 6585. Clientes legítimos não sabem quando tentar novamente.

**7. API rate limit sem distinção de custo**  
Todas as `actions` têm o mesmo limite de 100/min. Um endpoint caro (ex: `analytics`) tem o mesmo teto que um endpoint barato (ex: `list_expenses`). Poderia ter limites diferenciados por custo computacional.

---

## Comparação: Sistema Atual vs django-axes (mesmo DB)

> **Premissa:** `django-axes` configurado com `AXES_BACKEND = 'axes.backends.AxesStandaloneBackend'`  
> e `AXES_CACHE = 'default'` (mesmo DatabaseCache/PostgreSQL).

| Critério | Sistema Atual | django-axes |
|---|---|---|
| **Backend de persistência** | `django_cache_table` (DatabaseCache) | Tabela `axes_accessattempt` (mesma DB) |
| **Tipo de janela** | Fixed Window (TTL de cache) | Fixed Window (com opção de `cool_off_time`) |
| **Rastreamento por e-mail** | ✅ Sim (duplo: IP + email) | ✅ Sim (`AXES_LOCKOUT_PARAMETERS`) |
| **Rastreamento por user-agent** | ❌ Não | ✅ Opcional |
| **Bloqueio progressivo** | ❌ Não | ❌ Não por padrão (mas extensível) |
| **Interface Admin** | ❌ Não | ✅ Sim (`axes_accessattempt` no Admin) |
| **Logging estruturado** | ❌ Apenas falha de cache | ✅ Todas as tentativas logadas no DB |
| **Header `Retry-After`** | ❌ Não | ❌ Não por padrão |
| **Rate limit de APIs REST** | ✅ Sim (por action, user_id) | ❌ Não (foca em login) |
| **Atomicidade** | ✅ `cache.incr()` | ✅ Transação DB (select_for_update) |
| **Reset em sucesso** | ✅ Manual via `reset()` | ✅ Automático (`AXES_RESET_ON_SUCCESS`) |
| **Honeypot integrado** | Via `django-honeypot` (separado) | ❌ Não |
| **Timing-safe auth** | ✅ Sim (`timing_safe_authenticate`) | ❌ Não (responsabilidade do dev) |
| **Vulnerável a XFF forjado** | ⚠️ Potencialmente | ⚠️ Idem (`AXES_PROXY_COUNT` mitiga) |
| **Overhead de DB por request** | 2 reads por verificação (IP + email) | 1-2 queries por tentativa |
| **Manutenção** | Código próprio | Mantida pela comunidade |
| **Configurabilidade** | Baixa (requer código) | Alta (settings no `settings.py`) |
| **Testes automatizados** | ✅ Sim (classe `RateLimitingSecurityTest`) | Não se aplica (lib testada) |

---

## Análise de Overhead — DatabaseCache vs Tabela axes

Ambas as abordagens usam o **mesmo banco de dados** para persistência. O comportamento é comparável:

- **Sistema atual:** `SELECT` na `django_cache_table` + `UPDATE` (incr). **2 operações** por verificação de login (IP + e-mail).
- **django-axes:** `SELECT` + `INSERT/UPDATE` na `axes_accessattempt`. **1-2 operações** por tentativa (só em POST de login).

O sistema atual faz verificações também em **todas as requests de API** (100+ endpoints), o que significa dezenas de queries adicionais por sessão de uso normal. Com django-axes, o overhead seria apenas no login.

> Em produção com alto volume, considerar Redis para o cache de rate limit de APIs é mais adequado do que DatabaseCache — não porque o sistema atual seja errado, mas pela latência e lock contention que `django_cache_table` acumula sob carga.

---

## Veredicto Final

### Quando o sistema atual é superior
- **Rate limiting de APIs REST:** django-axes não cobre isso. O `@api_rate_limit(action=...)` com particionamento por ação é uma funcionalidade que não existe na lib.
- **Timing-safe authentication:** integrada nativamente, não depende de configuração extra.
- **Honeypot sinérgico:** a combinação honeypot + rate limit + timing-safe é mais densa que o que axes oferece sozinho.
- **Sem dependência extra:** menos surface de ataque por dependência de terceiros.

### Quando django-axes seria superior
- **Auditoria e visibilidade:** todas as tentativas ficam registradas na `axes_accessattempt` com IP, username, user-agent e timestamp — consultável diretamente no Admin sem abrir o banco.
- **Configurabilidade zero-código:** mudar de 5 para 10 tentativas é um `settings.py`. No sistema atual, exige alterar código ou `.env`.
- **Janela sliding nativa (via cache):** axes tem suporte a `AXES_COOLOFF_TIME` com semântica de janela deslizante opcional.
- **Manutenção e CVE coverage:** vulnerabilidades descobertas na lib são corrigidas pela comunidade. O código custom é responsabilidade do projeto.

### Recomendação
O sistema atual é **sofisticado e efetivo** para seu escopo, especialmente no rate limiting de APIs REST que django-axes não cobre. Os gaps mais críticos são:

1. **Adicionar `Retry-After` header** nas respostas 429 (trivial, 2 linhas).
2. **Validar XFF via `ALLOWED_HOSTS` ou `TRUSTED_PROXIES`** para evitar bypass por header forjado.
3. **Logging estruturado de bloqueios** (IP, email, timestamp) para auditoria.
4. **Considerar sliding window** para o login, trocando o TTL fixo por um contador com timestamp rolante.

A substituição por django-axes **não seria vantajosa** considerando que o projeto teria que manter o rate limit de APIs em paralelo de qualquer forma — o que tornaria a codebase mais complexa, não menos.
