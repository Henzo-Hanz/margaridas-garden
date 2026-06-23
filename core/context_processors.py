from django.conf import settings
from django.utils import timezone
from mfa.models import MFAKey
from .models import TrustedDevice


def mfa_nudge(request):
    """Injeta contexto de nudge MFA para templates autenticados.

    Retorna mfa_nudge_type:
        'no_mfa'  - usuario sem chave MFA (nudge "configure MFA")
        'skipped' - usuario pulou MFA mesmo tendo chave (banner amarelo)
        None      - MFA OK ou ja dispensado
    """
    if not request.user.is_authenticated:
        return {'mfa_nudge_type': None}

    if request.session.get('mfa_nudge_dismissed'):
        return {'mfa_nudge_type': None}

    has_mfa_keys = MFAKey.objects.filter(user=request.user).exists()

    if not has_mfa_keys:
        return {
            'mfa_nudge_type': 'no_mfa',
            'mfa_trust_days': request.user.mfa_trust_days or getattr(settings, 'MFA_TRUST_DAYS', 7),
        }

    skipped = TrustedDevice.objects.filter(
        user=request.user, method='skip_mfa', expires_at__gt=timezone.now()
    ).exists()
    if skipped:
        return {'mfa_nudge_type': 'skipped'}

    return {'mfa_nudge_type': None}
