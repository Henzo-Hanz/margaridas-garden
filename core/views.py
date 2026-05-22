# serve para renderizar os htmls
from django.shortcuts import render, redirect
# importa os models forms para usar nas views
from .forms import UserForm, LoginForm
# importa os models para usar nas views
from .models import User, Expense, Income, Credential
# importa do arquivo security.py as funções para trabalhar com criptografia de credemciais 
from .security import encrypt_password, decrypt_password
# importa funções do django para trabalhar com autenticação do próprio django
from django.contrib.auth import login as auth_login, logout as auth_logout
# serve para obrigar o login e para proteger rotas
from django.contrib.auth.decorators import login_required
# importa os respectivos responses necessários para as views, para renderiar hhtps e warnings e enviar jsons para as apis consumirem
from django.http import JsonResponse, HttpResponse
# importa para trabalhar com o token padrão do django
from django.views.decorators.csrf import csrf_exempt, ensure_csrf_cookie
# importa para pegar a data atual e usar em treasury
from datetime import datetime, timedelta
from django.utils import timezone
from django.middleware.csrf import get_token
# usado para trabalhar (obviamente) com json
import json
# usado para trabalhar com base64
import base64
# usado para trabalhar com requests,atualmente, é unicamente usado para revogar o token do github, para não persistir o login, possibilitando a escolha de dados e users com mais facilidade
import requests
# importa para trabalhar com o social auth do django e o seu model de user
from social_django.models import UserSocialAuth
# importa para trabalhar com as configurações do django, para poder pegar as chaves de api e etc antes de uma env
from django.conf import settings
# usado para herdar o formluário padrão de django contrib auth e ter um comportamento semelhante ao da rota em admin 
from django.contrib.auth.views import PasswordResetView
# pacotes para construir um admin site customizado
from django.contrib.admin import AdminSite
# honeypot para proteção de formulários públicos
from honeypot.decorators import check_honeypot
from django.core.exceptions import ValidationError
# importa validações customizadas
from .validators import (
    validate_service_name, 
    validate_username, 
    validate_notes_length, 
    validate_password_strength,
    validate_positive_value,
    validate_reasonable_financial_value,
    validate_expense_income_name
)
# --- IMPORTS DE SEGURANCA (SEC-001, SEC-002) ---
from .timing_utils import timing_safe_authenticate
from .ratelimiters import check_login_rate_limit, record_login_attempt

# --- IMPORTS DE SEGURANCA PARA APIs (SEC-003, SEC-004) ---
from .api_security import (
    api_csrf_or_token_auth,
    api_rate_limit,
    parse_json_body_safe,
)


# ==================== PAGE VIEWS ====================

# apenas serve para passar as cores das flores para o index.html
def index(request):
    context = {
        "flower_colors": ["pink", "purple", "rose", "yellow", "lavender", "peach"],
    }
    return render(request, "index.html", context)


# serve para fazer o login, pega os dados do form e verifica se o usuário existe e se a senha está correta,
# se estiver tudo certo, redireciona para o dashboard, se não, mostra um erro.

# somente valida desta maneira se usar o beckend django, se usar o social auth, ele valida no OAuth2 do serviço selecionado
# e não usa esse form, usa o form do social auth
@check_honeypot
def login(request):
    error = None
    if request.method == "POST":
        form = LoginForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data["email"]
            password = form.cleaned_data["password"]
            
            # SEC-002: Rate limiting
            is_allowed, rate_limit_msg = check_login_rate_limit(request)
            if not is_allowed:
                error = rate_limit_msg
            else:
                # SEC-001: Timing-safe authentication to prevent user enumeration
                user = timing_safe_authenticate(email, password)
                
                if user is not None:
                    # Autenticação bem-sucedida
                    record_login_attempt(request, success=True)
                    auth_login(request, user, backend='django.contrib.auth.backends.ModelBackend')
                    return redirect("/dashboard")
                else:
                    # Autenticação falhou (timing constante, não sabemos se é senha ou usuário)
                    record_login_attempt(request, success=False)
                    error = "Credenciais inválidas."
    else:
        form = LoginForm()
    return render(request, "login.html", {"error": error, "form": form})

# serve para cadastrar um novo usuário, 
# pega os dados do form e cria um novo usuário, se estiver tudo certo, 
# redireciona para o login, se não, mostra um erro
@check_honeypot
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

