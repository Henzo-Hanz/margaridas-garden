from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone


# Create your models here.
class User(AbstractUser):
    email = models.EmailField(unique=True)
    password = models.CharField(max_length=128)
    def __str__(self):
        return self.username


class Expense(models.Model):
    METHOD_CHOICES = [
        ("card", "Cartão"),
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
    method = models.CharField(max_length=20, choices=METHOD_CHOICES, default="card")
    notes = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date"]

    def __str__(self):
        return f"{self.name} - R${self.value}"


class Income(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="incomes")
    name = models.CharField(max_length=200)
    value = models.FloatField()
    date = models.DateTimeField(default=timezone.now)
    notes = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date"]

    def __str__(self):
        return f"{self.name} - R${self.value}"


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
