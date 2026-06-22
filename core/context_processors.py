from django.conf import settings


def mfa_nudge(request):
    """Injeta contexto de nudge MFA para templates autenticados.

    Retorna mfa_nudge_type:
        'no_mfa'  - usuario autenticado sem nenhuma chave MFA cadastrada
        'skipped' - usuario que pulou o desafio MFA na sessao atual
        None      - usuario com MFA verificado (nao exibir banner)
    """
    if not request.user.is_authenticated:
        return {'mfa_nudge_type': None}

    if request.session.get('mfa_skipped'):
        return {'mfa_nudge_type': 'skipped'}

    from mfa.models import MFAKey
    has_mfa_keys = MFAKey.objects.filter(user=request.user).exists()

    if not has_mfa_keys:
        return {'mfa_nudge_type': 'no_mfa'}

    return {'mfa_nudge_type': None}
