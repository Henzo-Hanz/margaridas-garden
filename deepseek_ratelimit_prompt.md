# Prompt para DeepSeek V4 Flash — Rate Limiter Hardening + Auditoria

> Cole este prompt integralmente no DeepSeek. Ele é auto-contido: inclui
> contexto do projeto, código existente, regras de implementação e testes esperados.

---

## CONTEXTO DO PROJETO

**Margaridas Garden** — aplicação Django 5, deploy serverless no **Vercel**.
Banco de dados: **PostgreSQL via Supabase** (remoto, compartilhado entre workers).

### Infraestrutura de cache

O cache utiliza **`DatabaseCache`** do Django, persistindo na tabela
`django_cache_table` do mesmo banco PostgreSQL. Esta é a escolha definitiva
porque o ambiente é serverless — LocMemCache zerava a cada cold start,
tornando o rate limiter ineficaz. Não há Redis na infraestrutura atual.

```python
# Rebuild/settings.py
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.db.DatabaseCache',
        'LOCATION': 'django_cache_table',
    }
}
LOGIN_RATE_LIMIT = 5
LOGIN_RATE_TIMEOUT = 900    # 15 minutos
API_RATE_LIMIT = 100
API_RATE_TIMEOUT = 60
```

**Implicação técnica:** O `DatabaseCache` serializa objetos Python completos
(via pickle) na coluna `value` da tabela. Portanto, armazenar uma `list[float]`
de timestamps funciona nativamente com `cache.get()` / `cache.set()`.
Não é possível usar `cache.incr()` com listas — usar get+set é o correto aqui.

---

## CÓDIGO EXISTENTE — MODIFICAR

### `core/ratelimiters.py` (arquivo completo atual)

```python
"""
Rate Limiting para protecao contra Brute Force e DoS.

Utiliza DatabaseCache do Django (tabela django_cache_table no PostgreSQL).
Persistencia garantida mesmo em ambiente serverless (Vercel cold starts).

SEC-002: MITIGACAO DE BRUTE FORCE E CREDENTIAL STUFFING

Aplicacoes:
    - Login: ate 5 tentativas a cada 15 minutos por IP e por email

Nota sobre deployment:
    O backend atual e DatabaseCache (PostgreSQL via Supabase).
    Para alto throughput, trocar para Redis:
    django.core.cache.backends.redis.RedisCache.
"""

import hashlib
import logging
from django.core.cache import cache
from django.conf import settings
from utils.midlewares import notify_error

logger = logging.getLogger(__name__)


class RateLimiter:
    def __init__(self, key_prefix="rl", default_limit=5, timeout=900):
        self.key_prefix = key_prefix
        self.default_limit = default_limit
        self.timeout = timeout

    def _get_key(self, identifier):
        identifier_hash = hashlib.sha256(str(identifier).encode()).hexdigest()[:16]
        return f"{self.key_prefix}:{identifier_hash}"

    def is_allowed(self, identifier):
        key = self._get_key(identifier)
        count = cache.get(key, 0)
        if count >= self.default_limit:
            return False
        return True

    def hit(self, identifier, increment=1):
        key = self._get_key(identifier)
        try:
            cache.add(key, 0, self.timeout)
            cache.incr(key, increment)
            return True
        except Exception as e:
            logger.error("Cache falhou no rate limiter: %s", e)
            return False

    def get_remaining(self, identifier):
        key = self._get_key(identifier)
        count = cache.get(key, 0)
        return max(0, self.default_limit - count)

    def reset(self, identifier):
        key = self._get_key(identifier)
        cache.delete(key)


login_ratelimiter = RateLimiter(
    key_prefix="login",
    default_limit=getattr(settings, "LOGIN_RATE_LIMIT", 5),
    timeout=getattr(settings, "LOGIN_RATE_TIMEOUT", 900)
)


def check_login_rate_limit(request, email=None):
    ip = request.META.get('HTTP_X_FORWARDED_FOR', request.META.get('REMOTE_ADDR', '0.0.0.0'))
    ip = ip.split(',')[0].strip()
    if not login_ratelimiter.is_allowed(ip):
        return False, "Muitas tentativas. Aguarde 15 minutos antes de tentar novamente."
    if email and not login_ratelimiter.is_allowed(email):
        return False, "Muitas tentativas. Aguarde 15 minutos antes de tentar novamente."
    return True, None


def record_login_attempt(request, success=False, email=None):
    ip = request.META.get('HTTP_X_FORWARDED_FOR', request.META.get('REMOTE_ADDR', '0.0.0.0'))
    ip = ip.split(',')[0].strip()
    if success:
        login_ratelimiter.reset(ip)
        if email:
            login_ratelimiter.reset(email)
    else:
        if not login_ratelimiter.hit(ip):
            notify_error(
                request,
                "Cache falhou no rate limiter de login",
                error_type="cache_login_rate_limiter"
            )
        if email:
            login_ratelimiter.hit(email)
```

