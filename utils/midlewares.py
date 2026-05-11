# middleware.py
from django.conf import settings

class ServerStartMiddleware:
    _notified = False  # flag de classe, compartilhada entre requests

    def __init__(self, get_response):
        self.get_response = get_response
        
        if not ServerStartMiddleware._notified:
            ServerStartMiddleware._notified = True
            from utils.email_admin import init_admin_email
            init_admin_email()

    def __call__(self, request):
        return self.get_response(request)