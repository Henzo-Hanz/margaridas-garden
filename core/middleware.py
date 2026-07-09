import re
from django.shortcuts import redirect
from django.urls import reverse


EXEMPT_URLS = [
    re.compile(r'^/mfa/'),
    re.compile(r'^/login/'),
    re.compile(r'^/cadastro/'),
    re.compile(r'^/logout/'),
    re.compile(r'^/index/'),
    re.compile(r'^/$'),
    re.compile(r'^/password_reset/'),
    re.compile(r'^/reset/'),
    re.compile(r'^/social/'),
    re.compile(r'^/staticfiles/'),
    re.compile(r'^/captcha/'),
    re.compile(r'^/oauth2/checkin/'),
    re.compile(r'^/api/csrf'),
    re.compile(r'^/hijack/'),
]


class MFAEnforceMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if getattr(request.user, 'is_hijacked', False) or bool(request.session.get('hijack_history', [])):
            return self.get_response(request)
        path = request.path_info
        if (request.user.is_authenticated
                and not any(p.match(path) for p in EXEMPT_URLS)
                and not request.user.mfakey_set.exists()):
            return redirect('/mfa/checkin/')
        return self.get_response(request)
