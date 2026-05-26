"""
Views do Margarida's Garden.

Gerencia todas as rotas HTTP e endpoints JSON da aplicacao:

Page Views
    - index, login, cadastro, dashboard, treasury, garden, logout
    - Autenticacao: Django backend (formulario) ou OAuth2 (social-auth)

Credential API (Garden)
    - CRUD completo: list, create, get, update, delete, reveal
    - Dados criptografados via Fernet (symmetric encryption)
    - Roteamento unificado via api_credentials_router

Treasury API (Financas)
    - CRUD de despesas (Expenses) e receitas (Incomes)
    - Analytics: sumario, por metodo, mensal, download CSV, projecao patrimonial
    - Projecao baseada na media movel dos ultimos 6 meses

Password Reset
    - Views customizadas herdando PasswordResetView do Django
    - Validacao de existencia de email antes do envio

Seguranca
    - Rotas de pagina: @login_required + @ensure_csrf_cookie
    - Rotas de API:  @api_csrf_or_token_auth + @api_rate_limit
    - Login: timing-safe authentication (SEC-001) + rate limiting (SEC-002)
    - Logout: revogacao de token OAuth2 do GitHub
    - Validacao de entrada em todas as operacoes de escrita
"""

from django.shortcuts import render, redirect
from .forms import UserForm, LoginForm
from .models import User, Expense, Income, Credential
from .security import encrypt_password, decrypt_password
from django.contrib.auth import login as auth_login, logout as auth_logout
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt, ensure_csrf_cookie
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
from django.utils import timezone
from django.middleware.csrf import get_token
import json
import base64
import requests
from social_django.models import UserSocialAuth
from django.conf import settings
from django.contrib.auth.views import PasswordResetView
from django.contrib.admin import AdminSite
from honeypot.decorators import check_honeypot
from django.core.exceptions import ValidationError
from .validators import (
    validate_service_name, 
    validate_username, 
    validate_notes_length, 
    validate_password_strength,
    validate_positive_value,
    validate_reasonable_financial_value,
    validate_expense_income_name
)
from .timing_utils import timing_safe_authenticate
from .ratelimiters import check_login_rate_limit, record_login_attempt
from .api_security import (
    api_csrf_or_token_auth,
    api_rate_limit,
    parse_json_body_safe,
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

def index(request):
    """Pagina inicial (landing page) do Margarida's Garden.

    Renderiza a pagina com animacoes de nuvens, flores e saudacao
    ao usuario (autenticado ou nao).

    Args:
        request: HttpRequest do Django.

    Returns:
        HttpResponse renderizado com index.html.
    """
    context = {
        "flower_colors": ["pink", "purple", "rose", "yellow", "lavender", "peach"],
    }
    return render(request, "index.html", context)


@check_honeypot
def login(request):
    """Autentica o usuario via formulario (Django backend).

    Fluxo de seguranca (em ordem):
        1. Honeypot (bot detection) - via @check_honeypot
        2. Rate limiting (SEC-002) - max 5 tentativas / 15min por IP
        3. Timing-safe authentication (SEC-001) - previne enumeracao de usuarios

    O login via OAuth2 (Google, GitHub, Steam, Discord) e tratado pelo
    pipeline do social-auth e nao passa por esta view.

    Args:
        request: HttpRequest com metodo POST contendo 'email' e 'password'.

    Returns:
        HttpResponseRedirect para '/dashboard' em caso de sucesso,
        ou renderizacao de 'login.html' com mensagem de erro.

    Note:
        Nenhuma excecao e levantada intencionalmente. Erros sao retornados
        como mensagens no template para evitar vazamento de informacao.
    """
    error = None
    if request.method == "POST":
        form = LoginForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data["email"]
            password = form.cleaned_data["password"]
            is_allowed, rate_limit_msg = check_login_rate_limit(request)
            if not is_allowed:
                error = rate_limit_msg
            else:
                user = timing_safe_authenticate(email, password)
                if user is not None:
                    record_login_attempt(request, success=True)
                    auth_login(request, user, backend='django.contrib.auth.backends.ModelBackend')
                    return redirect("/dashboard")
                else:
                    record_login_attempt(request, success=False)
                    error = "Credenciais inválidas."
    else:
        form = LoginForm()
    return render(request, "login.html", {"error": error, "form": form})


@check_honeypot
def cadastro(request):
    """Registra um novo usuario no sistema.

    Valida os dados via UserForm, incluindo verificacao de:
        - Unicidade de email
        - Comprimento minimo de senha (8 caracteres)
        - (Opcional) Validacao DNS do dominio do email

    Args:
        request: HttpRequest com metodo POST contendo
                 'username', 'email' e 'password'.

    Returns:
        HttpResponseRedirect para '/login/' em caso de sucesso,
        ou renderizacao de 'cadastro.html' com erros de validacao.
    """
    if request.method == "POST":
        form = UserForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect("/login/")
        return render(request, "cadastro.html", {"form": form})
    else:
        form = UserForm()
    return render(request, "cadastro.html", {"form": form})


@login_required(login_url="/login/")
@ensure_csrf_cookie
def dashboard(request):
    """Painel principal apos login, com acesso aos servicos disponiveis.

    Rota protegida: redireciona para /login/ se nao autenticado.

    Args:
        request: HttpRequest do Django (requer usuario autenticado).

    Returns:
        HttpResponse renderizado com dashboard.html.
    """
    return render(request, "dashboard.html")


@login_required(login_url="/login/")
@ensure_csrf_cookie
def treasury(request):
    """Pagina de gerenciamento financeiro (Tesouro).

    Rota protegida. Oferece CRUD de despesas e receitas,
    alem de graficos e analises financeiras.

    Args:
        request: HttpRequest do Django (requer usuario autenticado).

    Returns:
        HttpResponse renderizado com treasury.html.
    """
    return render(request, "treasury.html")


@login_required(login_url="/login/")
@ensure_csrf_cookie
def garden(request):
    """Pagina de gerenciamento de senhas (Jardim).

    Rota protegida. Oferece CRUD de credenciais com
    criptografia Fernet e revelacao sob demanda.

    Args:
        request: HttpRequest do Django (requer usuario autenticado).

    Returns:
        HttpResponse renderizado com garden.html.
    """
    return render(request, "garden.html")


def logout(request):
    """Desconecta o usuario e revoga token OAuth2 do GitHub.

    Caso o usuario tenha feito login via GitHub, revoga o access_token
    na API do GitHub para forcar nova autorizacao no proximo login.

    Args:
        request: HttpRequest do Django.

    Returns:
        HttpResponseRedirect para a pagina inicial ('index').
    """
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
    """Verifica se o usuario esta logado com uma conta social especifica.

    Args:
        user: Instancia do modelo User.
        provider: Nome do provedor OAuth2 (ex: 'github', 'google').

    Returns:
        bool: True se o usuario possui vinculacao com o provedor.
    """
    return UserSocialAuth.objects.filter(user=user, provider=provider).exists()


def _login_required_api(view_func):
    """Decorator para views de API que retorna 401 JSON em vez de redirect.

    Diferente do @login_required do Django (que redireciona para pagina
    de login), este decorator retorna uma resposta JSON 401 para que
    o frontend possa tratar adequadamente.

    Args:
        view_func: Funcao view a ser decorada.

    Returns:
        function: Wrapper que verifica autenticacao e retorna 401 JSON
                  se o usuario nao estiver autenticado.
    """
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse({"detail": "Autenticação necessária"}, status=401)
        return view_func(request, *args, **kwargs)
    return wrapper


# ==================== CSRF TOKEN ENDPOINT ====================

@ensure_csrf_cookie
def api_csrf_token(request):
    """Retorna o token CSRF para o frontend.

    O frontend consome este endpoint (GET /api/csrf) para obter
    o X-CSRFToken antes de fazer requisicoes POST/PUT/DELETE
    as APIs protegidas.

    Args:
        request: HttpRequest do Django.

    Returns:
        JsonResponse contendo {"csrfToken": "..."}.
    """
    token = get_token(request)
    return JsonResponse({"csrfToken": token})


# ==================== CREDENTIALS API (Garden) ====================


@api_csrf_or_token_auth
@api_rate_limit(action='list_credentials')
def api_list_credentials(request):
    """Lista todas as credenciais do usuario autenticado.

    Isolation: Filtra por request.user, garantindo que cada usuario
    veja apenas suas proprias credenciais.

    Args:
        request: HttpRequest do Django (requer autenticacao).

    Query Params:
        show_password (str): Se "true", inclui a senha descriptografada.
                             Padrao: "false".

    Returns:
        JsonResponse: Lista de objetos contendo id, service_name, username,
                      password (oculta ou revelada), notes e created_at.
    """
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


@api_csrf_or_token_auth
@api_rate_limit(action='write_credential')
def api_create_credential(request):
    """Cria uma nova credencial (senha) para o usuario autenticado.

    A senha e criptografada via Fernet antes do armazenamento.
    O campo 'password' nunca e retornado na resposta por seguranca.

    Args:
        request: HttpRequest com corpo JSON contendo:
            - service_name (str, obrigatorio): Nome do servico.
            - password (str, obrigatorio): Senha em texto plano.
            - username (str, opcional): Nome de usuario no servico.
            - notes (str, opcional): Observacoes.

    Returns:
        JsonResponse: 201 com dados da credencial (sem a senha),
                      ou 400 se dados invalidos.

    Raises:
        ValidationError: Se service_name, password ou notes nao passarem
                        nas validacoes customizadas.
    """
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


@api_csrf_or_token_auth
@api_rate_limit(action='read_credential')
def api_get_credential(request, credential_id):
    """Obtem uma credencial especifica por ID.

    A senha NAO e retornada neste endpoint. Use o endpoint
    /reveal para obter a senha em texto plano explicitamente.

    Args:
        request: HttpRequest do Django (requer autenticacao).
        credential_id (int): ID da credencial a ser obtida.

    Returns:
        JsonResponse: Dados da credencial sem a senha,
                      ou 404 se nao encontrada.
    """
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


@api_csrf_or_token_auth
@api_rate_limit(action='write_credential')
def api_update_credential(request, credential_id):
    """Atualiza os campos de uma credencial existente.

    Apenas os campos fornecidos no corpo JSON serao alterados.
    Se 'password' for fornecida, sera criptografada antes de salvar.

    Args:
        request: HttpRequest com corpo JSON contendo campos a atualizar.
        credential_id (int): ID da credencial a ser atualizada.

    Returns:
        JsonResponse: Dados atualizados da credencial,
                      ou 404 se nao encontrada, ou 400 se dados invalidos.
    """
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


@api_csrf_or_token_auth
@api_rate_limit(action='reveal_credential')
def api_reveal_credential_password(request, credential_id):
    """Revela a senha de uma credencial em texto plano.

    Endpoint separado para que a revelacao seja explicita e
    registravel (futuro: exigir PIN master ou 2FA).

    Security note: Atualmente protegido apenas por sessao + CSRF.
    Idealmente exigiria 2FA ou PIN master para maior seguranca.

    Args:
        request: HttpRequest do Django (requer autenticacao).
        credential_id (int): ID da credencial.

    Returns:
        JsonResponse: {"id", "service_name", "password"} ou 404.
    """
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


@api_csrf_or_token_auth
@api_rate_limit(action='write_credential')
def api_delete_credential(request, credential_id):
    """Remove uma credencial do usuario autenticado.

    Args:
        request: HttpRequest do Django (requer autenticacao).
        credential_id (int): ID da credencial a ser removida.

    Returns:
        JsonResponse: 204 (sem corpo) em caso de sucesso,
                      ou 404 se nao encontrada.
    """
    try:
        cred = Credential.objects.get(id=credential_id, user=request.user)
    except Credential.DoesNotExist:
        return JsonResponse({"detail": "Credencial não encontrada"}, status=404)

    cred.delete()
    return JsonResponse({}, status=204)


@api_csrf_or_token_auth
@api_rate_limit(action='credentials')
def api_credentials_router(request, credential_id=None):
    """Roteador unificado para o CRUD de credenciais.

    Mapeia metodo HTTP + presenca de ID para a funcao especifica:
        GET    /api/passwords      -> api_list_credentials
        POST   /api/passwords      -> api_create_credential
        GET    /api/passwords/<id> -> api_get_credential
        PUT    /api/passwords/<id> -> api_update_credential
        DELETE /api/passwords/<id> -> api_delete_credential

    Args:
        request: HttpRequest do Django (requer autenticacao).
        credential_id (int, optional): ID da credencial para operacoes
                                       em recurso especifico.

    Returns:
        JsonResponse: Resultado da operacao ou 405 se metodo nao permitido.
    """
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
    """Lista todas as despesas do usuario autenticado.

    Args:
        request: HttpRequest do Django (requer autenticacao).

    Returns:
        JsonResponse: Lista de objetos com name, value, date, method,
                      notes e created_at de cada despesa.
    """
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
                "repeat_times": exp.repeat_times,
                "parent_id": exp.parent_id,
                "installment_number": exp.installment_number,
                "created_at": exp.created_at.isoformat(),
            }
        )
    return JsonResponse(result, safe=False)


