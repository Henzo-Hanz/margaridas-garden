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

    Attributes:
        password: Campo de senha com widget PasswordInput (oculta digitacao).
    """

    password = forms.CharField(widget=forms.PasswordInput)
    captcha_field = CaptchaField()

    class Meta:
        model = User
        fields = ["username", "email", "password"]

    def clean_email(self):
        """Verifica se o email ja esta cadastrado no banco.

        Returns:
            str: Email validado (normalizado para minusculas).

        Raises:
            ValidationError: Se o email ja existe no banco.
        """
        email = self.cleaned_data.get("email")
        if email:
            email = email.lower().strip()
        if User.objects.filter(email=email).exists():
            raise forms.ValidationError("E-mail inválido")
        return email

    def clean_password(self):
        """Valida o comprimento minimo e a forca da senha.

        Returns:
            str: Senha validada.

        Raises:
            ValidationError: Se a senha nao atender aos criterios.
        """
        password = self.cleaned_data.get("password")
        if len(password) < 8:
            raise forms.ValidationError("Senha deve ter pelo menos 8 caracteres")
        validate_password_strength(password)
        return password

    def save(self, commit=True):
        """Salva o usuario com a senha hash (nao em texto plano).

        Args:
            commit (bool): Se True, persiste no banco imediatamente.

        Returns:
            User: Instancia do usuario criado (sem senha em texto plano).
        """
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
        email = self.cleaned_data.get("username")  # campo se chama username por herança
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


        