# rederiza a escolha dos serviços disponíveis para o usuário, rota protegida
# pois, se feito o uso por um anonymous_user, ele deve ser redirecionado para o login, pois não 
# terá como ter acesso à dados e a segurança de acesso à eles
@login_required(login_url="/login/")
@ensure_csrf_cookie
def dashboard(request):
    return render(
        request,
        "dashboard.html",
    )

# página do tesouro, e serviço de gerenciamento de finanças, rota protegida
@login_required(login_url="/login/")
@ensure_csrf_cookie
def treasury(request):
    return render(request, "treasury.html")

# página do jardim, e serviço de gerenciamento de senhas, rota protegida
@login_required(login_url="/login/")
@ensure_csrf_cookie
def garden(request):
    return render(request, "garden.html")


# função de logout, que serve para deslogar o usuário,tem um case específico para o github, para revogar o token de acesso
# e assim não persistir o login, possibilitando a escolha de dados e users com mais facilidade
def logout(request):

    '''revoke_github_token'''
    try:
        if is_social_logged(request.user, "github"):
            social = request.user.social_auth.get(provider="github")
            token = social.extra_data.get("access_token")

            if token:
                response = requests.delete(
                    f"https://api.github.com/applications/{settings.SOCIAL_AUTH_GITHUB_KEY}/grant",
                    auth=(settings.SOCIAL_AUTH_GITHUB_KEY, settings.SOCIAL_AUTH_GITHUB_SECRET),
                    json={"access_token": token},
                )

                # Se a revogação foi bem-sucedida, remove o token localmente
                if response.status_code == 204:
                    social.extra_data.pop("access_token", None)
                    social.save()
    except Exception as e:
        # Logar o erro em vez de apenas imprimir
        import logging
        logging.error(f"Erro ao revogar token do GitHub: {e}")

    finally:
        auth_logout(request)
        return redirect("index")


# ==================== HELPER ====================

def is_social_logged(user, provider):
    '''
    Verifica se o usuário está logado com uma conta social específica.
    '''
    return UserSocialAuth.objects.filter(user=user, provider=provider).exists()


def _login_required_api(view_func):
    """Decorator for API views that returns 401 JSON instead of redirect."""

    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse({"detail": "Autenticação necessária"}, status=401)
        return view_func(request, *args, **kwargs)

    return wrapper


# ==================== CSRF TOKEN ENDPOINT ====================

@ensure_csrf_cookie
def api_csrf_token(request):
    """GET /api/csrf - Retorna o CSRF token para o frontend.
    
    O frontend usa este endpoint para obter o X-CSRFToken
    antes de fazer requisições POST/PUT/DELETE às APIs.
    """
    token = get_token(request)
    return JsonResponse({"csrfToken": token})


# ==================== CREDENTIALS API (Garden) ====================


# api para listar as credenciais de cada usuário,não tem acesso a dados de outros usuários (e nem deve), rota protegida
@api_csrf_or_token_auth
@api_rate_limit(action='list_credentials')
def api_list_credentials(request):
    """GET /api/passwords - Lista todas as credenciais do usuário."""
    show_password = request.GET.get("show_password", "false").lower() == "true"
    creds = Credential.objects.filter(user=request.user)
    result = []
    for cred in creds:
        pwd = decrypt_password(cred.encrypted_password) if show_password else "••••••••"
        result.append(
            {
                "id": cred.id,
                "service_name": cred.service_name,
                "username": cred.username,
                "password": pwd,
                "notes": cred.notes,
                "created_at": cred.created_at.isoformat(),
            }
        )
    return JsonResponse(result, safe=False)


