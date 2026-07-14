def social_accounts(request):
    if request.user.is_authenticated:
        accounts = list(request.user.social_auth.all())
        return {'social_accounts': accounts, 'has_social_auth': len(accounts) > 0}
    return {}
