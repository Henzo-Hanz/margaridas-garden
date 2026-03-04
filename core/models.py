from django.db import models


# Create your models here.
class User(models.Model):
    username = models.CharField(max_length=100)
    email = models.EmailField(unique=True)
    password = models.CharField(max_length=100)

    # Função que retona um campo como "nome da classe/campo" no admin, para que não apareça simplesmente "User object (1)"
    # boa prática para debug
    def __str__(self):
        return self.username
