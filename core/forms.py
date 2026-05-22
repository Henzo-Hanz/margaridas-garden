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
import dns.resolver


class UserForm(forms.ModelForm):
    """Formulario de registro de novo usuario.

    Realiza as seguintes validacoes:
        - Unicidade do email (via clean_email)
        - Comprimento minimo de senha: 8 caracteres (via clean_password)
        - (Opcional) Consulta DNS MX para validar dominio do email
          (via is_valid_email - atualmente nao chamada no fluxo)

    Attributes:
        password: Campo de senha com widget PasswordInput (oculta digitacao).

    Note:
        O metodo is_valid_email() esta definido mas nao e chamado
        automaticamente no fluxo de validacao. Para ativa-lo, adicione
        uma chamada explicita em clean().
    """

    password = forms.CharField(widget=forms.PasswordInput)

    class Meta:
        model = User
        fields = ["username", "email", "password"]

    def is_valid_email(self):
        """Valida o dominio do email via consulta DNS MX.

        Realiza uma resolucao de registro MX para o dominio do email.
        Falha se o dominio nao possui servidores de email configurados.

        Returns:
            bool: True se o dominio possui registros MX.

        Raises:
            ValidationError: Se o dominio nao existe (NXDOMAIN) ou
                            se ocorrer erro na consulta DNS.
        """
        try:
            dns.resolver.resolve(self.cleaned_data.get("email").split("@")[1], 'MX')
            return True
        except dns.resolver.NXDOMAIN:
            raise forms.ValidationError("O domínio do email inválido.")
        except Exception:
            raise forms.ValidationError("Erro ao verificar o domínio do email,tente novamente.")

    def clean_email(self):
        """Verifica se o email ja esta cadastrado no banco.

        Returns:
            str: Email validado.

        Raises:
            ValidationError: Se o email ja existe no banco.
        """
        email = self.cleaned_data.get("email")
        if User.objects.filter(email=email).exists():
            raise forms.ValidationError("Este email já está cadastrado.")
        return email

    def clean_password(self):
        """Valida o comprimento minimo da senha (8 caracteres).

        Returns:
            str: Senha validada.

        Raises:
            ValidationError: Se a senha tiver menos de 8 caracteres.
        """
        password = self.cleaned_data.get("password")
        if len(password) < 8:
            raise forms.ValidationError("Senha deve ter pelo menos 8 caracteres")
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
        email: Campo de email (EmailField validacao nativa do Django).
        password: Campo de senha com widget PasswordInput.
    """

    email = forms.EmailField()
    password = forms.CharField(widget=forms.PasswordInput)

    class Meta:
        model = User
        fields = ["username", "email", "password"]

    #checa para ver se o domínio do email é válido, usando consulta DNS para verificar os registros MX do domínio.
    def is_valid_email(self):
        try:
            dns.resolver.resolve(self.cleaned_data.get("email").split("@")[1], 'MX')
            return True
        except dns.resolver.NXDOMAIN:
            raise forms.ValidationError("O domínio do email inválido.")
        except Exception:
            raise forms.ValidationError("Erro ao verificar o domínio do email,tente novamente.")
        
    #checa para ver se o email já existe no banco de dados, para evitar duplicidade de usuários.
    def clean_email(self):
        email = self.cleaned_data.get("email")
        if User.objects.filter(email=email).exists():
            raise forms.ValidationError("Este email já está cadastrado.")
        return email
    #checa para ver se a senha tem pelo menos 8 caracteres, para garantir uma senha mais segura.
    def clean_password(self):
        password = self.cleaned_data.get("password")
        if len(password) < 8:
            raise forms.ValidationError("Senha deve ter pelo menos 8 caracteres")
        return password
    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password"])
        if commit:
            user.save()
        return user

# define os campos a ser checados e esconde os caracteres da senha
class LoginForm(forms.Form):
    email = forms.EmailField()
    password = forms.CharField(widget=forms.PasswordInput)

    