# api para criar uma credencial e associa-la ao usuário logado, rota protegida
@api_csrf_or_token_auth
@api_rate_limit(action='write_credential')
def api_create_credential(request):
    """POST /api/passwords - Cria nova credencial."""
    data = parse_json_body_safe(request)
    if not data:
        return JsonResponse({"detail": "Dados inválidos"}, status=400)

    service_name = data.get("service_name")
    password = data.get("password")
    username = data.get("username", "")
    notes = data.get("notes", "")

    # Validação de entrada
    if not service_name or not password:
        return JsonResponse(
            {"detail": "service_name e password são obrigatórios"}, status=400
        )

    try:
        validate_service_name(service_name)
        validate_username(username)
        validate_notes_length(notes, 200)  # Match template maxlength
        validate_password_strength(password)
    except ValidationError as e:
        return JsonResponse({"detail": str(e)}, status=400)

    cred = Credential.objects.create(
        user=request.user,
        service_name=service_name,
        username=username,
        encrypted_password=encrypt_password(password),
        notes=notes,
    )
    # Nao retornar a senha em texto plano por questoes de seguranca
    # Se necessario mostrar a senha uma vez, usar endpoint separado com token temporario
    # Nao retornar a senha em texto plano por questoes de seguranca
    # Se necessario mostrar a senha uma vez, usar endpoint separado com token temporario
    return JsonResponse(
        {
            "id": cred.id,
            "service_name": cred.service_name,
            "username": cred.username,
            "has_password": bool(cred.encrypted_password),
            "notes": cred.notes,
            "created_at": cred.created_at.isoformat(),
        }
    )


# api para obter uma credencial em texto plano, descriptografada,portanto
# deve-se garantir que o usuário é o dono da credencial, rota protegida.
@api_csrf_or_token_auth
@api_rate_limit(action='read_credential')
def api_get_credential(request, credential_id):
    """GET /api/passwords/<id> - Obtém uma credencial por ID (senha não retornada por padrão)."""
    try:
        cred = Credential.objects.get(id=credential_id, user=request.user)
    except Credential.DoesNotExist:
        return JsonResponse({"detail": "Credencial não encontrada"}, status=404)

    return JsonResponse(
        {
            "id": cred.id,
            "service_name": cred.service_name,
            "username": cred.username,
            "has_password": bool(cred.encrypted_password),
            "notes": cred.notes,
            "created_at": cred.created_at.isoformat(),
        }
    )


# api para atualizar uma credencial, rota protegida.
@api_csrf_or_token_auth
@api_rate_limit(action='write_credential')
def api_update_credential(request, credential_id):
    """PUT /api/passwords/<id> - Atualiza uma credencial."""
    data = parse_json_body_safe(request)
    if not data:
        return JsonResponse({"detail": "Dados inválidos"}, status=400)

    try:
        cred = Credential.objects.get(id=credential_id, user=request.user)
    except Credential.DoesNotExist:
        return JsonResponse({"detail": "Credencial não encontrada"}, status=404)

    # Validação de entrada
    if "service_name" in data and data["service_name"] is not None:
        try:
            validate_service_name(data["service_name"])
            cred.service_name = data["service_name"]
        except ValidationError as e:
            return JsonResponse({"detail": str(e)}, status=400)
    
    if "username" in data:
        try:
            validate_username(data["username"])
            cred.username = data["username"]
        except ValidationError as e:
            return JsonResponse({"detail": str(e)}, status=400)
            
    if "password" in data and data["password"] is not None:
        try:
            validate_password_strength(data["password"])
            cred.encrypted_password = encrypt_password(data["password"])
        except ValidationError as e:
            return JsonResponse({"detail": str(e)}, status=400)
    
    if "notes" in data:
        try:
            validate_notes_length(data["notes"], 200)  # Match template maxlength
            cred.notes = data["notes"]
        except ValidationError as e:
            return JsonResponse({"detail": str(e)}, status=400)

    cred.save()

    return JsonResponse(
        {
            "id": cred.id,
            "service_name": cred.service_name,
            "username": cred.username,
            "has_password": bool(cred.encrypted_password),
            "notes": cred.notes,
            "created_at": cred.created_at.isoformat(),
        }
    )


# api para revelar a senha de uma credencial de forma segura (requer PIN master - para futura implementação)
# Por agora, autenticação básica é suficiente, mas idealmente exigiria 2FA ou PIN master.
@api_csrf_or_token_auth
@api_rate_limit(action='reveal_credential')
def api_reveal_credential_password(request, credential_id):
    """GET /api/passwords/<id>/reveal - Retorna a senha em texto plano apenas se requisitado explicitamente."""
    try:
        cred = Credential.objects.get(id=credential_id, user=request.user)
    except Credential.DoesNotExist:
        return JsonResponse({"detail": "Credencial não encontrada"}, status=404)

    return JsonResponse(
        {
            "id": cred.id,
            "service_name": cred.service_name,
            "password": decrypt_password(cred.encrypted_password),
        }
    )


