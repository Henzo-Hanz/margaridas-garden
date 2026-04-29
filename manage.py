#!/usr/bin/env python
"""Django's command-line utility for administrative tasks."""
import os
import sys
from utils.email_admin import enviar_erros_admin, init_admin_email
import django


def main():
    """Run administrative tasks."""
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'Rebuild.settings')
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc
    if len(sys.argv) > 1 and sys.argv[1] == 'runserver':
        django.setup() 
        #undo in prod 
        #init_admin_email()
    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()
    enviar_erros_admin()
    