---

### `core/api_security.py` — trecho do decorator (arquivo tem mais código, alterar só este trecho)

```python
def api_rate_limit(action: str = "api"):
    def decorator(view_func):
        @functools.wraps(view_func)
        def wrapper(request, *args, **kwargs):
            ip = request.META.get(
                'HTTP_X_FORWARDED_FOR',
                request.META.get('REMOTE_ADDR', '0.0.0.0')
            )
            ip = ip.split(',')[0].strip()

            if request.user.is_authenticated:
                identifier = f"user_{request.user.id}_{action}"
            else:
                identifier = f"ip_{ip}_{action}"

            cache_key = f"api_ratelimit:{identifier}"
            limit = getattr(settings, "API_RATE_LIMIT", 100)
            timeout = getattr(settings, "API_RATE_TIMEOUT", 60)

            try:
                counter = cache.incr(cache_key, delta=1)
            except ValueError:
                cache.add(cache_key, 1, timeout)
                counter = 1
            except Exception as e:
                logger.error("Cache falhou no API rate limiter: %s", e)
                notify_error(
                    request,
                    f"Cache falhou no API rate limiter (acao={action}): {e}",
                    error_type="cache_api_rate_limiter"
                )
                return view_func(request, *args, **kwargs)

            if counter > limit:
                return JsonResponse(
                    {"detail": "Limite de requisicoes excedido. Aguarde 1 minuto."},
                    status=429
                )

            return view_func(request, *args, **kwargs)
        return wrapper
    return decorator
```

---

### `core/models.py` — modelos existentes relevantes (NÃO APAGAR, ACRESCENTAR)

```python
class User(AbstractUser):
    email = models.EmailField(unique=True)
    password = models.CharField(max_length=128)
    pfp = models.BinaryField(null=True, blank=True, editable=True)

class CredentialAccessLog(models.Model):
    """Já existe — não modificar."""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="credential_access_logs")
    credential = models.ForeignKey('Credential', on_delete=models.CASCADE, related_name="access_logs")
    action = models.CharField(max_length=20)
    ip_address = models.GenericIPAddressField(blank=True, null=True)
    timestamp = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["-timestamp"]
        verbose_name = "Log de Acesso a Credencial"
        verbose_name_plural = "Logs de Acesso a Credenciais"
```

---

### `core/admin.py` — estrutura atual (NÃO APAGAR, ACRESCENTAR)

```python
# O admin customizado é importado assim (NÃO usar admin padrão do Django):
from .views import admin_site

# Todos os modelos são registrados via:
admin_site.register(ModelName, ModelAdmin)

# Já registrados: User, Expense, Income, Credential, CredentialAccessLog,
# LogEntry, Group, UserSocialAuth, Nonce, Association, LoginAttempt
```

---

### Trecho de `core/views.py` — função `login` (MODIFICAR APENAS ESTE TRECHO)

```python
@check_honeypot
def login(request):
    if request.user.is_authenticated:
        auth_logout(request)
    error = None
    if request.method == "POST":
        form = LoginForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data["email"]
            password = form.cleaned_data["password"]
            is_allowed, rate_limit_msg = check_login_rate_limit(request, email=email)
            if not is_allowed:
                error = rate_limit_msg
            else:
                user = timing_safe_authenticate(email, password)
                if user is not None:
                    record_login_attempt(request, success=True, email=email)
                    auth_login(request, user, backend='django.contrib.auth.backends.ModelBackend')
                    return redirect("/dashboard")
                else:
                    record_login_attempt(request, success=False, email=email)
                    error = "Credenciais inválidas."
    else:
        form = LoginForm()
    return render(request, "login.html", {"error": error, "form": form})
```

---

## PROBLEMAS A CORRIGIR

### Fix 1 — Fixed Window → Sliding Window em `RateLimiter`

