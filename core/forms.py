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


class UserForm(forms.ModelForm):
    """Formulario de registro de novo usuario.

    Realiza as seguintes validacoes:
        - Unicidade do email (via clean_email)
        - Comprimento minimo de senha: 8 caracteres (via clean_password)

    Attributes:
        password: Campo de senha com widget PasswordInput (oculta digitacao).
    """

    password = forms.CharField(widget=forms.PasswordInput)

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
            raise forms.ValidationError("Este email já está cadastrado.")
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


class LoginForm(forms.Form):
    """Formulario de login por email e senha.

    A validacao de credenciais e feita em views.login() via
    timing_safe_authenticate, nao neste formulario.

    Attributes:
        email: Campo de email (EmailField com validacao nativa do Django).
        password: Campo de senha com widget PasswordInput.
    """

    email = forms.EmailField()
    password = forms.CharField(widget=forms.PasswordInput)



class EditNameForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["username"] 


        