@api_csrf_or_token_auth
@api_rate_limit(action='write_expense')
def api_create_expense(request):
    """Cria uma nova despesa para o usuario autenticado.

    Suporta recorrencia (parcelamento) via campo `repeat_times`.
    Cria apenas a 1a parcela. Parcelas futuras sao geradas
    dinamicamente pelo frontend/backend conforme seus meses chegam.

    Args:
        request: HttpRequest com corpo JSON contendo:
            - name (str, obrigatorio): Nome da despesa.
            - value (float, obrigatorio): Valor positivo.
            - method (str, opcional): Metodo de pagamento.
              Padrao: "credit". Opcoes: credit, cash, transfer, debit, pix, bill.
            - date (str, opcional): Data ISO 8601. Padrao: agora.
            - notes (str, opcional): Observacoes (max 350 caracteres).
            - repeat_times (int, opcional): Numero de parcelas. Padrao: 1.

    Returns:
        JsonResponse: 201 com dados da despesa criada,
                      ou 400 se dados invalidos.
    """
    data = parse_json_body_safe(request)
    if not data:
        return JsonResponse({"detail": "Dados inválidos"}, status=400)

    name = data.get("name")
    value = data.get("value")
    notes = data.get("notes", "")
    method = data.get("method", "credit")
    repeat_times = data.get("repeat_times", 1)
    
    # Validate repeat_times
    try:
        repeat_times = int(repeat_times)
        if repeat_times < 1 or repeat_times > 60:
            raise ValueError
    except (ValueError, TypeError):
        return JsonResponse({"detail": "repeat_times deve ser um inteiro entre 1 e 60"}, status=400)
    
    # Parse date
    date = timezone.now()
    if data.get("date"):
        try:
            date = datetime.fromisoformat(data["date"].replace("Z", "+00:00"))
        except (ValueError, AttributeError):
            return JsonResponse({"detail": "Formato de data inválido. Use ISO 8601."}, status=400)

    # Validacao de entrada
    try:
        validate_expense_income_name(name)
        validate_positive_value(value)
        validate_notes_length(notes, 350)
        if method not in dict(Expense.METHOD_CHOICES):
            raise ValidationError('Metodo de pagamento invalido.')
    except ValidationError as e:
        return JsonResponse({"detail": str(e)}, status=400)

    # Criar apenas a despesa principal (parcela 1)
    # Parcelas futuras serao geradas dinamicamente
    expense = Expense.objects.create(
        user=request.user,
        name=name,
        value=value,
        date=date,
        method=method,
        notes=notes,
        repeat_times=repeat_times,
        parent_id=None,
        installment_number=1,
    )
    
    # Atualizar parent_id para o proprio ID (self-referencia)
    expense.parent_id = expense.id
    expense.save()

    return JsonResponse(
        {
            "id": expense.id,
            "name": expense.name,
            "value": expense.value,
            "date": expense.date.isoformat(),
            "method": expense.method,
            "notes": expense.notes,
            "repeat_times": expense.repeat_times,
            "parent_id": expense.parent_id,
            "installment_number": expense.installment_number,
            "created_at": expense.created_at.isoformat(),
        },
        status=201,
    )


