from django.core.exceptions import ValidationError
from django.utils import timezone
from dateutil.relativedelta import relativedelta


def validate_positive_value(value):
    """Validate that a value is positive."""
    if not isinstance(value, (int, float)):
        raise ValidationError('O valor deve ser um número.')
    if value <= 0:
        raise ValidationError('O valor deve ser positivo.')


def validate_not_future_date(value):
    """Validate that a date is not in the future."""
    if value > timezone.now():
        raise ValidationError('Data não pode ser futura.')


def validate_reasonable_financial_value(value):
    """Validate that a financial value is within reasonable bounds."""
    if value < 0.01:
        raise ValidationError('O valor deve ser maior que zero.')
    if value > 1000000:  # 1 million limit
        raise ValidationError('O valor é demasiado grande.')


def validate_notes_length(notes, max_length=200):
    """Validate that notes don't exceed maximum length."""
    if notes and len(notes) > max_length:
        raise ValidationError(f'Observações não podem ter mais de {max_length} caracteres.')


def validate_service_name(service_name):
    """Validate service name for credentials."""
    if not service_name or len(service_name.strip()) == 0:
        raise ValidationError('Nome do serviço é obrigatório.')
    if len(service_name) > 200:
        raise ValidationError('Nome do serviço não pode ter mais de 200 caracteres.')


def validate_username(username):
    """Validate username for credentials."""
    if username is not None and len(username) > 200:
        raise ValidationError('Nome de usuário não pode ter mais de 200 caracteres.')


def validate_expense_income_name(name):
    """Validate name for expenses and incomes."""
    if not name or len(name.strip()) == 0:
        raise ValidationError('Nome/descrição é obrigatório.')
    if len(name) > 200:
        raise ValidationError('Nome/descrição não pode ter mais de 200 caracteres.')


def validate_password_strength(password):
    """Validate password strength."""
    if len(password) < 8:
        raise ValidationError('Senha deve ter pelo menos 8 caracteres.')
    # Additional strength checks could be added here