**Problema atual:** O contador usa TTL absoluto. Isso cria "double burst":
5 tentativas no segundo 899 da janela + 5 no segundo 901 = 10 em 2 segundos.

**Solução — Sliding Window com lista de timestamps no DatabaseCache:**

Substituir o valor armazenado no cache de `int` para `list[float]`
(lista de timestamps Unix retornados por `time.time()`).

Lógica obrigatória para cada método:

**`hit(identifier)`:**
1. `timestamps = cache.get(key) or []`
2. `agora = time.time()`
3. Filtrar: `timestamps = [t for t in timestamps if agora - t < self.timeout]`
4. Adicionar: `timestamps.append(agora)`
5. `cache.set(key, timestamps, self.timeout)`
6. Retornar `True` (ou `False` se o `cache.set` lançar exceção)

**`is_allowed(identifier)`:**
1. `timestamps = cache.get(key) or []`
2. `agora = time.time()`
3. `ativos = [t for t in timestamps if agora - t < self.timeout]`
4. Retornar `len(ativos) < self.default_limit`

**`get_remaining(identifier)`:**
1. `timestamps = cache.get(key) or []`
2. `agora = time.time()`
3. `ativos = [t for t in timestamps if agora - t < self.timeout]`
4. Retornar `max(0, self.default_limit - len(ativos))`

**`get_retry_after(identifier)` — MÉTODO NOVO:**
- Retorna `int` com segundos até a tentativa mais antiga expirar
- `timestamps = cache.get(key) or []`
- `agora = time.time()`
- `ativos = sorted([t for t in timestamps if agora - t < self.timeout])`
- Se `not ativos`: retornar `0`
- Retornar `int(self.timeout - (agora - ativos[0])) + 1`
  ("+1" para garantir arredondamento conservador)

**`reset(identifier)`:** mantém comportamento — apenas `cache.delete(key)`.

**Nota sobre concorrência:** O DatabaseCache não tem suporte a operações
atômicas em listas (ao contrário do Redis). Para o caso de uso de login
(não é uma transação financeira), uma imprecisão mínima sob concorrência
extrema é aceitável. Não implementar locking — usar get+set simples.

---

### Fix 2 — Função `get_client_ip(request)` — nova, em `ratelimiters.py`

**Problema atual:** Todas as ocorrências de extração de IP usam
`ip.split(',')[0].strip()` sem validar se o cabeçalho XFF é confiável.
Um atacante em rede direta ao servidor pode forjar o cabeçalho.

**Solução:** Criar função `get_client_ip(request)` em `core/ratelimiters.py`:

```
Lógica:
1. Ler TRUSTED_PROXY_COUNT de settings (default: 1)
2. Ler HTTP_X_FORWARDED_FOR
3. Se ausente: retornar REMOTE_ADDR
4. Dividir por vírgula, strip em cada elemento
5. O IP do cliente real é o elemento na posição [-TRUSTED_PROXY_COUNT - 1]
   contando da direita (o proxy mais à direita é o proxy da borda confiável,
   o IP antes dele é o cliente real)
   Exemplo com TRUSTED_PROXY_COUNT=1 e XFF="1.1.1.1, proxy.vercel.app":
   IPs = ["1.1.1.1", "proxy.vercel.app"]
   cliente = IPs[-(1+1)] = IPs[-2] = "1.1.1.1"  ← correto
6. Validar com ipaddress.ip_address() — se inválido, fallback para REMOTE_ADDR
7. Retornar string do IP
```

**Adicionar em `Rebuild/settings.py`** (após a seção de CACHE):
```python
# Número de proxies reversos confiáveis na borda (Vercel = 1)
TRUSTED_PROXY_COUNT = 1
```

**Substituir TODAS as ocorrências** do padrão antigo em `ratelimiters.py`
e `api_security.py` por `get_client_ip(request)`.

Em `api_security.py`, importar com:
```python
from .ratelimiters import get_client_ip
```

---

### Fix 3 — Header `Retry-After` nas respostas 429

**Problema:** RFC 6585 exige o header `Retry-After` em respostas 429.
Sem ele, clientes legítimos não sabem quando tentar novamente.

**Em `api_security.py` — decorator `api_rate_limit`:**

No bloco de retorno 429, adicionar o header:
```python
response = JsonResponse(
    {"detail": "Limite de requisicoes excedido. Aguarde um momento."},
    status=429
)
response["Retry-After"] = str(timeout)
return response
```

