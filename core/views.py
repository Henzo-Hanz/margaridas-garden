from django.shortcuts import render, redirect
from .forms import UserForm, LoginForm
from .models import User

# Create your views here.


def index(request):
    context = {
        "user_name": "Henzo",
        "flower_colors": ["pink", "purple", "rose", "yellow", "lavender", "peach"],
    }
    return render(request, "index.html", context)


def login(request):
    error = None
    if request.method == "POST":
        form = LoginForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data["email"]
            password = form.cleaned_data["password"]
            try:
                user = User.objects.get(email=email)
                if user.password == password:
                    return redirect("/dashboard")
                else:
                    error = "Senha incorreta."
            except User.DoesNotExist:
                error = "Nenhuma conta encontrada com este email."
    else:
        form = LoginForm()
    return render(request, "login.html", {"error": error, "form": form})


def cadastro(request):
    if request.method == "POST":
        form = UserForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect("/login/")
        # Form com erros — re-renderiza com os erros
        return render(request, "cadastro.html", {"form": form})
    else:
        form = UserForm()
    return render(request, "cadastro.html", {"form": form})


def dashboard(request):
    return render(request, "dashboard.html")

def treasury(request):
    return render(request, "treasury.html")

def garden(request):
    return render(request, "garden.html")