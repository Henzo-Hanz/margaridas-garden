"""
Formularios do Margarida's Garden.

Gerencia a validacao e entrada de dados para registro e login
de usuarios pelo backend Django (nao OAuth2).

UserForm:
    - Registro com username, email e password
    - Validacao de unicidade de email
    - Verificacao opcional de DNS MX do dominio
    - Hash da senha via set_password() antes de salvar

LoginForm:
    - Autenticacao por email + password
    - Sem validacao customizada (delegada a timing_safe_authenticate)
"""

from django import forms
from .models import User
from .validators import validate_password_strength
from captcha.fields import CaptchaField

from django.contrib.auth.forms import AuthenticationForm
from django.core.exceptions import ValidationError

from .timing_utils import timing_safe_authenticate
from .ratelimiters import check_login_rate_limit, record_login_attempt


class UserForm(forms.ModelForm):
    """Formulario de registro de novo usuario.

    Realiza as seguintes validacoes:
        - Unicidade do email (via clean_email)
        - Comprimento minimo de senha: 8 caracteres (via clean_password)
        - Aceitacao dos Termos e Politica de Privacidade (via clean)

    Attributes:
        password: Campo de senha com widget PasswordInput (oculta digitacao).
    """

    password = forms.CharField(
        widget=forms.PasswordInput,
        help_text="A senha deve conter: minimo 8 caracteres, pelo menos uma letra maiuscula, uma minuscula, um numero e um caractere especial (!@#$%%^&amp;*()_+-=[]{}|;:,.<>?~)"
    )
    captcha_field = CaptchaField(error_messages={'invalid': 'captcha invalido'})
    accept_terms = forms.BooleanField(
        required=True,
        error_messages={'required': 'Voce precisa aceitar os Termos de Uso e a Politica de Privacidade.'}
    )

    class Meta:
        model = User
        fields = ["username", "email", "password"]

    def clean(self):
        cleaned = super().clean()
        email = cleaned.get("email")
        password = cleaned.get("password")
        accept_terms = cleaned.get("accept_terms")
        errors = {}

        if not email:
            errors["email"] = "Este campo é obrigatório."
        else:
            email = email.lower().strip()
            cleaned["email"] = email
            email_exists = User.objects.filter(email=email).exists()

            if email_exists:
                errors["email"] = "E-mail inválido"

            if not password:
                errors["password"] = "Este campo é obrigatório."
            elif len(password) < 8:
                errors["password"] = "Senha deve ter pelo menos 8 caracteres"
            else:
                try:
                    validate_password_strength(password)
                except forms.ValidationError:
                    errors["password"] = "A senha nao atende os requisitos minimos de seguranca."

        if not accept_terms:
            errors["accept_terms"] = "Voce precisa aceitar os Termos de Uso e a Politica de Privacidade para se cadastrar."

        if errors:
            for field, msg in errors.items():
                self.add_error(field, msg)
        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password"])
        if commit:
            user.save()
        return user


class LoginForm(AuthenticationForm):
    """Form de login adaptado ao contrato esperado por mfa.views.LoginView.

    Autentica via SEC-001 (timing-safe) + SEC-002 (rate limit) dentro do
    proprio clean(), preenchendo self.user_cache para que form.get_user()
    funcione como a mfa.views.LoginView espera.
    """

    username = forms.EmailField(label="Email")
    error_messages = {
        **AuthenticationForm.error_messages,
        "rate_limited": "%(message)s",
    }

    def clean(self):
        email_raw = self.cleaned_data.get("username")  # campo se chama username por herança
        email = email_raw.lower().strip() if email_raw else None
        password = self.cleaned_data.get("password")

        if email is None or not password:
            return self.cleaned_data

        request = self.request

        is_allowed, rate_limit_msg, retry_after = check_login_rate_limit(request, email=email)
        if not is_allowed:
            self._retry_after = retry_after  # a view pode ler isso se precisar do header
            raise ValidationError(rate_limit_msg, code="rate_limited")

        user = timing_safe_authenticate(email, password)
        if user is None:
            record_login_attempt(request, success=False, email=email)
            raise self.get_invalid_login_error()

        record_login_attempt(request, success=True, email=email)
        user.backend = 'django.contrib.auth.backends.ModelBackend'
        self.confirm_login_allowed(user)
        self.user_cache = user
        return self.cleaned_data


class EditNameForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["username"] 


        