@api_csrf_or_token_auth
@api_rate_limit(action='write_income')

@api_csrf_or_token_auth
@api_rate_limit(action='write_income')
def api_create_income(request):
    """Cria uma nova receita para o usuario autenticado.

    Suporta recorrencia (parcelamento) via campo `repeat_times`.
    Cria apenas a 1a parcela. Parcelas futuras sao geradas
    dinamicamente pelo frontend/backend conforme seus meses chegam.

    Args:
        request: HttpRequest com corpo JSON contendo:
            - name (str, obrigatorio): Nome da receita.
            - value (float, obrigatorio): Valor positivo.
            - date (str, opcional): Data ISO 8601. Padrao: agora.
            - notes (str, opcional): Observacoes.
            - repeat_times (int, opcional): Numero de parcelas. Padrao: 1.

    Returns:
        JsonResponse: 201 com dados da receita criada,
                      ou 400 se dados invalidos.
    """
    data = parse_json_body_safe(request)
    if not data:
        return JsonResponse({"detail": "Dados inválidos"}, status=400)

    name = data.get("name")
    value = data.get("value")
    notes = data.get("notes", "")
    repeat_times = data.get("repeat_times", 1)
    
    # Validate repeat_times
    try:
        repeat_times = int(repeat_times)
        if repeat_times < 1 or repeat_times > 60:
            raise ValueError
    except (ValueError, TypeError):
        return JsonResponse({"detail": "repeat_times deve ser um inteiro entre 1 e 60"}, status=400)
    
    # Parse date
    date = timezone.now()
    if data.get("date"):
        try:
            date = datetime.fromisoformat(data["date"].replace("Z", "+00:00"))
        except (ValueError, AttributeError):
            return JsonResponse({"detail": "Formato de data inválido. Use ISO 8601."}, status=400)

    # Validacao de entrada
    try:
        validate_expense_income_name(name)
        validate_positive_value(value)
        validate_notes_length(notes, 200)
    except ValidationError as e:
        return JsonResponse({"detail": str(e)}, status=400)

    # Criar apenas a receita principal (parcela 1)
    # Parcelas futuras serao geradas dinamicamente
    income = Income.objects.create(
        user=request.user,
        name=name,
        value=value,
        date=date,
        notes=notes,
        repeat_times=repeat_times,
        parent_id=None,
        installment_number=1,
    )
    
    # Atualizar parent_id para o proprio ID (self-referencia)
    income.parent_id = income.id
    income.save()

    return JsonResponse(
        {
            "id": income.id,
            "name": income.name,
            "value": income.value,
            "date": income.date.isoformat(),
            "notes": income.notes,
            "repeat_times": income.repeat_times,
            "parent_id": income.parent_id,
            "installment_number": income.installment_number,
            "created_at": income.created_at.isoformat(),
        },
        status=201,
    )


