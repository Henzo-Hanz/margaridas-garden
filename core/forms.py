from django import forms
from .models import User
import dns.resolver





# form para cadastro de usuário, que define os campos que serão usados no cadastro
# e define regras para cada campo, como tamanho mínimo de senha e etc
# para evitar erros em login.

#somente é registrado no banco de dados, quando o backend django é chamado,
# em login social ele armazena de maneira diferente.
class UserForm(forms.ModelForm):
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

    