# api para deletar uma credencial, rota protegida.
@api_csrf_or_token_auth
@api_rate_limit(action='write_credential')
def api_delete_credential(request, credential_id):
    """DELETE /api/passwords/<id> - Remove uma credencial."""
    try:
        cred = Credential.objects.get(id=credential_id, user=request.user)
    except Credential.DoesNotExist:
        return JsonResponse({"detail": "Credencial não encontrada"}, status=404)

    cred.delete()
    return JsonResponse({}, status=204)


# router para /api/passwords e /api/passwords/<id>,é o que possibilita o CRUD completo das credenciais, rota protegida.
@api_csrf_or_token_auth
@api_rate_limit(action='credentials')
def api_credentials_router(request, credential_id=None):
    """Router para /api/passwords e /api/passwords/<id>."""
    if credential_id is None:
        # /api/passwords
        if request.method == "GET":
            return api_list_credentials(request)
        elif request.method == "POST":
            return api_create_credential(request)
        else:
            return JsonResponse({"detail": "Método não permitido"}, status=405)
    else:
        # /api/passwords/<id>
        if request.method == "GET":
            return api_get_credential(request, credential_id)
        elif request.method == "PUT":
            return api_update_credential(request, credential_id)
        elif request.method == "DELETE":
            return api_delete_credential(request, credential_id)
        else:
            return JsonResponse({"detail": "Método não permitido"}, status=405)


# ==================== TREASURY - EXPENSES API ====================


@api_csrf_or_token_auth
@api_rate_limit(action='list_expenses')
def api_list_expenses(request):
    """GET /api/treasury/expenses - Lista todas as despesas do usuário."""
    expenses = Expense.objects.filter(user=request.user)
    result = []
    for exp in expenses:
        result.append(
            {
                "id": exp.id,
                "name": exp.name,
                "value": exp.value,
                "date": exp.date.isoformat(),
                "method": exp.method,
                "notes": exp.notes,
                "created_at": exp.created_at.isoformat(),
            }
        )
    return JsonResponse(result, safe=False)


@api_csrf_or_token_auth
@api_rate_limit(action='write_expense')
def api_create_expense(request):
    """POST /api/treasury/expenses - Cria uma nova despesa."""
    data = parse_json_body_safe(request)
    if not data:
        return JsonResponse({"detail": "Dados inválidos"}, status=400)

    name = data.get("name")
    value = data.get("value")
    notes = data.get("notes", "")
    method = data.get("method", "credit")
    
    # Parse date
    date = timezone.now()
    if data.get("date"):
        try:
            date = datetime.fromisoformat(data["date"].replace("Z", "+00:00"))
        except (ValueError, AttributeError):
            return JsonResponse({"detail": "Formato de data inválido. Use ISO 8601."}, status=400)

    # Validação de entrada
    try:
        validate_expense_income_name(name)
        validate_positive_value(value)
        validate_notes_length(notes, 350)  # Match template maxlength for expenses
        # Validate method is in choices
        if method not in dict(Expense.METHOD_CHOICES):
            raise ValidationError('Método de pagamento inválido.')
    except ValidationError as e:
        return JsonResponse({"detail": str(e)}, status=400)

    expense = Expense.objects.create(
        user=request.user,
        name=name,
        value=value,
        date=date,
        method=method,
        notes=notes,
    )
    return JsonResponse(
        {
            "id": expense.id,
            "name": expense.name,
            "value": expense.value,
            "date": expense.date.isoformat(),
            "method": expense.method,
            "notes": expense.notes,
            "created_at": expense.created_at.isoformat(),
        },
        status=201,
    )


