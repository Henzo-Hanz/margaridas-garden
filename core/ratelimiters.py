"""
Módulo de Rate Limiting para proteção contra Brute Force e DoS.
Utiliza o cache do Django (LocMemCache por padrão, 
Redis recomendado para produção).

SEC-002: MITIGAÇÃO DE BRUTE FORCE E CREDENTIAL STUFFING
"""

import hashlib
from django.core.cache import cache
from django.conf import settings

class RateLimiter:
    """Gerenciador de rate limiting por IP e chave customizada."""
    
    def __init__(self, key_prefix="rl", default_limit=5, timeout=900):
        self.key_prefix = key_prefix
        self.default_limit = default_limit
        self.timeout = timeout
    
    def _get_key(self, identifier):
        """Gera uma chave de cache única e segura."""
        # Usa hash para evitar key injection no cache
        identifier_hash = hashlib.sha256(str(identifier).encode()).hexdigest()[:16]
        return f"{self.key_prefix}:{identifier_hash}"
    
    def is_allowed(self, identifier):
        """Verifica se o identificador (IP, email, etc.) pode prosseguir."""
        key = self._get_key(identifier)
        count = cache.get(key, 0)
        
        if count >= self.default_limit:
            # Tentativa bloqueada - log para análise
            return False
        return True
    
    def hit(self, identifier, increment=1):
        """Registra uma tentativa."""
        key = self._get_key(identifier)
        try:
            current = cache.get(key, 0)
            cache.set(key, current + increment, self.timeout)
        except Exception:
            # Em caso de falha no cache, não bloqueia o login
            pass
    
    def get_remaining(self, identifier):
        """Retorna tentativas restantes."""
        key = self._get_key(identifier)
        count = cache.get(key, 0)
        return max(0, self.default_limit - count)
    
    def reset(self, identifier):
        """Reseta o contador para um identificador."""
        key = self._get_key(identifier)
        cache.delete(key)

# Instância para rate limiting de login (5 tentativas a cada 15 min)
login_ratelimiter = RateLimiter(
    key_prefix="login",
    default_limit=getattr(settings, "LOGIN_RATE_LIMIT", 5),  
    timeout=getattr(settings, "LOGIN_RATE_TIMEOUT", 900)  # 15 min
)

# Instância para rate limiting geral de APIs (100 req/min)
api_ratelimiter = RateLimiter(
    key_prefix="api",
    default_limit=getattr(settings, "API_RATE_LIMIT", 100),
    timeout=getattr(settings, "API_RATE_TIMEOUT", 60)
)


def check_login_rate_limit(request):
    """Verifica se o IP/email pode tentar login."""
    # Prioriza IP real (considerando proxies)
    ip = request.META.get('HTTP_X_FORWARDED_FOR', request.META.get('REMOTE_ADDR', '0.0.0.0'))
    ip = ip.split(',')[0].strip()  # Pega o primeiro IP se for uma lista
    
    if not login_ratelimiter.is_allowed(ip):
        return False, "Muitas tentativas. Aguarde 15 minutos antes de tentar novamente."
    
    return True, None


def record_login_attempt(request, success=False):
    """Registra o resultado de uma tentativa de login."""
    ip = request.META.get('HTTP_X_FORWARDED_FOR', request.META.get('REMOTE_ADDR', '0.0.0.0'))
    ip = ip.split(',')[0].strip()
    
    if success:
        login_ratelimiter.reset(ip)  # Limpa em caso de sucesso
    else:
        login_ratelimiter.hit(ip)