@api_csrf_or_token_auth
@api_rate_limit(action='write_expense')
def api_update_expense(request, expense_id):
    """Atualiza uma despesa existente do usuario autenticado.

    Args:
        request: HttpRequest com corpo JSON contendo campos a atualizar.
        expense_id (int): ID da despesa a ser atualizada.

    Returns:
        JsonResponse: Dados atualizados da despesa,
                      ou 404 se nao encontrada, ou 400 se dados invalidos.
    """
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
            "repeat_times": expense.repeat_times,
            "parent_id": expense.parent_id,
            "installment_number": expense.installment_number,
            "created_at": expense.created_at.isoformat(),
        }
    )


@api_csrf_or_token_auth
@api_rate_limit(action='write_expense')
def api_delete_expense(request, expense_id):
    """Remove uma despesa do usuario autenticado.

    Args:
        request: HttpRequest do Django (requer autenticacao).
        expense_id (int): ID da despesa a ser removida.

    Returns:
        JsonResponse: Mensagem de confirmacao ou 404 se nao encontrada.
    """
    try:
        expense = Expense.objects.get(id=expense_id, user=request.user)
    except Expense.DoesNotExist:
        return JsonResponse({"detail": "Despesa não encontrada"}, status=404)

    expense.delete()
    return JsonResponse({"message": "Despesa deletada com sucesso"})