@api_csrf_or_token_auth
@api_rate_limit(action='write_expense')
def api_update_expense(request, expense_id):
    """PUT /api/treasury/expenses/<id> - Atualiza uma despesa."""
    data = parse_json_body_safe(request)
    if not data:
        return JsonResponse({"detail": "Dados inválidos"}, status=400)

    try:
        expense = Expense.objects.get(id=expense_id, user=request.user)
    except Expense.DoesNotExist:
        return JsonResponse({"detail": "Despesa não encontrada"}, status=404)

    # Validação de entrada
    if "name" in data and data["name"] is not None:
        try:
            validate_expense_income_name(data["name"])
            expense.name = data["name"]
        except ValidationError as e:
            return JsonResponse({"detail": str(e)}, status=400)
    
    if "value" in data and data["value"] is not None:
        try:
            value = float(data["value"])
            validate_positive_value(value)
            expense.value = value
        except (ValueError, ValidationError) as e:
            return JsonResponse({"detail": str(e)}, status=400)
    
    if "date" in data and data["date"] is not None:
        try:
            date = datetime.fromisoformat(data["date"].replace("Z", "+00:00"))
            expense.date = date
        except (ValueError, AttributeError) as e:
            return JsonResponse({"detail": str(e)}, status=400)
    
    if "method" in data and data["method"] is not None:
        try:
            if data["method"] not in dict(Expense.METHOD_CHOICES):
                raise ValidationError('Método de pagamento inválido.')
            expense.method = data["method"]
        except ValidationError as e:
            return JsonResponse({"detail": str(e)}, status=400)
    
    if "notes" in data:
        try:
            validate_notes_length(data["notes"], 350)  # Match template maxlength for expenses
            expense.notes = data["notes"]
        except ValidationError as e:
            return JsonResponse({"detail": str(e)}, status=400)

    expense.save()

    return JsonResponse(
        {
            "id": expense.id,
            "name": expense.name,
            "value": expense.value,
            "date": expense.date.isoformat(),
            "method": expense.method,
            "notes": expense.notes,
            "created_at": expense.created_at.isoformat(),
        }
    )


@api_csrf_or_token_auth
@api_rate_limit(action='write_expense')
def api_delete_expense(request, expense_id):
    """DELETE /api/treasury/expenses/<id> - Deleta uma despesa."""
    try:
        expense = Expense.objects.get(id=expense_id, user=request.user)
    except Expense.DoesNotExist:
        return JsonResponse({"detail": "Despesa não encontrada"}, status=404)

    expense.delete()
    return JsonResponse({"message": "Despesa deletada com sucesso"})


@api_csrf_or_token_auth
@api_rate_limit(action='expenses')
def api_expenses_router(request, expense_id=None):
    """Router para /api/treasury/expenses e /api/treasury/expenses/<id>."""
    if expense_id is None:
        if request.method == "GET":
            return api_list_expenses(request)
        elif request.method == "POST":
            return api_create_expense(request)
        else:
            return JsonResponse({"detail": "Método não permitido"}, status=405)
    else:
        if request.method == "GET":
            return api_list_expenses(
                request
            )  # Redireciona para lista (não usado pelo frontend)
        elif request.method == "PUT":
            return api_update_expense(request, expense_id)
        elif request.method == "DELETE":
            return api_delete_expense(request, expense_id)
        else:
            return JsonResponse({"detail": "Método não permitido"}, status=405)


# ==================== TREASURY - INCOMES API ====================


@api_csrf_or_token_auth
@api_rate_limit(action='list_incomes')
def api_list_incomes(request):
    """GET /api/treasury/incomes - Lista todas as receitas do usuário."""
    incomes = Income.objects.filter(user=request.user)
    result = []
    for inc in incomes:
        result.append(
            {
                "id": inc.id,
                "name": inc.name,
                "value": inc.value,
                "date": inc.date.isoformat(),
                "notes": inc.notes,
                "created_at": inc.created_at.isoformat(),
            }
        )
    return JsonResponse(result, safe=False)


@api_csrf_or_token_auth
@api_rate_limit(action='write_income')
def api_create_income(request):
    """POST /api/treasury/incomes - Cria uma nova receita."""
    data = parse_json_body_safe(request)
    if not data:
        return JsonResponse({"detail": "Dados inválidos"}, status=400)

    name = data.get("name")
    value = data.get("value")
    notes = data.get("notes", "")
    
    # Parse date
    date = timezone.now()
    if data.get("date"):
        try:
            date = datetime.fromisoformat(data["date"].replace("Z", "+00:00"))
        except (ValueError, AttributeError):
            return JsonResponse({"detail": "Formato de data inválido. Use ISO 8601."}, status=400)

    # Validação de entrada
    try:
        validate_expense_income_name(name)
        validate_positive_value(value)
        validate_notes_length(notes, 200)  # Match template maxlength for incomes (no maxlength in template, using credential standard)
    except ValidationError as e:
        return JsonResponse({"detail": str(e)}, status=400)

    income = Income.objects.create(
        user=request.user,
        name=name,
        value=value,
        date=date,
        notes=notes,
    )
    return JsonResponse(
        {
            "id": income.id,
            "name": income.name,
            "value": income.value,
            "date": income.date.isoformat(),
            "notes": income.notes,
            "created_at": income.created_at.isoformat(),
        },
        status=201,
    )