**Em `ratelimiters.py` — `check_login_rate_limit`:**

Alterar a assinatura de retorno para incluir `retry_after`:
```python
def check_login_rate_limit(request, email=None) -> tuple[bool, str | None, int]:
    """
    Returns:
        tuple: (permitido, mensagem_erro, retry_after_segundos)
               retry_after_segundos é 0 quando permitido=True
    """
```

Quando bloqueado por IP: `retry_after = login_ratelimiter.get_retry_after(ip)`
Quando bloqueado por email: `retry_after = login_ratelimiter.get_retry_after(email)`
Quando permitido: `return True, None, 0`

**Em `core/views.py` — função `login`:**

Desembrulhar o terceiro elemento e adicionar header na resposta HTML:
```python
is_allowed, rate_limit_msg, retry_after = check_login_rate_limit(request, email=email)
if not is_allowed:
    response = render(request, "login.html", {"error": rate_limit_msg, "form": form})
    response["Retry-After"] = str(retry_after)
    return response
```

---

### Fix 4 — Modelo `RateLimitAuditLog` + Admin

**Adicionar em `core/models.py`** (após `CredentialAccessLog`):

```python
class RateLimitAuditLog(models.Model):
    """Registro de auditoria de eventos de bloqueio por rate limiting.

    Armazena cada bloqueio efetivo (login ou API) para trilha de auditoria
    e deteccao de ataques. Consultavel via Django Admin.

    O email nunca e armazenado em texto claro — apenas seu hash SHA-256
    para preservar privacidade (PII compliance).

    Attributes:
        event_type: Tipo do evento de bloqueio (login_ip, login_email, api).
        ip_address: Endereco IP do requisitante.
        email_hash: SHA-256 do email (apenas para eventos login_email).
        action: Nome da action da API bloqueada (apenas para eventos api).
        attempt_count: Numero de tentativas ativas no momento do bloqueio.
        timestamp: Momento do bloqueio (auto-adicionado).
        user_agent: User-Agent do requisitante.
        path: Path HTTP da requisicao.
    """

    EVENT_CHOICES = [
        ("login_ip",    "Login bloqueado por IP"),
        ("login_email", "Login bloqueado por email"),
        ("api",         "API bloqueada por rate limit"),
    ]

    event_type    = models.CharField(max_length=20, choices=EVENT_CHOICES, db_index=True)
    ip_address    = models.GenericIPAddressField(blank=True, null=True, db_index=True)
    email_hash    = models.CharField(max_length=64, blank=True, null=True)
    action        = models.CharField(max_length=60, blank=True, null=True)
    attempt_count = models.PositiveIntegerField(default=0)
    timestamp     = models.DateTimeField(auto_now_add=True, db_index=True)
    user_agent    = models.TextField(blank=True, null=True)
    path          = models.CharField(max_length=500, blank=True, null=True)

    class Meta:
        ordering = ["-timestamp"]
        verbose_name = "Log de Rate Limit"
        verbose_name_plural = "Logs de Rate Limit"

    def __str__(self):
        return f"[{self.event_type}] {self.ip_address} em {self.timestamp}"
```

**Adicionar em `core/admin.py`** (importar modelo e registrar no `admin_site`):

```python
from .models import RateLimitAuditLog

class RateLimitAuditLogAdmin(admin.ModelAdmin):
    """Admin do log de bloqueios por rate limiting."""
    list_display  = ("event_type", "ip_address", "action", "attempt_count", "path", "timestamp")
    list_filter   = ("event_type", "timestamp")
    search_fields = ("ip_address", "action", "path")
    readonly_fields = (
        "event_type", "ip_address", "email_hash",
        "action", "attempt_count", "timestamp", "user_agent", "path"
    )
    ordering = ("-timestamp",)

admin_site.register(RateLimitAuditLog, RateLimitAuditLogAdmin)
```

**Criação de logs de auditoria — ONDE e QUANDO:**

- **`check_login_rate_limit` (ratelimiters.py):**
  Criar log **apenas quando `is_allowed()` retornar `False`** (não em cada tentativa).
  - Bloqueio por IP → `event_type="login_ip"`, `ip_address=ip`
  - Bloqueio por email → `event_type="login_email"`, `ip_address=ip`, `email_hash=sha256(email)`
  - `attempt_count` = `len(timestamps_ativos)` (via `get_remaining` invertido ou contagem direta)
  - `user_agent` = `request.META.get("HTTP_USER_AGENT", "")`
  - `path` = `request.path`
  - Envolver em `try/except Exception` — falha no log nunca bloqueia o response