@api_csrf_or_token_auth
@api_rate_limit(action='expenses')
def api_expenses_router(request, expense_id=None):
    """Roteador unificado para o CRUD de despesas.

    Mapeia metodo HTTP + presenca de ID para:
        GET    /api/treasury/expenses      -> api_list_expenses
        POST   /api/treasury/expenses      -> api_create_expense
        GET    /api/treasury/expenses/<id> -> api_list_expenses (fallback)
        PUT    /api/treasury/expenses/<id> -> api_update_expense
        DELETE /api/treasury/expenses/<id> -> api_delete_expense

    Args:
        request: HttpRequest do Django (requer autenticacao).
        expense_id (int, optional): ID para operacao em recurso especifico.

    Returns:
        JsonResponse: Resultado da operacao ou 405 se metodo nao permitido.

    Note:
        GET com ID redireciona para listagem (nao utilizado pelo frontend
        atual). Isso pode ser alterado para retornar um unico registro.
    """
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
    """Lista todas as receitas do usuario autenticado.

    Args:
        request: HttpRequest do Django (requer autenticacao).

    Returns:
        JsonResponse: Lista de objetos com name, value, date,
                      notes e created_at de cada receita.
    """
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
                "repeat_times": inc.repeat_times,
                "parent_id": inc.parent_id,
                "installment_number": inc.installment_number,
                "created_at": inc.created_at.isoformat(),
            }
        )
    return JsonResponse(result, safe=False)


@api_csrf_or_token_auth
@api_rate_limit(action='write_income')
def api_create_income(request):
    """Cria uma nova receita para o usuario autenticado.

    Suporta recorrencia (parcelamento) mensal via campo `repeat_times`.
    Se repeat_times > 1, cria N registros com datas incrementadas em +1 mes.

    Args:
        request: HttpRequest com corpo JSON contendo:
            - name (str, obrigatorio): Nome da receita.
            - value (float, obrigatorio): Valor positivo.
            - date (str, opcional): Data ISO 8601. Padrao: agora.
            - notes (str, opcional): Observacoes.
            - repeat_times (int, opcional): Numero de parcelas. Padrao: 1.

    Returns:
        JsonResponse: 201 com dados da receita criada (ou lista se repeat > 1),
                      ou 400 se dados invalidos.
    """
    data = parse_json_body_safe(request)
    if not data:
        return JsonResponse({"detail": "Dados inválidos"}, status=400)

    name = data.get("name")
    value = data.get("value")
    notes = data.get("notes", "")
    repeat_times = data.get("repeat_times", 1)
    
    # Validate repeat_times
    try:
        repeat_times = int(repeat_times)
        if repeat_times < 1 or repeat_times > 60:
            raise ValueError
    except (ValueError, TypeError):
        return JsonResponse({"detail": "repeat_times deve ser um inteiro entre 1 e 60"}, status=400)
    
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

    # Criar receita principal (parcela 1)
    income = Income.objects.create(
        user=request.user,
        name=name,
        value=value,
        date=date,
        notes=notes,
        repeat_times=repeat_times,
        parent_id=None,
        installment_number=1,
    )
    
    # Atualizar parent_id para o proprio ID (self-referencia)
    income.parent_id = income.id
    income.save()
    
    created_incomes = [income]
    
    # Criar parcelas adicionais se repeat_times > 1
    if repeat_times > 1:
        for i in range(1, repeat_times):
            next_date = date + relativedelta(months=i)
            installment = Income.objects.create(
                user=request.user,
                name=name,
                value=value,
                date=next_date,
                notes=notes,
                repeat_times=repeat_times,
                parent_id=income.id,
                installment_number=i + 1,
            )
            created_incomes.append(installment)

    return JsonResponse(
        {
            "id": income.id,
            "name": income.name,
            "value": income.value,
            "date": income.date.isoformat(),
            "notes": income.notes,
            "repeat_times": income.repeat_times,
            "parent_id": income.parent_id,
            "installment_number": income.installment_number,
            "created_at": income.created_at.isoformat(),
            "total_created": len(created_incomes),
        },
        status=201,
    )


