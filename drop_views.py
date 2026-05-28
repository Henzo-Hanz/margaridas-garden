import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'Rebuild.settings')
django.setup()

from django.db import connection

with connection.cursor() as cursor:
    cursor.execute("""
        DROP VIEW IF EXISTS safe_sessions CASCADE;
        DROP VIEW IF EXISTS safe_social_auth CASCADE;
        DROP VIEW IF EXISTS safe_users CASCADE;
        DROP VIEW IF EXISTS safe_credentials CASCADE;
        DROP VIEW IF EXISTS safe_incomes CASCADE;
        DROP VIEW IF EXISTS safe_expenses CASCADE;
    """)
    print("Views dropped successfully.")
