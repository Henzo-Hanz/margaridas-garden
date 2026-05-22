from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone


# Create your models here.

# model de usuário, que herda do AbstractUser do django, para adicionar campos personalizados
class User(AbstractUser):
    email = models.EmailField(unique=True)
    password = models.CharField(max_length=128)
    def __str__(self):
        return self.username

# model de despesas, que serão relacionadas ao usuário logado
# define como irá guardar cada expense e quais as opções de método de pagamento, impossibilitando 
# o uso de outros métodos, que não estejam definidos no METHOD_CHOICES, ou seja inválidos
class Expense(models.Model):
    METHOD_CHOICES = [
        ("credit", "Crédito"),
        ("cash", "Dinheiro"),
        ("transfer", "Transferência"),
        ("debit", "Débito"),
        ("pix", "Pix"),
        ("bill", "Boleto"),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="expenses")
    name = models.CharField(max_length=200)
    value = models.FloatField()
    date = models.DateTimeField(default=timezone.now)
    method = models.CharField(max_length=20, choices=METHOD_CHOICES, default="cash")
    notes = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    # define a ordem de exibição das despesas, do mais recente para o mais antigo
    class Meta:
        ordering = ["-date"]

    def __str__(self):
        return f"{self.name} - R${self.value}"


# model de receitas, que serão relacionadas ao usuário logado
# define como irá guardar cada income e quais as opções de método de pagamento, impossibilitando 
# o uso de outros métodos, que não estejam definidos no METHOD_CHOICES, ou seja inválidos
class Income(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="incomes")
    name = models.CharField(max_length=200)
    value = models.FloatField()
    date = models.DateTimeField(default=timezone.now)
    notes = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    # define a ordem de exibição das receitas, do mais recente para o mais antigo
    class Meta:
        ordering = ["-date"]
    
    def __str__(self):
        return f"{self.name} - R${self.value}"


# model de credenciais, que serão relacionadas ao usuário logado
# define como irá guardar cada credential,e ja retorna criptografado,mas a senha em si, só é descriptografada quando chamada
# porém a segurança pode ser melhorada
class Credential(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="credentials")
    service_name = models.CharField(max_length=200)
    username = models.CharField(max_length=200, blank=True, null=True)
    encrypted_password = models.TextField()
    notes = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.service_name} ({self.username})"

# class responsável por guardar o status de deploy do provedor, pois, sem essa info
# alguns provedores serverless podem fazer o envio de init admin a cada requisição 

class SiteConfig(models.Model):
    chave = models.CharField(max_length=100, unique=True)
    valor = models.TextField()

    class Meta:
        verbose_name = "Configuração do Site"

    def __str__(self):
        return f"{self.chave}: {self.valor}"