@api_csrf_or_token_auth
@api_rate_limit(action='write_income')
def api_update_income(request, income_id):
    """Atualiza uma receita existente do usuario autenticado.

    Args:
        request: HttpRequest com corpo JSON contendo campos a atualizar.
        income_id (int): ID da receita a ser atualizada.

    Returns:
        JsonResponse: Dados atualizados da receita,
                      ou 404 se nao encontrada, ou 400 se dados invalidos.
    """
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
            "repeat_times": income.repeat_times,
            "parent_id": income.parent_id,
            "installment_number": income.installment_number,
            "created_at": income.created_at.isoformat(),
        }
    )


@api_csrf_or_token_auth
@api_rate_limit(action='write_income')
def api_delete_income(request, income_id):
    """Remove uma receita do usuario autenticado.

    Args:
        request: HttpRequest do Django (requer autenticacao).
        income_id (int): ID da receita a ser removida.

    Returns:
        JsonResponse: Mensagem de confirmacao ou 404 se nao encontrada.
    """
    try:
        income = Income.objects.get(id=income_id, user=request.user)
    except Income.DoesNotExist:
        return JsonResponse({"detail": "Receita não encontrada"}, status=404)

    income.delete()
    return JsonResponse({"message": "Receita deletada com sucesso"})


@api_csrf_or_token_auth
@api_rate_limit(action='incomes')
def api_incomes_router(request, income_id=None):
    """Roteador unificado para o CRUD de receitas.

    Mapeia metodo HTTP + presenca de ID para:
        GET    /api/treasury/incomes      -> api_list_incomes
        POST   /api/treasury/incomes      -> api_create_income
        GET    /api/treasury/incomes/<id> -> api_list_incomes (fallback)
        PUT    /api/treasury/incomes/<id> -> api_update_income
        DELETE /api/treasury/incomes/<id> -> api_delete_income

    Args:
        request: HttpRequest do Django (requer autenticacao).
        income_id (int, optional): ID para operacao em recurso especifico.

    Returns:
        JsonResponse: Resultado da operacao ou 405 se metodo nao permitido.

    Note:
        GET com ID redireciona para listagem (nao utilizado pelo frontend
        atual). Isso pode ser alterado para retornar um unico registro.
    """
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

def _get_period_start(period: str) -> datetime:
    month_map = {
        "1m": 0,
        "3m": 2,
        "6m": 5,
        "12m": 11,
    }
    offset = month_map.get(period, 5)
    now = timezone.now()
    current_month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    return current_month_start - relativedelta(months=offset)


def _get_period_months(period: str) -> int:
    """Converte um codigo de periodo para numero de meses.

    Args:
        period (str): Codigo do periodo ("1m", "3m", "6m", "12m").

    Returns:
        int: Numero de meses correspondente. Padrao: 6.
    """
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
    """Resumo financeiro do periodo: total despesas, receitas e saldo.
    
    Calcula o valor efetivo considerando parcelas recorrentes:
    - Cada registro armazena apenas a primeira parcela
    - O valor total é: valor_parcela × número_de_parcelas_no_periodo
    
    Args:
        request: HttpRequest com query param 'period' (opcional).
                 Padrao: "6m".
    
    Returns:
        JsonResponse: {"period", "expenses_total", "incomes_total", "balance"}.
    """
    period = request.GET.get("period", "6m")
    period_start = _get_period_start(period)
    period_end = timezone.now()  # Analytics vão até hoje
    
    expenses = Expense.objects.filter(user=request.user)
    incomes = Income.objects.filter(user=request.user)
    
    expenses_total = sum(_calculate_recurring_total(exp, period_start, period_end) for exp in expenses)
    incomes_total = sum(_calculate_recurring_total(inc, period_start, period_end) for inc in incomes)
    
    return JsonResponse(
        {
            "period": period,
            "expenses_total": expenses_total,
            "incomes_total": incomes_total,
            "balance": incomes_total - expenses_total,
        }
    )