- **`api_rate_limit` decorator (api_security.py):**
  Criar log **apenas quando `counter > limit`**.
  - `event_type="api"`, `ip_address=ip`, `action=action`
  - `attempt_count=counter`
  - `user_agent` e `path` do request
  - Mesma regra: `try/except Exception`

**Import de `RateLimitAuditLog` em `ratelimiters.py` e `api_security.py`:**
Usar import lazy dentro da função para evitar circular import:
```python
def _log_rate_limit_block(...):
    try:
        from core.models import RateLimitAuditLog
        RateLimitAuditLog.objects.create(...)
    except Exception as e:
        logger.error("Falha ao registrar auditoria de rate limit: %s", e)
```

---

### Fix 5 — Corrigir docstring desatualizado em `ratelimiters.py`

Substituir a menção a `LocMemCache` no docstring do módulo pela descrição
correta do backend atual:

```python
"""
Rate Limiting para protecao contra Brute Force e DoS.

Utiliza DatabaseCache do Django como backend de persistencia
(tabela django_cache_table no PostgreSQL via Supabase).
Essencial para ambiente serverless (Vercel) onde LocMemCache
seria zerado a cada cold start, tornando o rate limiter ineficaz.

SEC-002: MITIGACAO DE BRUTE FORCE E CREDENTIAL STUFFING
...
"""
```

---

## TESTES — nova classe `RateLimiterHardeningTest`

Adicionar em `core/tests.py` **após** a classe `RateLimitingSecurityTest` existente.
Usar `django.test.TestCase`, `override_settings`, `unittest.mock.patch`.

