"""
Utilitários para proteção contra Timing Attacks na autenticação.

SEC-001: MITIGAÇÃO DE TIMING ATTACKS

A função timing_safe_authenticate usa um hash de senha 'dummy' 
para garantir que o tempo de execução seja igual independentemente 
de o usuário existir ou não no banco de dados.

CWE-208: Observable Timing Discrepancy
"""

import time
from django.contrib.auth.hashers import check_password, make_password
from .models import User

# Hash de senha 'dummy' usado para gastar tempo quando o usuário não existe
_DUMMY_PASSWORD_HASH = make_password("this_is_a_dummy_password_never_matches_anything")

def timing_safe_authenticate(email, password):
    """
    Autentica um usuário de forma segura contra timing attacks.
    
    Args:
        email: Email do usuário
        password: Senha em texto plano
        
    Returns:
        User instance se autenticado, None caso contrário.
        Sempre executa check_password em um hash (real ou dummy),
        garantindo tempo de execução constante para existência/não-existência.
    """
    # Busca o usuário (não levanta exceção se não existir)
    user = User.objects.filter(email=email).first()
    
    if user is not None:
        # Usuário existe - verifica a senha
        if check_password(password, user.password):  
            if user.is_active:
                return user
            return None
        else:
            # Senha incorreta, mas já gastamos tempo com check_password real
            return None
    else:
        # Usuário NÃO existe - gasta tempo similar verificando senha dummy
        # Isso faz o atacante não saber se o usuário existe ou não
        check_password(password, _DUMMY_PASSWORD_HASH)
        return None


def timing_safe_check_password(password, hash_to_check):
    """
    Wrapper timing-safe genérico para verificação de senha.
    Útil para endpoints de reset de senha ou backstage.
    """
    return check_password(password, hash_to_check)
