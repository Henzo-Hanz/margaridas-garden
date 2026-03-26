
from django.shortcuts import render, redirect
from .forms import UserForm, LoginForm
from .models import User, Expense, Income, Credential
from .security import encrypt_password, decrypt_password
from django.contrib.auth import login as auth_login, logout as auth_logout
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt, ensure_csrf_cookie
from datetime import datetime, timedelta
from django.utils import timezone
import json
import base64
import requests
from social_django.models import UserSocialAuth
from django.conf import settings





# ==================== PAGE VIEWS ====================


def index(request):
    context = {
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
                if user.check_password(password):
                    auth_login(request, user, backend='django.contrib.auth.backends.ModelBackend')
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


@login_required(login_url="/login/")
def dashboard(request):
    return render(
        request,
        "dashboard.html",
    )


@login_required(login_url="/login/")
@ensure_csrf_cookie
def treasury(request):
    return render(request, "treasury.html")


@login_required(login_url="/login/")
@ensure_csrf_cookie
def garden(request):
    return render(request, "garden.html")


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
        return redirect("/")


# ==================== HELPER ====================

def is_social_logged(user, provider):
    '''
    Verifica se o usuário está logado com uma conta social específica.
    '''
    return UserSocialAuth.objects.filter(user=user, provider=provider).exists()


def _parse_json_body(request):
    """Parse JSON body from request."""
    try:
        return json.loads(request.body)
    except (json.JSONDecodeError, ValueError):
        return None


def _login_required_api(view_func):
    """Decorator for API views that returns 401 JSON instead of redirect."""

    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse({"detail": "Autenticação necessária"}, status=401)
        return view_func(request, *args, **kwargs)

    return wrapper


def _get_period_days(period):
    """Retorna número de dias para o período especificado."""
    return {"1m": 30, "3m": 90, "6m": 180, "12m": 365}.get(period, 180)


def _get_period_months(period):
    """Retorna número de meses para o período especificado."""
    return {"1m": 1, "3m": 3, "6m": 6, "12m": 12}.get(period, 12)


# ==================== CREDENTIALS API (Garden) ====================


@csrf_exempt
@_login_required_api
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


@csrf_exempt
@_login_required_api
def api_create_credential(request):
    """POST /api/passwords - Cria nova credencial."""
    data = _parse_json_body(request)
    if not data:
        return JsonResponse({"detail": "Dados inválidos"}, status=400)

    service_name = data.get("service_name")
    password = data.get("password")
    if not service_name or not password:
        return JsonResponse(
            {"detail": "service_name e password são obrigatórios"}, status=400
        )

    cred = Credential.objects.create(
        user=request.user,
        service_name=service_name,
        username=data.get("username", ""),
        encrypted_password=encrypt_password(password),
        notes=data.get("notes", ""),
    )
    return JsonResponse(
        {
            "id": cred.id,
            "service_name": cred.service_name,
            "username": cred.username,
            "password": password,  # Retorna a senha em texto na criação
            "notes": cred.notes,
            "created_at": cred.created_at.isoformat(),
        },
        status=201,
    )


@csrf_exempt
@_login_required_api
def api_get_credential(request, credential_id):
    """GET /api/passwords/<id> - Obtém uma credencial por ID (com senha descriptografada)."""
    try:
        cred = Credential.objects.get(id=credential_id, user=request.user)
    except Credential.DoesNotExist:
        return JsonResponse({"detail": "Credencial não encontrada"}, status=404)

    return JsonResponse(
        {
            "id": cred.id,
            "service_name": cred.service_name,
            "username": cred.username,
            "password": decrypt_password(cred.encrypted_password),
            "notes": cred.notes,
            "created_at": cred.created_at.isoformat(),
        }
    )


@csrf_exempt
@_login_required_api
def api_update_credential(request, credential_id):
    """PUT /api/passwords/<id> - Atualiza uma credencial."""
    data = _parse_json_body(request)
    if not data:
        return JsonResponse({"detail": "Dados inválidos"}, status=400)

    try:
        cred = Credential.objects.get(id=credential_id, user=request.user)
    except Credential.DoesNotExist:
        return JsonResponse({"detail": "Credencial não encontrada"}, status=404)

    if "service_name" in data and data["service_name"] is not None:
        cred.service_name = data["service_name"]
    if "username" in data:
        cred.username = data["username"]
    if "password" in data and data["password"] is not None:
        cred.encrypted_password = encrypt_password(data["password"])
    if "notes" in data:
        cred.notes = data["notes"]

    cred.save()

    return JsonResponse(
        {
            "id": cred.id,
            "service_name": cred.service_name,
            "username": cred.username,
            "password": decrypt_password(cred.encrypted_password),
            "notes": cred.notes,
            "created_at": cred.created_at.isoformat(),
        }
    )


@csrf_exempt
@_login_required_api
def api_delete_credential(request, credential_id):
    """DELETE /api/passwords/<id> - Remove uma credencial."""
    try:
        cred = Credential.objects.get(id=credential_id, user=request.user)
    except Credential.DoesNotExist:
        return JsonResponse({"detail": "Credencial não encontrada"}, status=404)

    cred.delete()
    return JsonResponse({}, status=204)


@csrf_exempt
@_login_required_api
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


@csrf_exempt
@_login_required_api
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


@csrf_exempt
@_login_required_api
def api_create_expense(request):
    """POST /api/treasury/expenses - Cria uma nova despesa."""
    data = _parse_json_body(request)
    if not data:
        return JsonResponse({"detail": "Dados inválidos"}, status=400)

    name = data.get("name")
    value = data.get("value")
    if not name or value is None:
        return JsonResponse({"detail": "name e value são obrigatórios"}, status=400)

    # Parse date
    date = timezone.now()
    if data.get("date"):
        try:
            date = datetime.fromisoformat(data["date"].replace("Z", "+00:00"))
        except (ValueError, AttributeError):
            pass

    expense = Expense.objects.create(
        user=request.user,
        name=name,
        value=float(value),
        date=date,
        method=data.get("method", "credit"),
        notes=data.get("notes", ""),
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


@csrf_exempt
@_login_required_api
def api_update_expense(request, expense_id):
    """PUT /api/treasury/expenses/<id> - Atualiza uma despesa."""
    data = _parse_json_body(request)
    if not data:
        return JsonResponse({"detail": "Dados inválidos"}, status=400)

    try:
        expense = Expense.objects.get(id=expense_id, user=request.user)
    except Expense.DoesNotExist:
        return JsonResponse({"detail": "Despesa não encontrada"}, status=404)

    if "name" in data and data["name"] is not None:
        expense.name = data["name"]
    if "value" in data and data["value"] is not None:
        expense.value = float(data["value"])
    if "date" in data and data["date"] is not None:
        try:
            expense.date = datetime.fromisoformat(data["date"].replace("Z", "+00:00"))
        except (ValueError, AttributeError):
            pass
    if "method" in data and data["method"] is not None:
        expense.method = data["method"]
    if "notes" in data:
        expense.notes = data["notes"]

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


@csrf_exempt
@_login_required_api
def api_delete_expense(request, expense_id):
    """DELETE /api/treasury/expenses/<id> - Deleta uma despesa."""
    try:
        expense = Expense.objects.get(id=expense_id, user=request.user)
    except Expense.DoesNotExist:
        return JsonResponse({"detail": "Despesa não encontrada"}, status=404)

    expense.delete()
    return JsonResponse({"message": "Despesa deletada com sucesso"})


@csrf_exempt
@_login_required_api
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


@csrf_exempt
@_login_required_api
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


@csrf_exempt
@_login_required_api
def api_create_income(request):
    """POST /api/treasury/incomes - Cria uma nova receita."""
    data = _parse_json_body(request)
    if not data:
        return JsonResponse({"detail": "Dados inválidos"}, status=400)

    name = data.get("name")
    value = data.get("value")
    if not name or value is None:
        return JsonResponse({"detail": "name e value são obrigatórios"}, status=400)

    date = timezone.now()
    if data.get("date"):
        try:
            date = datetime.fromisoformat(data["date"].replace("Z", "+00:00"))
        except (ValueError, AttributeError):
            pass

    income = Income.objects.create(
        user=request.user,
        name=name,
        value=float(value),
        date=date,
        notes=data.get("notes", ""),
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


@csrf_exempt
@_login_required_api
def api_update_income(request, income_id):
    """PUT /api/treasury/incomes/<id> - Atualiza uma receita."""
    data = _parse_json_body(request)
    if not data:
        return JsonResponse({"detail": "Dados inválidos"}, status=400)

    try:
        income = Income.objects.get(id=income_id, user=request.user)
    except Income.DoesNotExist:
        return JsonResponse({"detail": "Receita não encontrada"}, status=404)

    if "name" in data and data["name"] is not None:
        income.name = data["name"]
    if "value" in data and data["value"] is not None:
        income.value = float(data["value"])
    if "date" in data and data["date"] is not None:
        try:
            income.date = datetime.fromisoformat(data["date"].replace("Z", "+00:00"))
        except (ValueError, AttributeError):
            pass
    if "notes" in data:
        income.notes = data["notes"]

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


@csrf_exempt
@_login_required_api
def api_delete_income(request, income_id):
    """DELETE /api/treasury/incomes/<id> - Deleta uma receita."""
    try:
        income = Income.objects.get(id=income_id, user=request.user)
    except Income.DoesNotExist:
        return JsonResponse({"detail": "Receita não encontrada"}, status=404)

    income.delete()
    return JsonResponse({"message": "Receita deletada com sucesso"})


@csrf_exempt
@_login_required_api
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


# ==================== TREASURY - ANALYTICS API ====================


@csrf_exempt
@_login_required_api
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


@csrf_exempt
@_login_required_api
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


@csrf_exempt
@_login_required_api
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

@csrf_exempt
@_login_required_api
def api_analytics_download(request):
    """POST /api/treasury/analytics/download - Recebe base64 da imagem e retorna como download."""
    if request.method != "POST":
        return JsonResponse({"detail": "Método não permitido"}, status=405)

    data = _parse_json_body(request)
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

    now = timezone.now()
    filename = f'grafico_{now.strftime("%Y-%m-%d_%H-%M-%S")}.png'

    response = HttpResponse(image_bytes, content_type="image/png")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response
    
    
def api_analytics_patrimony(request):
    """GET /api/treasury/analytics/patrimony?period= - Análise mensal com previsão futura."""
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

    # Calcular médias e patrimônio acumulado
    sorted_monthly = dict(sorted(monthly.items()))
    
    total_expenses = sum(m["expenses"] for m in sorted_monthly.values())
    total_incomes = sum(m["incomes"] for m in sorted_monthly.values())
    
    # Médias mensais
    avg_monthly_expenses = total_expenses / period_months if period_months > 0 else 0
    avg_monthly_incomes = total_incomes / period_months if period_months > 0 else 0
    monthly_net_balance = avg_monthly_incomes - avg_monthly_expenses
    
    # Calcular patrimônio acumulado histórico
    accumulated_balance = 0
    for month_key in sorted_monthly:
        accumulated_balance += sorted_monthly[month_key]["balance"]
        sorted_monthly[month_key]["accumulated_balance"] = accumulated_balance
    
    # Projeção futura (próximos 6 meses)
    projected_months = {}
    projection_start = now + timedelta(days=30)
    
    for i in range(6):
        future_date = projection_start + timedelta(days=30 * i)
        month_key = future_date.strftime("%Y-%m")
        
        # Aplicar a média mensal líquida (net_balance) à projeção
        projected_accumulated = accumulated_balance + (monthly_net_balance * (i + 1))
        
        projected_months[month_key] = {
            "expenses": avg_monthly_expenses,
            "incomes": avg_monthly_incomes,
            "balance": monthly_net_balance,
            "accumulated_balance": projected_accumulated,
            "is_projection": True
        }
    
    return JsonResponse({
        "historical": sorted_monthly,
        "projected": projected_months,
        "statistics": {
            "period": period,
            "avg_monthly_expenses": round(avg_monthly_expenses, 2),
            "avg_monthly_incomes": round(avg_monthly_incomes, 2),
            "monthly_net_balance": round(monthly_net_balance, 2),
            "current_accumulated_balance": accumulated_balance,
            "will_be_positive": monthly_net_balance > 0,
            "note": "Projeção baseada na média do período selecionado"
        }
    })
    


# mudar para templateviews, menos verboso, mais funcional.

# class LoginView(TemplateView):
#     template_name = "core/login.html"

#     def get(self, request, *args, **kwargs):
#         if request.user.is_authenticated:
#             return redirect("dashboard")
#         return super().get(request, *args, **kwargs)

#     def post(self, request, *args, **kwargs):
#         form = LoginForm(request.POST)
#         if form.is_valid():
#             user = form.get_user()
#             login(request, user)
#             return redirect("dashboard")
#         return self.render_to_response({"form": form})


# class LogoutView(View):
#     def get(self, request, *args, **kwargs):
#         logout(request)
#         return redirect("login")
    