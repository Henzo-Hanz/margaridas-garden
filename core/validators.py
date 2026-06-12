"""
Validadores customizados para campos do Margarida's Garden.

Fornece funcoes de validacao para nomes, valores financeiros,
senhas e observacoes utilizadas nas views e formularios da aplicacao.

Nota: validate_not_future_date e validate_reasonable_financial_value
estao definidas mas nao sao utilizadas atualmente no codigo.
"""

import re
from django.core.exceptions import ValidationError
from django.utils import timezone
from dateutil.relativedelta import relativedelta
from decimal import Decimal

def validate_positive_value(value):
    """Valida que um valor numerico e positivo (> 0).

    Args:
        value: Valor a ser validado (int, float ou Decimal).

    Raises:
        ValidationError: Se o valor nao for numerico ou for <= 0.
    """
    if not isinstance(value, (int, float, Decimal)):
        raise ValidationError('O valor deve ser um número.')
    if value <= 0:
        raise ValidationError('O valor deve ser positivo.')


def validate_not_future_date(value):
    """Valida que uma data nao esta no futuro.

    Args:
        value: Data a ser validada (datetime).

    Raises:
        ValidationError: Se a data for futura em relacao a agora.

    Note:
        Nao utilizada atualmente. Mantida para uso futuro.
    """
    if value > timezone.now():
        raise ValidationError('Data não pode ser futura.')


def validate_reasonable_financial_value(value):
    """Valida que um valor financeiro esta dentro de limites aceitaveis.

    Args:
        value: Valor a ser validado (float).

    Raises:
        ValidationError: Se o valor for < 0.01 ou > 1.000.000.

    Note:
        Nao utilizada atualmente. Mantida para uso futuro.
    """
    if value < 0.01:
        raise ValidationError('O valor deve ser maior que zero.')
    if value > 1000000:
        raise ValidationError('O valor é demasiado grande.')


def validate_notes_length(notes, max_length=200):
    """Valida que observacoes nao excedem o comprimento maximo.

    Args:
        notes (str): Texto das observacoes.
        max_length (int, opcional): Tamanho maximo permitido. Padrao: 200.

    Raises:
        ValidationError: Se as observacoes excederem o limite.
    """
    if notes and len(notes) > max_length:
        raise ValidationError(f'Observações não podem ter mais de {max_length} caracteres.')


def validate_service_name(service_name):
    """Valida o nome de um servico para credenciais.

    Args:
        service_name (str): Nome do servico.

    Raises:
        ValidationError: Se vazio ou exceder 200 caracteres.
    """
    if not service_name or len(service_name.strip()) == 0:
        raise ValidationError('Nome do serviço é obrigatório.')
    if len(service_name) > 200:
        raise ValidationError('Nome do serviço não pode ter mais de 200 caracteres.')


def validate_username(username):
    """Valida o nome de usuario para credenciais.

    Args:
        username (str, optional): Nome de usuario.

    Raises:
        ValidationError: Se exceder 200 caracteres (None e aceito).
    """
    if username is not None and len(username) > 200:
        raise ValidationError('Nome de usuário não pode ter mais de 200 caracteres.')


def validate_expense_income_name(name):
    """Valida o nome/descricao de despesas e receitas.

    Args:
        name (str): Nome da despesa ou receita.

    Raises:
        ValidationError: Se vazio ou exceder 200 caracteres.
    """
    if not name or len(name.strip()) == 0:
        raise ValidationError('Nome/descrição é obrigatório.')
    if len(name) > 200:
        raise ValidationError('Nome/descrição não pode ter mais de 200 caracteres.')


def validate_password_strength(password):
    """Valida a forca da senha com requisitos de complexidade.

    Exige:
        - Minimo 8 caracteres
        - Pelo menos 1 letra maiuscula
        - Pelo menos 1 letra minuscula
        - Pelo menos 1 numero
        - Pelo menos 1 caractere especial

    Args:
        password (str): Senha em texto plano.

    Raises:
        ValidationError: Se a senha nao atender aos requisitos.
    """
    if len(password) < 8:
        raise ValidationError('Senha deve ter pelo menos 8 caracteres.')
    if not re.search(r'[A-Z]', password):
        raise ValidationError('Senha deve conter pelo menos uma letra maiuscula.')
    if not re.search(r'[a-z]', password):
        raise ValidationError('Senha deve conter pelo menos uma letra minuscula.')
    if not re.search(r'[0-9]', password):
        raise ValidationError('Senha deve conter pelo menos um numero.')
    if not re.search(r'[!@#$%^&*()_+\-=\[\]{}|;:,.<>?~]', password):
        raise ValidationError('Senha deve conter pelo menos um caractere especial.')


def check_password_strength(password):
    """Retorna lista de requisitos nao atendidos. Lista vazia = forte.

    Diferente de validate_password_strength, esta funcao nao lanca
    excecao. Usada pelo frontend e pelo backend para exibir todos
    os requisitos faltantes de uma vez.

    Args:
        password (str): Senha em texto plano.

    Returns:
        list: Lista de strings com os requisitos nao atendidos.
    """
    errors = []
    if len(password) < 8:
        errors.append("minimo 8 caracteres")
    if not re.search(r'[A-Z]', password):
        errors.append("pelo menos uma letra maiuscula")
    if not re.search(r'[a-z]', password):
        errors.append("pelo menos uma letra minuscula")
    if not re.search(r'[0-9]', password):
        errors.append("pelo menos um numero")
    if not re.search(r'[!@#$%^&*()_+\-=\[\]{}|;:,.<>?~]', password):
        errors.append("pelo menos um caractere especial")
    return errors
