import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'Rebuild.settings')
django.setup()

from django.db import connection

with connection.cursor() as cursor:
    cursor.execute("SELECT viewname FROM pg_views WHERE schemaname = 'public';")
    views = cursor.fetchall()
    print('Views:', [v[0] for v in views])
    
    cursor.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'public';")
    tables = cursor.fetchall()
    print('Tables:', [t[0] for t in tables])