```python
import time
import hashlib
from unittest.mock import patch
from django.test import TestCase, Client, override_settings
from django.core.cache import cache
from core.ratelimiters import RateLimiter, get_client_ip, login_ratelimiter
from core.models import User, RateLimitAuditLog


@override_settings(
    INTERNAL_API_KEY="test-key-hardening",
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
    LOGIN_RATE_LIMIT=3,
    LOGIN_RATE_TIMEOUT=60,
)
class RateLimiterHardeningTest(TestCase):
    """Testes de hardening do rate limiter — sliding window, XFF, Retry-After, auditoria."""

    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(
            username="hardening_user",
            email="hardening@example.com",
            password="StrongPass123!"
        )
        self.client = Client()

    def tearDown(self):
        cache.clear()

    # ------------------------------------------------------------------
    # Sliding Window
    # ------------------------------------------------------------------

    def test_sliding_window_blocks_at_limit(self):
        """Rate limiter bloqueia ao atingir o limite da janela."""
        rl = RateLimiter(key_prefix="test_sw", default_limit=3, timeout=60)
        for _ in range(3):
            rl.hit("user_x")
        self.assertFalse(rl.is_allowed("user_x"))

    def test_sliding_window_allows_after_expiry(self):
        """Rate limiter libera após os timestamps expirarem da janela."""
        rl = RateLimiter(key_prefix="test_exp", default_limit=3, timeout=60)
        # Simular 3 hits no "passado" (70 segundos atrás)
        old_time = time.time() - 70
        key = rl._get_key("user_y")
        cache.set(key, [old_time, old_time, old_time], 200)
        # Agora a janela deslizou — deveria liberar
        self.assertTrue(rl.is_allowed("user_y"))

    def test_sliding_window_no_double_burst(self):
        """Sliding window impede double burst que fixed window permitiria."""
        rl = RateLimiter(key_prefix="test_burst", default_limit=3, timeout=60)
        # 2 hits antigos (dentro da janela, 30s atrás)
        recent_time = time.time() - 30
        key = rl._get_key("user_z")
        cache.set(key, [recent_time, recent_time], 200)
        # 1 hit agora — totaliza 3, exatamente no limite
        rl.hit("user_z")
        # Próxima tentativa deve ser bloqueada
        self.assertFalse(rl.is_allowed("user_z"))

    def test_get_remaining_decreases_with_hits(self):
        """get_remaining retorna o número correto de tentativas restantes."""
        rl = RateLimiter(key_prefix="test_rem", default_limit=3, timeout=60)
        self.assertEqual(rl.get_remaining("u1"), 3)
        rl.hit("u1")
        self.assertEqual(rl.get_remaining("u1"), 2)
        rl.hit("u1")
        self.assertEqual(rl.get_remaining("u1"), 1)

    def test_reset_clears_window(self):
        """reset() limpa todos os timestamps da janela."""
        rl = RateLimiter(key_prefix="test_rst", default_limit=3, timeout=60)
        for _ in range(3):
            rl.hit("u2")
        self.assertFalse(rl.is_allowed("u2"))
        rl.reset("u2")
        self.assertTrue(rl.is_allowed("u2"))

    def test_get_retry_after_returns_positive_int(self):
        """get_retry_after retorna inteiro positivo quando bloqueado."""
        rl = RateLimiter(key_prefix="test_ra", default_limit=3, timeout=60)
        for _ in range(3):
            rl.hit("u3")
        retry = rl.get_retry_after("u3")
        self.assertIsInstance(retry, int)
        self.assertGreater(retry, 0)
        self.assertLessEqual(retry, 61)  # nunca maior que timeout + 1

    # ------------------------------------------------------------------
    # get_client_ip — XFF validation
    # ------------------------------------------------------------------

    @override_settings(TRUSTED_PROXY_COUNT=1)
    def test_get_client_ip_trusted_proxy(self):
        """Com TRUSTED_PROXY_COUNT=1, extrai IP correto do XFF."""
        request = self.client.get("/").wsgi_request
        request.META["HTTP_X_FORWARDED_FOR"] = "1.1.1.1, 10.0.0.1"
        request.META["REMOTE_ADDR"] = "10.0.0.1"
        ip = get_client_ip(request)
        self.assertEqual(ip, "1.1.1.1")

    @override_settings(TRUSTED_PROXY_COUNT=1)
    def test_get_client_ip_forged_xff_fallback(self):
        """XFF com IP inválido → fallback para REMOTE_ADDR."""
        request = self.client.get("/").wsgi_request
        request.META["HTTP_X_FORWARDED_FOR"] = "not_an_ip"
        request.META["REMOTE_ADDR"] = "203.0.113.5"
        ip = get_client_ip(request)
        self.assertEqual(ip, "203.0.113.5")

    @override_settings(TRUSTED_PROXY_COUNT=1)
    def test_get_client_ip_no_xff(self):
        """Sem XFF → retorna REMOTE_ADDR diretamente."""
        request = self.client.get("/").wsgi_request
        request.META.pop("HTTP_X_FORWARDED_FOR", None)
        request.META["REMOTE_ADDR"] = "192.168.1.1"
        ip = get_client_ip(request)
        self.assertEqual(ip, "192.168.1.1")

    # ------------------------------------------------------------------
    # Retry-After header
    # ------------------------------------------------------------------

    def test_retry_after_header_on_login_block(self):
        """Response de login bloqueado contém header Retry-After."""
        # Fazer 3 tentativas falhas (igual ao LOGIN_RATE_LIMIT do override)
        for _ in range(3):
            self.client.post("/login/", {
                "email": "hardening@example.com",
                "password": "wrong_password"
            })
        # Na próxima, deve vir bloqueado com Retry-After
        response = self.client.post("/login/", {
            "email": "hardening@example.com",
            "password": "wrong_password"
        })
        self.assertIn("Retry-After", response)
        retry_val = int(response["Retry-After"])
        self.assertGreater(retry_val, 0)

    def test_retry_after_header_on_api_429(self):
        """Response da API com 429 contém header Retry-After."""
        self.client.login(username="hardening_user", password="StrongPass123!")
        # Fazer (API_RATE_LIMIT + 1) requests ao mesmo endpoint
        # Usar override para um limite baixo testável
        with override_settings(API_RATE_LIMIT=2, API_RATE_TIMEOUT=30):
            cache.clear()
            response = None
            for _ in range(4):
                response = self.client.get(
                    "/api/treasury/expenses",
                    HTTP_X_API_KEY="test-key-hardening"
                )
            if response and response.status_code == 429:
                self.assertIn("Retry-After", response)
                self.assertGreater(int(response["Retry-After"]), 0)

    # ------------------------------------------------------------------
    # RateLimitAuditLog
    # ------------------------------------------------------------------

    def test_audit_log_created_on_login_ip_block(self):
        """Bloqueio por IP cria RateLimitAuditLog com event_type=login_ip."""
        for _ in range(4):  # 3 = limite, 4ª é o bloqueio
            self.client.post("/login/", {
                "email": "hardening@example.com",
                "password": "wrong"
            })
        self.assertTrue(
            RateLimitAuditLog.objects.filter(event_type="login_ip").exists()
        )

    def test_audit_log_email_is_hashed_not_plaintext(self):
        """Email no log é armazenado como hash, nunca em texto claro."""
        email = "hardening@example.com"
        for _ in range(4):
            self.client.post("/login/", {
                "email": email,
                "password": "wrong"
            })
        # Nenhum log deve conter o email em texto claro
        logs = RateLimitAuditLog.objects.all()
        for log in logs:
            # email_hash deve ser hash SHA-256, não o email original
            if log.email_hash:
                self.assertNotEqual(log.email_hash, email)
                expected_hash = hashlib.sha256(email.encode()).hexdigest()
                self.assertEqual(log.email_hash, expected_hash)

    def test_audit_log_not_created_below_limit(self):
        """Tentativas abaixo do limite NÃO criam logs de auditoria."""
        # 1 tentativa falha (< limite de 3)
        self.client.post("/login/", {
            "email": "hardening@example.com",
            "password": "wrong"
        })
        self.assertEqual(RateLimitAuditLog.objects.count(), 0)

    def test_audit_log_ip_address_is_recorded(self):
        """Log de auditoria registra o IP correto."""
        for _ in range(4):
            self.client.post(
                "/login/",
                {"email": "hardening@example.com", "password": "wrong"},
                REMOTE_ADDR="203.0.113.42"
            )
        log = RateLimitAuditLog.objects.filter(event_type="login_ip").first()
        self.assertIsNotNone(log)
        self.assertEqual(log.ip_address, "203.0.113.42")
```