@api_csrf_or_token_auth
@api_rate_limit(action='write_income')
def api_update_income(request, income_id):
    """PUT /api/treasury/incomes/<id> - Atualiza uma receita."""
    data = parse_json_body_safe(request)
    if not data:
        return JsonResponse({"detail": "Dados inválidos"}, status=400)

    try:
        income = Income.objects.get(id=income_id, user=request.user)
    except Income.DoesNotExist:
        return JsonResponse({"detail": "Receita não encontrada"}, status=404)

    # Validação de entrada
    if "name" in data and data["name"] is not None:
        try:
            validate_expense_income_name(data["name"])
            income.name = data["name"]
        except ValidationError as e:
            return JsonResponse({"detail": str(e)}, status=400)
    
    if "value" in data and data["value"] is not None:
        try:
            value = float(data["value"])
            validate_positive_value(value)
            income.value = value
        except (ValueError, ValidationError) as e:
            return JsonResponse({"detail": str(e)}, status=400)
    
    if "date" in data and data["date"] is not None:
        try:
            date = datetime.fromisoformat(data["date"].replace("Z", "+00:00"))
            income.date = date
        except (ValueError, AttributeError) as e:
            return JsonResponse({"detail": str(e)}, status=400)
    
    if "notes" in data:
        try:
            validate_notes_length(data["notes"], 200)  # Match template maxlength for incomes
            income.notes = data["notes"]
        except ValidationError as e:
            return JsonResponse({"detail": str(e)}, status=400)

    income.save()

    return JsonResponse(
        {
            "id": income.id,
            "name": income.name,
            "value": income.value,
            "date": income.date.isoformat(),
            "notes": income.notes,
            "created_at": income.created_at.isoformat(),
        }
    )


@api_csrf_or_token_auth
@api_rate_limit(action='write_income')
def api_delete_income(request, income_id):
    """DELETE /api/treasury/incomes/<id> - Deleta uma receita."""
    try:
        income = Income.objects.get(id=income_id, user=request.user)
    except Income.DoesNotExist:
        return JsonResponse({"detail": "Receita não encontrada"}, status=404)

    income.delete()
    return JsonResponse({"message": "Receita deletada com sucesso"})


@api_csrf_or_token_auth
@api_rate_limit(action='incomes')
def api_incomes_router(request, income_id=None):
    """Router para /api/treasury/incomes e /api/treasury/incomes/<id>."""
    if income_id is None:
        if request.method == "GET":
            return api_list_incomes(request)
        elif request.method == "POST":
            return api_create_income(request)
        else:
            return JsonResponse({"detail": "Método não permitido"}, status=405)
    else:
        if request.method == "GET":
            return api_list_incomes(request)
        elif request.method == "PUT":
            return api_update_income(request, income_id)
        elif request.method == "DELETE":
            return api_delete_income(request, income_id)
        else:
            return JsonResponse({"detail": "Método não permitido"}, status=405)


# ==================== HELPERS DE PERIODO ====================

def _get_period_days(period: str) -> int:
    _map = {
        "1m": 30,
        "3m": 90,
        "6m": 180,
        "12m": 365,
    }
    return _map.get(period, 180)


def _get_period_months(period: str) -> int:
    _map = {
        "1m": 1,
        "3m": 3,
        "6m": 6,
        "12m": 12,
    }
    return _map.get(period, 6)


# ==================== TREASURY - ANALYTICS API ====================


@api_csrf_or_token_auth
@api_rate_limit(action='analytics')
def api_analytics_summary(request):
    """GET /api/treasury/analytics/summary?period= - Resumo financeiro."""
    period = request.GET.get("period", "6m")
    period_days = _get_period_days(period)
    now = timezone.now()
    period_ago = now - timedelta(days=period_days)

    expenses = Expense.objects.filter(user=request.user, date__gte=period_ago)
    incomes = Income.objects.filter(user=request.user, date__gte=period_ago)

    expenses_total = sum(e.value for e in expenses)
    incomes_total = sum(i.value for i in incomes)

    return JsonResponse(
        {
            "period": period,
            "expenses_total": expenses_total,
            "incomes_total": incomes_total,
            "balance": incomes_total - expenses_total,
        }
    )


