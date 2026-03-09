from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone


# Create your models here.
class User(AbstractUser):
    
    def __str__(self):
        return self.username
    




# class Expense(models.Model):
#     METHOD_CHOICES = [
#         ("card", "Cartão"),
#         ("cash", "Dinheiro"),
#         ("transfer", "Transferência"),
#         ("debit", "Débito"),
#         ("pix", "Pix"),
#         ("bill", "Boleto"),
#     ]

#     name = models.CharField(max_length=200)
#     value = models.FloatField()
#     date = models.DateTimeField(default=timezone.now)
#     method = models.CharField(max_length=20, choices=METHOD_CHOICES, default="card")
#     notes = models.TextField(blank=True, null=True)
#     created_at = models.DateTimeField(auto_now_add=True)

#     class Meta:
#         ordering = ["-date"]

#     def __str__(self):
#         return f"{self.name} - R${self.value}"


# class Income(models.Model):
#     name = models.CharField(max_length=200)
#     value = models.FloatField()
#     date = models.DateTimeField(default=timezone.now)
#     notes = models.TextField(blank=True, null=True)
#     created_at = models.DateTimeField(auto_now_add=True)

#     class Meta:
#         ordering = ["-date"]

#     def __str__(self):
#         return f"{self.name} - R${self.value}"
