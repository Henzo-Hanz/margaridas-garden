"""
Utilitarios para protecao contra Timing Attacks na autenticacao.

SEC-001: MITIGACAO DE TIMING ATTACKS (CWE-208)

A funcao timing_safe_authenticate usa um hash de senha 'dummy'
para garantir que o tempo de execucao seja constante independentemente
de o usuario existir ou nao no banco de dados.

Isso impede ataques de enumeracao de usuarios baseados em
diferencas de tempo de resposta: se o usuario nao existe,
gastamos tempo similar verificando uma senha dummy.
"""

from django.contrib.auth.hashers import check_password, make_password
from .models import User

_DUMMY_PASSWORD_HASH = make_password(
    "this_is_a_dummy_password_never_matches_anything"
)
"""Hash dummy usado para equalizar tempo quando o usuario nao existe."""


def timing_safe_authenticate(email, password):
    """Autentica um usuario de forma segura contra timing attacks.

    Executa check_password em um hash (real ou dummy) em ambos os
    casos (usuario existe ou nao), garantindo tempo de resposta
    constante e prevenindo enumeracao de usuarios via timing.

    Args:
        email (str): Email do usuario.
        password (str): Senha em texto plano.

    Returns:
        User or None: Instancia do usuario se autenticado e ativo,
                      None caso contrario.
    """
    user = User.objects.filter(email=email).only("password", "is_active").first()

    if user is not None:
        if check_password(password, user.password):
            if user.is_active:
                return user
            return None
        else:
            return None
    else:
        check_password(password, _DUMMY_PASSWORD_HASH)
        return None


def timing_safe_check_password(password, hash_to_check):
    """Wrapper generico timing-safe para verificacao de senha.

    Util para endpoints de reset de senha ou backstage onde
    o tempo de verificacao nao deve vazar informacao.

    Args:
        password (str): Senha em texto plano a verificar.
        hash_to_check (str): Hash da senha para comparacao.

    Returns:
        bool: True se a senha corresponde ao hash.
    """
    return check_password(password, hash_to_check)
