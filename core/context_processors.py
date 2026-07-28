from .models import ConsentLog


def social_accounts(request):
    if request.user.is_authenticated:
        accounts = list(request.user.social_auth.all())
        return {'social_accounts': accounts, 'has_social_auth': len(accounts) > 0}
    return {}


def consent_status(request):
    ctx = {}
    if request.user.is_authenticated:
        has_privacy = ConsentLog.objects.filter(
            user=request.user, consent_type='privacy'
        ).exists()
        has_terms = ConsentLog.objects.filter(
            user=request.user, consent_type='terms'
        ).exists()
        ctx['consent_pending'] = not (has_privacy and has_terms)
    return ctx