---

## REGRAS OBRIGATÓRIAS DE IMPLEMENTAÇÃO

1. **Não quebrar interface pública:** `is_allowed()`, `hit()`, `reset()`,
   `get_remaining()` mantêm as mesmas assinaturas. Apenas `check_login_rate_limit`
   passa de `tuple[bool, str|None]` para `tuple[bool, str|None, int]`.

2. **Import lazy de `RateLimitAuditLog`** em `ratelimiters.py` e `api_security.py`
   (dentro da função, não no topo do arquivo) para evitar circular import.

3. **Logging de auditoria nunca bloqueia o response** — sempre em `try/except`.

4. **`record_login_attempt` NÃO cria logs de auditoria** — apenas gerencia
   contadores. Criação de logs é exclusiva de `check_login_rate_limit` e
   `api_rate_limit`.

5. **`RateLimitAuditLog` sem ForeignKey para User** — bloqueios por IP não
   têm usuário associado. Armazenar apenas dados anônimos/pseudônimos.

6. **Zero novas dependências externas** — usar apenas `hashlib`, `ipaddress`,
   `time`, `logging` e o ORM do Django.

7. **Preservar todos os comentários e docstrings existentes.** Novos
   docstrings seguem o estilo do projeto (Google style, texto em PT-BR).

8. **O campo `attempt_count`** deve refletir o número de timestamps ativos
   no momento exato do bloqueio (resultado do filtro da sliding window).

9. **`get_client_ip` deve ser exportada** de `ratelimiters.py` e importada
   em `api_security.py` via `from .ratelimiters import get_client_ip`.

10. **A migration** deve ser gerada manualmente seguindo o padrão das
    migrations existentes em `core/migrations/`. Verificar o último número
    e incrementar. Incluir os dois `indexes` do modelo.

---

## ENTREGÁVEIS ESPERADOS

Fornecer o código **completo** (não trechos parciais) de:

1. `core/ratelimiters.py` — versão completa com sliding window + `get_client_ip` + `get_retry_after`
2. `core/api_security.py` — versão completa com `get_client_ip` importado + `Retry-After` + log de auditoria
3. `core/models.py` — versão completa com `RateLimitAuditLog` adicionado ao final
4. `core/admin.py` — versão completa com `RateLimitAuditLogAdmin` registrado
5. `core/views.py` — **apenas o trecho da função `login`** atualizado (desembrulhar 3-tupla + Retry-After header)
6. `Rebuild/settings.py` — **apenas as linhas novas** com comentário indicando onde inserir
7. `core/migrations/000X_add_ratelimitauditlog.py` — migration completa e correta
8. Bloco de código da classe `RateLimiterHardeningTest` pronta para colar em `core/tests.py`