@api_csrf_or_token_auth
@api_rate_limit(action='analytics')
def api_analytics_by_method(request):
    """GET /api/treasury/analytics/by-method?period= - Despesas por método de pagamento."""
    period = request.GET.get("period", "6m")
    period_days = _get_period_days(period)
    now = timezone.now()
    period_ago = now - timedelta(days=period_days)

    expenses = Expense.objects.filter(user=request.user, date__gte=period_ago)

    by_method = {}
    for expense in expenses:
        method = expense.method
        if method not in by_method:
            by_method[method] = 0
        by_method[method] += expense.value

    return JsonResponse(by_method)


@api_csrf_or_token_auth
@api_rate_limit(action='analytics')
def api_analytics_monthly(request):
    """GET /api/treasury/analytics/monthly?period= - Análise mensal."""
    period = request.GET.get("period", "12m")
    period_months = _get_period_months(period)
    now = timezone.now()
    period_ago = now - timedelta(days=30 * period_months)

    expenses = Expense.objects.filter(user=request.user, date__gte=period_ago)
    incomes = Income.objects.filter(user=request.user, date__gte=period_ago)

    # Inicializar últimos N meses
    monthly = {}
    for i in range(period_months):
        date = now - timedelta(days=30 * i)
        month_key = date.strftime("%Y-%m")
        if month_key not in monthly:
            monthly[month_key] = {"expenses": 0, "incomes": 0, "balance": 0}

    # Agregar despesas
    for expense in expenses:
        month_key = expense.date.strftime("%Y-%m")
        if month_key in monthly:
            monthly[month_key]["expenses"] += expense.value

    # Agregar receitas
    for income in incomes:
        month_key = income.date.strftime("%Y-%m")
        if month_key in monthly:
            monthly[month_key]["incomes"] += income.value

    # Calcular balance
    for month in monthly:
        monthly[month]["balance"] = (
            monthly[month]["incomes"] - monthly[month]["expenses"]
        )

    # Ordenar dados
    sorted_monthly = dict(sorted(monthly.items()))
    return JsonResponse(sorted_monthly)

@api_csrf_or_token_auth
@api_rate_limit(action='analytics_download')
def api_analytics_download(request):
    """POST /api/treasury/analytics/download - Recebe base64 da imagem e retorna como download."""
    if request.method != "POST":
        return JsonResponse({"detail": "Método não permitido"}, status=405)

    data = parse_json_body_safe(request)
    if not data or not data.get("image"):
        return JsonResponse({"detail": "Campo 'image' com base64 é obrigatório"}, status=400)

    base64_img = data["image"]

    # Remove o prefixo data URI (ex: "data:image/jpeg;base64,") se presente
    if "," in base64_img:
        base64_img = base64_img.split(",", 1)[1]

    # Adiciona padding caso esteja faltando
    missing_padding = len(base64_img) % 4
    if missing_padding:
        base64_img += "=" * (4 - missing_padding)

    try:
        image_bytes = base64.b64decode(base64_img)
    except Exception:
        return JsonResponse({"detail": "Base64 inválido"}, status=400)

    # SEC-005: Mitigação de Image Bomb
    # Limite de 2MB
    max_size = 2 * 1024 * 1024
    if len(image_bytes) > max_size:
        return JsonResponse({"detail": "Imagem muito grande. Limite: 2MB."}, status=413)

    # Validação de magic bytes (PNG ou JPEG)
    # PNG: 89 50 4E 47 | JPEG: FF D8 FF
    is_png = image_bytes.startswith(b"\x89\x50\x4e\x47")
    is_jpeg = image_bytes.startswith(b"\xff\xd8\xff")
    if not (is_png or is_jpeg):
        return JsonResponse({"detail": "Formato de imagem inválido. Apenas PNG e JPEG são permitidos."}, status=400)

    now = timezone.now()
    filename = f'grafico_{now.strftime("%Y-%m-%d_%H-%M-%S")}.png'

    response = HttpResponse(image_bytes, content_type="image/png")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response
    
    
