from django.conf import settings
from mfa.models import MFAKey


def mfa_nudge(request):
    """Injeta contexto de nudge MFA para templates autenticados.

    Cacheia a existencia de chaves MFA na sessao para evitar uma
    query no banco em toda pagina autenticada.

    Retorna mfa_nudge_type:
        'no_mfa'  - usuario sem chave MFA (nudge "configure MFA")
        'skipped' - usuario pulou MFA mesmo tendo chave (banner amarelo)
        None      - MFA OK ou ja dispensado
    """
    if not request.user.is_authenticated:
        return {'mfa_nudge_type': None}

    if request.session.get('mfa_nudge_dismissed'):
        return {'mfa_nudge_type': None}

    if request.session.get('mfa_skipped'):
        return {'mfa_nudge_type': 'skipped'}

    cached_has_keys = request.session.get('mfa_nudge_has_keys')
    if cached_has_keys is not None:
        has_mfa_keys = cached_has_keys
    else:
        has_mfa_keys = MFAKey.objects.filter(user=request.user).exists()
        request.session['mfa_nudge_has_keys'] = has_mfa_keys

    if not has_mfa_keys:
        session_key = f'mfa_nudge_checked_{request.user.pk}'
        if request.session.get(session_key):
            return {'mfa_nudge_type': None}
        request.session[session_key] = True
        return {
            'mfa_nudge_type': 'no_mfa',
            'mfa_trust_days': request.user.mfa_trust_days or getattr(settings, 'MFA_TRUST_DAYS', 7),
        }

    return {'mfa_nudge_type': None}