def _calculate_recurring_total(item, period_start, period_end):
    """Calcula o total efetivo de um item recorrente em um periodo.
    
    Args:
        item: Expense or Income object
        period_start: datetime inicial do periodo
        period_end: datetime final do periodo
        
    Returns:
        float: valor total do item no periodo (valor_parcela × parcelas_no_periodo)
    """
    if item.repeat_times <= 1:
        # Não é recorrente: retorna valor se a data única está no periodo
        return item.value if period_start <= item.date <= period_end else 0
    
    # É recorrente: calcular quantas parcelas caem no periodo
    installments_in_period = _count_installments_in_period(
        item.date, 
        item.repeat_times, 
        period_start, 
        period_end
    )
    return item.value * installments_in_period


def _count_installments_in_period(start_date, repeat_times, period_start, period_end):
    """Conta quantas parcelas de uma serie recorrente caem em um periodo.
    
    Args:
        start_date: datetime da primeira parcela
        repeat_times: numero total de parcelas
        period_start: datetime inicial do periodo de analise
        period_end: datetime final do periodo de analise
        
    Returns:
        int: numero de parcelas que caem no periodo
    """
    count = 0
    for i in range(repeat_times):
        # Data da i-ésima parcela (0-based: 0=primeira parcela)
        installment_date = start_date + relativedelta(months=i)
        # Normalizar para comparação de data apenas (ignorar hora)
        installment_date_only = installment_date.replace(hour=0, minute=0, second=0, microsecond=0)
        period_start_only = period_start.replace(hour=0, minute=0, second=0, microsecond=0)
        period_end_only = period_end.replace(hour=0, minute=0, second=0, microsecond=0)
        
        if period_start_only <= installment_date_only <= period_end_only:
            count += 1
            
    return count


@api_csrf_or_token_auth
@api_rate_limit(action='analytics')
def api_analytics_by_method(request):
    """Agrupa despesas por metodo de pagamento no periodo.
    
    Calcula o valor efetivo considerando parcelas recorrentes:
    - Cada registro armazena apenas a primeira parcela
    - O valor total é: valor_parcela × número_de_parcelas_no_periodo
    
    Args:
        request: HttpRequest com query param 'period' (opcional).
                 Padrao: "6m".
    
    Returns:
        JsonResponse: Dict onde cada chave e um metodo de pagamento
                      e o valor e o total gasto naquele metodo.
    """
    period = request.GET.get("period", "6m")
    period_start = _get_period_start(period)
    period_end = timezone.now()  # Analytics vão até hoje
    
    expenses = Expense.objects.filter(user=request.user)
    
    by_method = {}
    for expense in expenses:
        method = expense.method
        if method not in by_method:
            by_method[method] = 0
        by_method[method] += _calculate_recurring_total(expense, period_start, period_end)
    
    return JsonResponse(by_method)


@api_csrf_or_token_auth
@api_rate_limit(action='analytics')
def api_analytics_monthly(request):
    """Analise mensal de despesas, receitas e saldo no periodo.
    
    Agrega os dados por mes (formato "YYYY-MM") e retorna
    despesas, receitas e saldo para cada mes no periodo.
    Considera parcelas recorrentes: cada registro representa uma serie de parcelas.
    
    Args:
        request: HttpRequest com query param 'period' (opcional).
                 Padrao: "12m".
    
    Returns:
        JsonResponse: Dict ordenado onde cada chave e "YYYY-MM"
                      e o valor e {"expenses", "incomes", "balance"}.
    """
    period = request.GET.get("period", "12m")
    period_months = _get_period_months(period)
    period_start = _get_period_start(period)
    period_end = period_start + relativedelta(months=period_months)  # exclusive end for month boundaries

    expenses = Expense.objects.filter(user=request.user)
    incomes = Income.objects.filter(user=request.user)

    # Inicializar meses do periodo alinhados ao calendario
    monthly = {}
    for i in range(period_months):
        month_date = period_start + relativedelta(months=i)
        month_key = month_date.strftime("%Y-%m")
        monthly[month_key] = {"expenses": 0, "incomes": 0, "balance": 0}

    # Processar despesas
    for expense in expenses:
        if expense.repeat_times <= 1:
            # Não recorrente: verifica se a data unica está no periodo
            if period_start <= expense.date < period_end:
                month_key = expense.date.strftime("%Y-%m")
                if month_key in monthly:
                    monthly[month_key]["expenses"] += expense.value
        else:
            # Recorrente: percorrer todas as parcelas e somar aquelas no periodo
            for i in range(expense.repeat_times):
                installment_date = expense.date + relativedelta(months=i)
                if period_start <= installment_date < period_end:
                    month_key = installment_date.strftime("%Y-%m")
                    if month_key in monthly:
                        monthly[month_key]["expenses"] += expense.value

    # Processar receitas
    for income in incomes:
        if income.repeat_times <= 1:
            # Não recorrente: verifica se a data unica está no periodo
            if period_start <= income.date < period_end:
                month_key = income.date.strftime("%Y-%m")
                if month_key in monthly:
                    monthly[month_key]["incomes"] += income.value
        else:
            # Recorrente: percorrer todas as parcelas e somar aquelas no periodo
            for i in range(income.repeat_times):
                installment_date = income.date + relativedelta(months=i)
                if period_start <= installment_date < period_end:
                    month_key = installment_date.strftime("%Y-%m")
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
    """Recebe uma imagem em base64 e retorna como arquivo para download.

    Fluxo: frontend gera um grafico (Chart.js), converte para base64,
    envia para este endpoint que valida e retorna como HttpResponse
    com header Content-Disposition para download.

    Validacoes:
        - Tamanho maximo do payload: verifica Content-Length
        - Tamanho maximo da imagem decodificada: 2 MB
        - Magic bytes: apenas PNG e JPEG sao aceitos

    Args:
        request: HttpRequest com corpo JSON contendo campo 'image'
                 (string base64, opcionalmente com prefixo data URI).

    Returns:
        HttpResponse: Arquivo de imagem para download (content-type: image/png),
                      ou JsonResponse 400/413 se dados invalidos ou muito grandes.
    """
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
    """Projecao patrimonial de 12 meses a partir do mes atual.

    Para meses passados/atuais: usa dados reais do banco.
    Para meses futuros: projeta baseado na media dos ultimos 6 meses.

    A projecao calcula:
        - Media mensal de despesas e receitas dos ultimos 6 meses
        - Saldo liquido mensal projetado
        - Saldo acumulado ao longo dos 12 meses

    Returns:
        JsonResponse: Dict contendo:
            - "months": Dict de 12 meses com dados reais e projecoes.
            - "statistics": Metricas consolidadas (medias, saldo, projecao).

    Note:
        Realiza N+1 queries (uma por mes para dados reais).
        Otimizacao futura: usar agregacao por mes com annotate().
    """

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
    