@api_csrf_or_token_auth
@api_rate_limit(action='analytics')
def api_analytics_patrimony(request):
    """GET /api/treasury/analytics/patrimony - Sempre retorna 12 meses a partir do mês atual."""
    from dateutil.relativedelta import relativedelta

    now = timezone.now()
    current_month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    # Buscar todos os dados do usuário (sem filtro de período)
    all_expenses = Expense.objects.filter(user=request.user)
    all_incomes = Income.objects.filter(user=request.user)

    # Calcular médias mensais globais para projeção
    # Usar últimos 6 meses de dados reais para média
    six_months_ago = current_month_start - relativedelta(months=6)
    recent_expenses = all_expenses.filter(date__gte=six_months_ago)
    recent_incomes = all_incomes.filter(date__gte=six_months_ago)

    total_recent_expenses = sum(e.value for e in recent_expenses)
    total_recent_incomes = sum(i.value for i in recent_incomes)

    avg_monthly_expenses = total_recent_expenses / 6
    avg_monthly_incomes = total_recent_incomes / 6
    monthly_net_balance = avg_monthly_incomes - avg_monthly_expenses

    # Gerar 12 meses a partir do mês atual
    months_data = {}
    accumulated_balance = 0

    for i in range(12):
        target_date = current_month_start + relativedelta(months=i)
        month_key = target_date.strftime("%Y-%m")

        # Verificar se o mês é passado/atual (tem dados reais) ou futuro (projeção)
        is_current_or_past = target_date <= now

        if is_current_or_past:
            # Dados reais
            month_start = target_date
            month_end = target_date + relativedelta(months=1)

            month_expenses = sum(
                e.value for e in all_expenses.filter(date__gte=month_start, date__lt=month_end)
            )
            month_incomes = sum(
                i.value for i in all_incomes.filter(date__gte=month_start, date__lt=month_end)
            )
            month_balance = month_incomes - month_expenses
            accumulated_balance += month_balance

            months_data[month_key] = {
                "expenses": month_expenses,
                "incomes": month_incomes,
                "balance": month_balance,
                "accumulated_balance": accumulated_balance,
                "is_projection": False,
            }
        else:
            # Projeção futura baseada nas médias
            accumulated_balance += monthly_net_balance

            months_data[month_key] = {
                "expenses": round(avg_monthly_expenses, 2),
                "incomes": round(avg_monthly_incomes, 2),
                "balance": round(monthly_net_balance, 2),
                "accumulated_balance": round(accumulated_balance, 2),
                "is_projection": True,
            }

    return JsonResponse({
        "months": months_data,
        "statistics": {
            "avg_monthly_expenses": round(avg_monthly_expenses, 2),
            "avg_monthly_incomes": round(avg_monthly_incomes, 2),
            "monthly_net_balance": round(monthly_net_balance, 2),
            "current_accumulated_balance": round(accumulated_balance, 2),
            "will_be_positive": monthly_net_balance > 0,
            "note": "Projeção baseada na média dos últimos 6 meses"
        }
    })
    

#cria uma view customizada para o reset de senha, herdando do PasswordResetView do django,
# para ter um comportamento semelhante ao da rota em admin, 
# e adiciona uma validação para verificar se o email existe e está ativo antes de enviar o email de reset.
@check_honeypot
class CustomPasswordResetView(PasswordResetView):
    template_name = 'EmailReset.html'

    def form_valid(self, form):
        email = form.cleaned_data.get("email")

        if not User.objects.filter(email=email, is_active=True).exists():
            form.add_error("email", "Nenhuma conta cadastrada com este e-mail.")
            return self.form_invalid(form)

        return super().form_valid(form)


@check_honeypot
class email_existence_assert(PasswordResetView):
    """POST /password_reset/ - Verifica se email existe para reset de senha."""
    template_name = 'EmailReset.html'
    def form_valid(self, form):
        email = form.cleaned_data.get("email")

        if not User.objects.filter(email=email, is_active=True).exists():
            form.add_error("email", "Nenhuma conta cadastrada com este e-mail.")
            return self.form_invalid(form)

        return super().form_valid(form)


# instancia o site customizado sem proteção honeypot
# O admin é protegido por autenticação e CSRF do Django
# Honeypot é mais apropriado para formulários públicos
admin_site = AdminSite(name='honeypoted_admin')
    
def handler404(request, exception):
    return render(request, "404.html", status=404)

def handler500(request):
    return render(request, "500.html", status=500)

def handler403(request, exception):
    return render(request, "403.html", status=403)