#!/usr/bin/env python
"""Utilitario de linha de comando do Django para tarefas administrativas.

Expoe comandos como runserver, migrate, makemigrations, shell, etc.
Este e o ponto de entrada padrao para interagir com o projeto Rebuild.

Uso: python manage.py <comando> [opcoes]
"""
import os
import sys


def main():
    """Executa tarefas administrativas do Django a partir da linha de comando.

    Configura a variavel DJANGO_SETTINGS_MODULE para o modulo de
    configuracoes do projeto Rebuild e delega a execucao ao
    execute_from_command_line do Django.

    Raises:
        ImportError: Se o Django nao estiver instalado ou o ambiente
                     virtual nao estiver ativado.
    """
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'Rebuild.settings')
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()