@check_honeypot
class CustomPasswordResetView(PasswordResetView):
    """View customizada para reset de senha.

    Herda de PasswordResetView do Django e adiciona verificacao
    de existencia de email ativo antes de enviar o email de reset.

    Attributes:
        template_name: Template usado para o formulario de email.
    """

    template_name = 'EmailReset.html'

    def form_valid(self, form):
        """Valida se o email existe e o usuario esta ativo antes de enviar.

        Args:
            form: PasswordResetForm com campo 'email'.

        Returns:
            HttpResponse: Redirecionamento ou formulario com erro.
        """
        email = form.cleaned_data.get("email")
        if not User.objects.filter(email=email, is_active=True).exists():
            form.add_error("email", "Nenhuma conta cadastrada com este e-mail.")
            return self.form_invalid(form)
        return super().form_valid(form)


@check_honeypot
class email_existence_assert(PasswordResetView):
    """View auxiliar de reset de senha com verificacao de existencia.

    Nota: Duplicata funcional de CustomPasswordResetView.
    Ambas realizam a mesma validacao antes de enviar o email.

    Attributes:
        template_name: Template usado para o formulario de email.
    """

    template_name = 'EmailReset.html'

    def form_valid(self, form):
        """Valida se o email existe e o usuario esta ativo antes de enviar.

        Args:
            form: PasswordResetForm com campo 'email'.

        Returns:
            HttpResponse: Redirecionamento ou formulario com erro.
        """
        email = form.cleaned_data.get("email")
        if not User.objects.filter(email=email, is_active=True).exists():
            form.add_error("email", "Nenhuma conta cadastrada com este e-mail.")
            return self.form_invalid(form)
        return super().form_valid(form)


admin_site = AdminSite(name='honeypoted_admin')
"""Admin site personalizado do Margarida's Garden.

Nota: Apesar do nome 'honeypoted_admin', este admin NAO utiliza
protecao honeypot (ela e mais apropriada para formularios publicos).
O admin e protegido por autenticacao Django + CSRF.
"""


def handler404(request, exception):
    """Handler personalizado para erro 404 (pagina nao encontrada).

    Args:
        request: HttpRequest do Django.
        exception: Excecao que gerou o 404.

    Returns:
        HttpResponse: Renderizacao de 404.html com status 404.
    """
    return render(request, "404.html", status=404)


def handler500(request):
    """Handler personalizado para erro 500 (erro interno do servidor).

    Args:
        request: HttpRequest do Django.

    Returns:
        HttpResponse: Renderizacao de 500.html com status 500.
    """
    return render(request, "500.html", status=500)


def handler403(request, exception):
    """Handler personalizado para erro 403 (acesso proibido).

    Args:
        request: HttpRequest do Django.
        exception: Excecao que gerou o 403.

    Returns:
        HttpResponse: Renderizacao de 403.html com status 403.
    """
    return render(request, "403.html", status=403)