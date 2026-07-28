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

from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from .forms import UserForm, LoginForm,EditNameForm
from .models import User, Expense, Income, Credential, CredentialAccessLog, TrustedDevice, LoginSession, ConsentLog
from .security import encrypt_password, decrypt_password
from django.contrib.auth import login as auth_login, logout as auth_logout, BACKEND_SESSION_KEY
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse, HttpResponse, HttpResponseNotFound
from django.views.decorators.csrf import csrf_exempt, ensure_csrf_cookie
from datetime import date as date_cls, datetime, timedelta
from decimal import Decimal, InvalidOperation
from dateutil.relativedelta import relativedelta
from django.utils import timezone
from django.middleware.csrf import get_token, rotate_token
import time
from PIL import Image
Image.MAX_IMAGE_PIXELS = 50_000_000
import io
import base64
import requests
from social_django.models import UserSocialAuth
from django.conf import settings
from django.contrib.auth.views import PasswordResetView
from django.views.decorators.http import require_POST
from django.contrib.admin import AdminSite
from honeypot.decorators import check_honeypot
from django.core.exceptions import ValidationError
from django.core.cache import cache
from django.contrib import messages

from mfa.views import LoginView as MFALoginView
from mfa.models import MFAKey
from django.shortcuts import redirect
from django.utils.decorators import method_decorator

from .validators import (
    validate_service_name,
    validate_username,
    validate_notes_length,
    validate_password_strength,
    check_password_strength,
    validate_positive_value,
    validate_expense_income_name
)
# --- IMPORTS DE SEGURANCA (SEC-001, SEC-002) ---
from .timing_utils import timing_safe_authenticate
from .ratelimiters import check_login_rate_limit, record_login_attempt, get_client_ip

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
    auth_logout(request)
    return render(request, "index.html", context)


@method_decorator(check_honeypot, name="dispatch")
class CustomLoginView(MFALoginView):
    template_name = "login.html"
    form_class = LoginForm
    redirect_authenticated_user = True

    def form_valid(self, form):
        user = form.get_user()
        if TrustedDevice.is_trusted(user, self.request):
            auth_login(self.request, user)
            self.request.session['mfa_completed'] = True
            token, interval = TrustedDevice.trust(user, self.request, 'mfa_done')
            response = HttpResponseRedirect(self.get_success_url())
            response.set_signed_cookie('trust_token', token, salt='trust',
                                    max_age=timedelta(days=interval).total_seconds(),
                                    httponly=True, samesite='Lax')
            return response
        if not user.mfakey_set.exists():
            self.request.session['mfa_user'] = {
                'pk': user.pk,
                'backend': user.backend,
            }
            self.request.session['mfa_success_url'] = self.get_success_url()
            return HttpResponseRedirect('/mfa/checkin/')
        return super().form_valid(form)

    def form_invalid(self, form):
        response = super().form_invalid(form)
        if hasattr(form, '_retry_after') and form._retry_after:
            response['Retry-After'] = str(form._retry_after)
        return response


from django.views import View
from django.http import HttpResponseRedirect
from django.contrib import messages
from mfa.views import MFAAuthView
from django.contrib.auth import get_user_model


class RateLimitedMFAAuthView(MFAAuthView):
    """MFAAuthView com rate limiting por sessao contra brute-force.

    Trata-se de uma verificacao extra (em cima do que o MFA ja oferece)
    para mitigar tentativas ilimitadas de TOTP/recovery code apos a
    senha ter sido comprometida.
    """
    @property
    def mfa_failure_limit(self):
        return getattr(settings, 'MFA_FAILURE_LIMIT', 5)

    @property
    def mfa_lockout_minutes(self):
        return getattr(settings, 'MFA_LOCKOUT_MINUTES', 15)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        if user.is_authenticated:
            context['mfa_trust_days'] = user.mfa_trust_days or getattr(settings, 'MFA_TRUST_DAYS', 7)
        else:
            context['mfa_trust_days'] = getattr(settings, 'MFA_TRUST_DAYS', 7)
        return context

    def form_valid(self, form):
        response = super().form_valid(form)
        if response.status_code == 302:
            self.request.session['mfa_completed'] = True
            self._reset_failures()
            if self.request.POST.get('trust_device'):
                token, interval = TrustedDevice.trust(self.request.user, self.request, 'mfa_done')
                response.set_signed_cookie('trust_token', token, salt='trust',
                                           max_age=timedelta(days=interval).total_seconds(),
                                           httponly=True, samesite='Lax')
        return response

    def form_invalid(self, form):
        failures = self._get_failures()
        lockout_until = self.request.session.get('mfa_lockout_until')

        if lockout_until and time.time() < lockout_until:
            messages.error(
                self.request,
                f'Demasiadas tentativas. Tente novamente em {self.mfa_lockout_minutes} minutos.'
            )
            return self.render_to_response(self.get_context_data(form=form))

        failures += 1
        self._set_failures(failures)

        if failures >= self.mfa_failure_limit:
            lockout_ts = time.time() + (self.mfa_lockout_minutes * 60)
            self.request.session['mfa_lockout_until'] = lockout_ts
            messages.error(
                self.request,
                f'Demasiadas tentativas. Tente novamente em {self.mfa_lockout_minutes} minutos.'
            )

        return super().form_invalid(form)

    def _get_failures(self):
        return self.request.session.get('mfa_failures', 0)

    def _set_failures(self, count):
        self.request.session['mfa_failures'] = count

    def _reset_failures(self):
        self.request.session.pop('mfa_failures', None)
        self.request.session.pop('mfa_lockout_until', None)


class NoKeyCheckinView(View):
    """Check-in de seguranca para usuarios sem chave MFA.

    Aparece quando TrustedDevice expirou e o usuario nao tem
    nenhuma MFAKey cadastrada. MFA e obrigatorio — o usuario
    so pode criar uma chave, sem opcao de adiar.

    Decorada com @public para funcionar no estado semi-autenticado
    (pos-password, pre-MFA).
    """
    template_name = 'mfa/checkin_prompt.html'

    def get(self, request):
        mfa_user = request.session.get('mfa_user')
        if not mfa_user and not request.user.is_authenticated:
            return HttpResponseRedirect('/login/')

        if request.user.is_authenticated:
            user = request.user
        else:
            try:
                UserModel = get_user_model()
                user = UserModel.objects.get(pk=mfa_user['pk'])
            except Exception:
                return HttpResponseRedirect('/login/')

        user_has_keys = MFAKey.objects.filter(user=user).exists()
        if user_has_keys:
            if not request.session.get('mfa_user'):
                backend = request.session.get(BACKEND_SESSION_KEY)
                if not backend:
                    backend = getattr(user, 'backend', 'django.contrib.auth.backends.ModelBackend')
                request.session['mfa_user'] = {
                    'pk': user.pk,
                    'backend': backend,
                }
                request.session['mfa_success_url'] = '/dashboard/'
            return HttpResponseRedirect('/mfa/auth/TOTP/')

        return render(request, self.template_name, {
            'mfa_trust_days': user.mfa_trust_days or getattr(settings, 'MFA_TRUST_DAYS', 7),
        })

    def post(self, request):
        mfa_user = request.session.get('mfa_user')
        if not mfa_user and not request.user.is_authenticated:
            return HttpResponseRedirect('/login/')

        if request.user.is_authenticated:
            user = request.user
        else:
            try:
                UserModel = get_user_model()
                user = UserModel.objects.get(pk=mfa_user['pk'])
            except Exception:
                return HttpResponseRedirect('/login/')

        action = request.POST.get('action')
        if action == 'create':
            request.session['mfa_pending_setup'] = True
            return HttpResponseRedirect('/mfa/create/TOTP/semi/')

        return HttpResponseRedirect('/mfa/checkin/')


from django.utils.functional import cached_property
from mfa.decorators import public


@method_decorator(public, name='dispatch')
class SemiAuthMFACreateView(View):
    """Criacao de chave MFA para usuarios semi-autenticados (pos-senha, pre-MFA).

    Funciona como MFAAuthView: carrega o usuario de mfa_user na sessao
    em vez de depender de request.user.is_authenticated.
    Apos criar a chave com sucesso, completa o login e redireciona para /dashboard/.
    """
    template_name = 'mfa/create_TOTP.html'

    @cached_property
    def _target_user(self):
        mfa_user = self.request.session.get('mfa_user')
        if not mfa_user:
            return None
        User = get_user_model()
        try:
            user = User.objects.get(pk=mfa_user['pk'])
            user.backend = mfa_user.get('backend', 'django.contrib.auth.backends.ModelBackend')
            return user
        except Exception:
            return None

    def dispatch(self, request, *args, **kwargs):
        if not self._target_user or not request.session.get('mfa_pending_setup'):
            return HttpResponseRedirect('/login/')
        return super().dispatch(request, *args, **kwargs)

    def get(self, request):
        from mfa.methods import totp
        from mfa.forms import MFACreateForm

        data, state = totp.register_begin(self._target_user)
        request.session['mfa_challenge'] = (data, state)
        form = MFACreateForm(validate_code=lambda code: totp.register_complete(state, code))
        return render(request, self.template_name, {
            'form': form,
            'mfa_data': data,
        })

    def post(self, request):
        from mfa.methods import totp
        from mfa.forms import MFACreateForm
        from mfa.models import MFAKey

        challenge = request.session.get('mfa_challenge')
        if not challenge:
            return HttpResponseRedirect('/mfa/create/TOTP/semi/')

        data, state = challenge
        form = MFACreateForm(data=request.POST, validate_code=lambda code: totp.register_complete(state, code))

        if form.is_valid():
            MFAKey.objects.create(
                user=self._target_user,
                method='TOTP',
                name=form.cleaned_data['name'],
                secret=form.cleaned_data['secret'],
            )
            auth_login(request, self._target_user)
            request.session['mfa_completed'] = True
            request.session.pop('mfa_user', None)
            request.session.pop('mfa_pending_setup', None)
            request.session.pop('mfa_challenge', None)
            return HttpResponseRedirect('/dashboard/')

        return render(request, self.template_name, {
            'form': form,
            'mfa_data': data,
        })


class OAuth2CheckinView(View):
    """Intercepta login OAuth2 para fazer check-in MFA.

    Apos callback social bem-sucedido, verifica se o dispositivo
    e confiavel. Se sim, libera direto. Se nao, redireciona para
    MFA ou check-in dependendo se o usuario tem chave cadastrada.
    """
    def get(self, request):
        if not request.user.is_authenticated:
            return HttpResponseRedirect('/login/')

        if TrustedDevice.is_trusted(request.user, request):
            request.session['mfa_completed'] = True
            token, interval = TrustedDevice.trust(request.user, request, 'mfa_done')
            response = HttpResponseRedirect('/dashboard/')
            response.set_signed_cookie('trust_token', token, salt='trust',
                                       max_age=timedelta(days=interval).total_seconds(),
                                       httponly=True, samesite='Lax')
            return response

        has_keys = MFAKey.objects.filter(user=request.user).exists()
        backend = request.session.get(BACKEND_SESSION_KEY)
        if not backend:
            backend = getattr(request.user, 'backend', 'django.contrib.auth.backends.ModelBackend')
        request.session['mfa_user'] = {
            'pk': request.user.pk,
            'backend': backend,
        }
        request.session['mfa_success_url'] = '/dashboard/'

        if has_keys:
            return HttpResponseRedirect('/mfa/auth/TOTP/')

        return HttpResponseRedirect('/mfa/checkin/')


@login_required(login_url="/login/")
@require_POST
def revoke_all_devices(request):
    """Revoga todos os dispositivos confiados do usuario."""
    TrustedDevice.objects.filter(user=request.user).delete()
    messages.success(request, "Todos os dispositivos confiados foram revogados.")
    response = HttpResponseRedirect('/meu_perfil/')
    response.delete_cookie('trust_token')
    return response


# @check_honeypot
# def login(request):
#     """Autentica o usuario via formulario (Django backend).

#     Fluxo de seguranca (em ordem):
#         1. Honeypot (bot detection) - via @check_honeypot
#         2. Rate limiting (SEC-002) - max 5 tentativas / 15min por IP
#         3. Timing-safe authentication (SEC-001) - previne enumeracao de usuarios

#     O login via OAuth2 (Google, GitHub, Steam, Discord) e tratado pelo
#     pipeline do social-auth e nao passa por esta view.

#     Args:
#         request: HttpRequest com metodo POST contendo 'email' e 'password'.

#     Returns:
#         HttpResponseRedirect para '/dashboard' em caso de sucesso,
#         ou renderizacao de 'login.html' com mensagem de erro.

#     Note:
#         Nenhuma excecao e levantada intencionalmente. Erros sao retornados
#         como mensagens no template para evitar vazamento de informacao.
#     """
#     if request.user.is_authenticated:
#         auth_logout(request)
#     error = None
#     if request.method == "POST":
#         form = LoginForm(request.POST)
#         if form.is_valid():
#             email = form.cleaned_data["email"]
#             password = form.cleaned_data["password"]
#             is_allowed, rate_limit_msg, retry_after = check_login_rate_limit(request, email=email)
#             if not is_allowed:
#                 response = render(request, "login.html", {"error": rate_limit_msg, "form": form})
#                 response["Retry-After"] = str(retry_after)
#                 return response
#             else:
#                 user = timing_safe_authenticate(email, password)
#                 if user is not None:
#                     record_login_attempt(request, success=True, email=email)
#                     auth_login(request, user, backend='django.contrib.auth.backends.ModelBackend')
#                     return redirect("/dashboard")
#                 else:
#                     record_login_attempt(request, success=False, email=email)
#                     error = "Credenciais inválidas."
#     else:
#         form = LoginForm()
#     return render(request, "login.html", {"error": error, "form": form})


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
            user = form.save()
            ConsentLog.objects.create(
                user=user,
                consent_type='privacy',
                version='1.0',
                ip_address=get_client_ip(request),
                user_agent=request.META.get('HTTP_USER_AGENT', '')[:500],
            )
            ConsentLog.objects.create(
                user=user,
                consent_type='terms',
                version='1.0',
                ip_address=get_client_ip(request),
                user_agent=request.META.get('HTTP_USER_AGENT', '')[:500],
            )
            from django.contrib.auth import login as auth_login
            auth_login(request, user, backend='django.contrib.auth.backends.ModelBackend')
            return redirect("/mfa/checkin/")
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


@login_required(login_url="/login/")
@ensure_csrf_cookie
def temas(request):
    """Pagina de selecao de temas visuais.

    Rota protegida. Permite ao usuario escolher entre
    os temas Jardim, Noturno e Herbario.

    Args:
        request: HttpRequest do Django (requer usuario autenticado).

    Returns:
        HttpResponse renderizado com temas.html.
    """
    return render(request, "temas.html")


@require_POST
def logout(request):
    """Desconecta o usuario e revoga token OAuth2 do GitHub.

    Caso o usuario tenha feito login via GitHub, revoga o access_token
    na API do GitHub para forcar nova autorizacao no proximo login.

    Args:
        request: HttpRequest do Django.

    Returns:
        HttpResponseRedirect para a pagina inicial ('index').
    """
    if not request.user.is_authenticated:
        return redirect("index")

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
        import logging
        logging.error(f"Erro ao revogar token do GitHub: {e}")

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
    rotate_token(request)
    token = get_token(request)
    return JsonResponse({"csrfToken": token})






# ==================== CREDENTIALS API (Garden) ====================


@api_csrf_or_token_auth
@api_rate_limit(action='list_credentials')
def api_list_credentials(request):
    """Lista todas as credenciais do usuario autenticado.

    A senha nunca e retornada neste endpoint. Use
    /api/passwords/<id>/reveal para obter a senha individualmente.

    Args:
        request: HttpRequest do Django (requer autenticacao).

    Returns:
        JsonResponse: Lista de objetos contendo id, service_name, username,
                    notes e created_at (sem a senha).
    """
    creds = Credential.objects.filter(user=request.user).only(
        "id", "service_name", "username", "notes", "created_at"
    )
    result = []
    for cred in creds:
        result.append(
            {
                "id": cred.id,
                "service_name": cred.service_name,
                "username": cred.username,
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
    except ValidationError as e:
        return JsonResponse({"detail": str(e)}, status=400)

    bypass = data.get("bypass_validation", False)
    if not bypass:
        try:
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
    CredentialAccessLog.objects.create(
        user=request.user, credential=cred, action="create",
        ip_address=get_client_ip(request),
    )
    return JsonResponse(
        {
            "id": cred.id,
            "service_name": cred.service_name,
            "username": cred.username,
            "notes": cred.notes,
            "created_at": cred.created_at.isoformat(),
        },
        status=201,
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
        cred = Credential.objects.only(
            "id", "service_name", "username", "notes", "created_at"
        ).get(id=credential_id, user=request.user)
    except Credential.DoesNotExist:
        return JsonResponse({"detail": "Credencial não encontrada"}, status=404)

    return JsonResponse(
        {
            "id": cred.id,
            "service_name": cred.service_name,
            "username": cred.username,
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
        bypass = data.get("bypass_validation", False)
        if not bypass:
            try:
                validate_password_strength(data["password"])
            except ValidationError as e:
                return JsonResponse({"detail": str(e)}, status=400)
        cred.encrypted_password = encrypt_password(data["password"])
    
    if "notes" in data:
        try:
            validate_notes_length(data["notes"], 200)  # Match template maxlength
            cred.notes = data["notes"]
        except ValidationError as e:
            return JsonResponse({"detail": str(e)}, status=400)

    cred.save()

    CredentialAccessLog.objects.create(
        user=request.user, credential=cred, action="update",
        ip_address=get_client_ip(request),
    )

    return JsonResponse(
        {
            "id": cred.id,
            "service_name": cred.service_name,
            "username": cred.username,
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

    action = request.GET.get("action", "reveal")
    if action not in ("reveal", "copy"):
        action = "reveal"

    CredentialAccessLog.objects.create(
        user=request.user,
        credential=cred,
        action=action,
        ip_address=get_client_ip(request),
    )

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

    CredentialAccessLog.objects.create(
        user=request.user, credential=cred, action="delete",
        ip_address=get_client_ip(request),
    )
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

# ==================== TREASURY ====================
# Implementação de Tesouraria. Mantém expansão de parcelas e regras
# realizado/projeção centralizadas no backend, de modo que a UI apenas
# renderiza dados da API.

MONEY_QUANT = Decimal("0.01")


def _as_money(value):
    try:
        return Decimal(str(value or 0)).quantize(MONEY_QUANT)
    except (InvalidOperation, ValueError):
        return Decimal("0.00")


def _money_to_json(value):
    return float(_as_money(value))


def _parse_money_value(value):
    try:
        amount = Decimal(str(value)).quantize(MONEY_QUANT)
    except (InvalidOperation, TypeError, ValueError):
        raise ValidationError("O valor deve ser um numero.")
    if not amount.is_finite():
        raise ValidationError("O valor deve ser um numero.")
    validate_positive_value(amount)
    if amount > Decimal("9999999999.99"):
        raise ValidationError("Valor muito alto.")
    return amount


def _parse_repeat_times(value):
    try:
        repeat_times = int(value)
    except (TypeError, ValueError):
        raise ValidationError("repeat_times deve ser um inteiro entre 1 e 48")
    if repeat_times < 1 or repeat_times > 48:
        raise ValidationError("repeat_times deve ser um inteiro entre 1 e 48")
    return repeat_times


def _as_local_date(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date_cls):
        return value
    if isinstance(value, str):
        try:
            return date_cls.fromisoformat(value[:10])
        except ValueError:
            pass
    raise ValidationError("Formato de data invalido. Use YYYY-MM-DD.")


def _parse_treasury_date(value):
    if value in (None, ""):
        return timezone.localdate()
    return _as_local_date(value)


def _invalidate_treasury_cache(user):
    cache.delete(f'treasury:expense_parents:{user.pk}')
    cache.delete(f'treasury:income_parents:{user.pk}')


def _expense_parents(user):
    cache_key = f'treasury:expense_parents:{user.pk}'
    cached = cache.get(cache_key)
    if cached is not None:
        return cached
    result = list(Expense.objects.filter(user=user, installment_number=1).order_by("-date", "-id"))
    cache.set(cache_key, result, 300)
    return result


def _income_parents(user):
    cache_key = f'treasury:income_parents:{user.pk}'
    cached = cache.get(cache_key)
    if cached is not None:
        return cached
    result = list(Income.objects.filter(user=user, installment_number=1).order_by("-date", "-id"))
    cache.set(cache_key, result, 300)
    return result


def _iter_installments(items, period_start=None, period_end=None, include_projected=True):
    """Itera sobre as parcelas reais e virtuais de uma serie de itens.

    Cada parcela e gerada a partir da mae (installment_number=1). Quando a
    parcela ja foi materializada como filho no banco (Expense/Income com
    installment_number>1 e parent_id=mae.id), o filho e usado no lugar da
    parcela virtual, preservando edicoes individuais e evitando dupla
    contagem.

    Filhos orfaos (passados diretamente sem a mae) sao emitidos como estao.
    """
    today = timezone.localdate()
    all_items = list(items)
    if not all_items:
        return

    Model = type(all_items[0])

    mothers = [i for i in all_items if (i.installment_number or 1) == 1]
    orphan_children = [
        i for i in all_items
        if i.installment_number and i.installment_number > 1
        and (not i.parent_id or i.parent_id not in {m.id for m in mothers})
    ]
    mother_ids = [m.id for m in mothers]

    children_index = {}
    if mother_ids:
        for c in Model.objects.filter(
            parent_id__in=mother_ids,
            installment_number__gt=1,
        ):
            children_index[(c.parent_id, c.installment_number)] = c

    for orphan in orphan_children:
        installment_date = _as_local_date(orphan.date)
        if period_start and installment_date < period_start:
            continue
        if period_end and installment_date >= period_end:
            continue
        if not include_projected and installment_date > today:
            continue
        yield orphan, installment_date, orphan.installment_number, False

    for mother in mothers:
        base_date = _as_local_date(mother.date)
        repeat_times = mother.repeat_times or 1
        for index in range(repeat_times):
            installment_number = index + 1
            child = children_index.get((mother.id, installment_number))
            if child is not None:
                child_date = _as_local_date(child.date)
                if period_start and child_date < period_start:
                    continue
                if period_end and child_date >= period_end:
                    continue
                yield child, child_date, installment_number, False
            else:
                installment_date = base_date + relativedelta(months=index)
                if period_start and installment_date < period_start:
                    continue
                if period_end and installment_date >= period_end:
                    continue
                if not include_projected and installment_date > today:
                    continue
                yield mother, installment_date, installment_number, index > 0


def _is_current_month(target_date):
    """Verifica se a data cai no mes corrente (mes/ano)."""
    today = timezone.localdate()
    return (
        target_date.year == today.year
        and target_date.month == today.month
    )


def _is_strictly_future_month(target_date):
    """Proximos meses >= mes que vem."""
    today = timezone.localdate()
    return (target_date.year * 12 + target_date.month) > (
        today.year * 12 + today.month
    )


def _materialize_expense_installment(parent, installment_date, installment_number):
    """Materializa uma parcela virtual de Despesa como linha real.

    Quando uma parcela gerada a partir de uma serie (repeat_times>1)
    atinge o mes corrente, ela deixa de ser virtual e passa a existir
    no banco como um Expense proprio (filho da mae), com repeat_times=1
    e installment_number correspondente. Isso permite que seja editada
    e excluida individualmente como uma Despesa normal.

    Args:
        parent: Expense mae (installment_number=1) que originou a serie.
        installment_date: data da parcela a ser materializada.
        installment_number: numero da parcela na serie (>=2, pois 1 e a propria mae).

    Returns:
        Expense: instancia real (criada agora ou pre-existente) ou o proprio
        parent quando installment_number == 1.
    """
    if installment_number <= 1:
        return parent

    from django.db import transaction

    with transaction.atomic():
        # select_for_update na mae reduz risco de duplicacao em concorrencia
        Expense.objects.filter(pk=parent.pk).select_for_update().first()
        child, _created = Expense.objects.get_or_create(
            parent=parent,
            installment_number=installment_number,
            defaults={
                "user": parent.user,
                "name": parent.name,
                "value": parent.value,
                "date": installment_date,
                "method": parent.method,
                "notes": parent.notes,
                "repeat_times": 1,
            },
        )
    return child


def _materialize_income_installment(parent, installment_date, installment_number):
    """Materializa uma parcela virtual de Receita como linha real.

    Espelho de _materialize_expense_installment para o modelo Income.
    """
    if installment_number <= 1:
        return parent

    from django.db import transaction

    with transaction.atomic():
        Income.objects.filter(pk=parent.pk).select_for_update().first()
        child, _created = Income.objects.get_or_create(
            parent=parent,
            installment_number=installment_number,
            defaults={
                "user": parent.user,
                "name": parent.name,
                "value": parent.value,
                "date": installment_date,
                "notes": parent.notes,
                "repeat_times": 1,
            },
        )
    return child


def _serialize_expense_installment(
    expense, installment_date, installment_number, is_virtual, materialize=False
):
    """Serializa uma parcela de Despesa para JSON.

    Quando materialize=True e a parcela cai no mes corrente e ainda e
    virtual, materializa-a no banco antes de serializar, de modo que
    a resposta carregue o id real do filho (e is_virtual=False).
    """
    effective = expense
    effective_is_virtual = is_virtual

    if (
        materialize
        and is_virtual
        and installment_number > 1
        and _is_current_month(installment_date)
    ):
        effective = _materialize_expense_installment(
            expense, installment_date, installment_number
        )
        # Se a materializacao devolveu o proprio pai, mantemos como esta
        if effective.id != expense.id:
            effective_is_virtual = False

    return {
        "id": effective.id,
        "real_id": effective.id,
        "name": effective.name,
        "value": _money_to_json(effective.value),
        "date": installment_date.isoformat(),
        "method": effective.method,
        "notes": effective.notes,
        "repeat_times": effective.repeat_times,
        "series_total": expense.repeat_times if installment_number > 1 else effective.repeat_times,
        "parent_id": effective.parent_id or effective.id,
        "installment_number": installment_number,
        "is_projection": _is_strictly_future_month(installment_date),
        "is_virtual": effective_is_virtual,
        "created_at": effective.created_at.isoformat(),
    }


def _serialize_income_installment(
    income, installment_date, installment_number, is_virtual, materialize=False
):
    """Serializa uma parcela de Receita para JSON. Espelho de Despesa."""
    effective = income
    effective_is_virtual = is_virtual

    if (
        materialize
        and is_virtual
        and installment_number > 1
        and _is_current_month(installment_date)
    ):
        effective = _materialize_income_installment(
            income, installment_date, installment_number
        )
        if effective.id != income.id:
            effective_is_virtual = False

    return {
        "id": effective.id,
        "real_id": effective.id,
        "name": effective.name,
        "value": _money_to_json(effective.value),
        "date": installment_date.isoformat(),
        "notes": effective.notes,
        "repeat_times": effective.repeat_times,
        "series_total": income.repeat_times if installment_number > 1 else effective.repeat_times,
        "parent_id": effective.parent_id or effective.id,
        "installment_number": installment_number,
        "is_projection": _is_strictly_future_month(installment_date),
        "is_virtual": effective_is_virtual,
        "created_at": effective.created_at.isoformat(),
    }


def _expanded_expenses(items, include_projected=True, period_start=None, period_end=None, materialize=False):
    return [
        _serialize_expense_installment(
            expense, installment_date, installment_number, is_virtual, materialize=materialize
        )
        for expense, installment_date, installment_number, is_virtual in _iter_installments(
            items,
            period_start=period_start,
            period_end=period_end,
            include_projected=include_projected,
        )
    ]


def _expanded_incomes(items, include_projected=True, period_start=None, period_end=None, materialize=False):
    return [
        _serialize_income_installment(
            income, installment_date, installment_number, is_virtual, materialize=materialize
        )
        for income, installment_date, installment_number, is_virtual in _iter_installments(
            items,
            period_start=period_start,
            period_end=period_end,
            include_projected=include_projected,
        )
    ]


def _sum_installments(items, period_start, period_end, include_projected=True):
    """Soma os valores das parcelas que caem no range [start, end].

    Por padrao, INCLUI parcelas projetadas (data futura dentro do
    range). Isso reflete a intencao do usuario de ver o total PLANEJADO
    do mes, nao apenas o que ja foi realizado ate hoje. Callers que
    precisam apenas do realizado (ex.: media movel do patrimony) podem
    passar ``include_projected=False``.
    """
    total = Decimal("0.00")
    for item, _installment_date, _number, _is_virtual in _iter_installments(
        items,
        period_start=period_start,
        period_end=period_end,
        include_projected=include_projected,
    ):
        total += _as_money(item.value)
    return total.quantize(MONEY_QUANT)


def _count_installments_in_period(start_date, repeat_times, period_start, period_end):
    seed = type(
        "InstallmentSeed",
        (),
        {
            "date": _as_local_date(start_date),
            "repeat_times": repeat_times,
            "value": Decimal("0.00"),
        },
    )()
    return sum(
        1
        for _item, _installment_date, _number, _is_virtual in _iter_installments(
            [seed],
            period_start=_as_local_date(period_start),
            period_end=_as_local_date(period_end),
            include_projected=True,
        )
    )


def _calculate_recurring_total(item, period_start, period_end):
    return _sum_installments([item], _as_local_date(period_start), _as_local_date(period_end))


def _get_period_months(period: str) -> int:
    return {
        "1m": 1,
        "3m": 3,
        "6m": 6,
        "12m": 12,
    }.get(period, 6)


def _get_period_start(period: str):
    today = timezone.localdate()
    current_month_start = today.replace(day=1)
    return current_month_start - relativedelta(months=_get_period_months(period) - 1)


def _get_period_end(period: str):
    """Retorna o primeiro dia do mes seguinte ao ultimo mes do range.

    O filtro `installment_date > period_end` em _iter_installments
    (`>` estrito) faz com que o ultimo mes do range seja incluido
    integralmente. Assim, para `period='1m'`, o intervalo cobre
    o mes corrente inteiro; para `period='12m'`, cobre os ultimos
    12 meses ate o fim do mes corrente.
    """
    period_start = _get_period_start(period)
    period_months = _get_period_months(period)
    return period_start + relativedelta(months=period_months)


def _empty_months(period, detailed=False):
    period_months = _get_period_months(period)
    period_start = _get_period_start(period)
    return {
        (period_start + relativedelta(months=i)).strftime("%Y-%m"): {
            "expenses": Decimal("0.00"),
            "incomes": Decimal("0.00"),
            "balance": Decimal("0.00"),
            **( {"expense_items": {}, "income_items": {}} if detailed else {} ),
        }
        for i in range(period_months)
    }


def _monthly_totals(expenses, incomes, period, period_start=None, period_end=None, detailed=False):
    monthly = _empty_months(period, detailed=detailed)
    start = period_start or _get_period_start(period)
    end = period_end or _get_period_end(period)

    for expense, installment_date, _number, _is_virtual in _iter_installments(
        expenses,
        period_start=start,
        period_end=end,
        include_projected=True,
    ):
        month_key = installment_date.strftime("%Y-%m")
        if month_key in monthly:
            monthly[month_key]["expenses"] += _as_money(expense.value)
            if detailed:
                monthly[month_key]["expense_items"][expense.name] = monthly[month_key]["expense_items"].get(expense.name, Decimal("0.00")) + _as_money(expense.value)

    for income, installment_date, _number, _is_virtual in _iter_installments(
        incomes,
        period_start=start,
        period_end=end,
        include_projected=True,
    ):
        month_key = installment_date.strftime("%Y-%m")
        if month_key in monthly:
            monthly[month_key]["incomes"] += _as_money(income.value)
            if detailed:
                monthly[month_key]["income_items"][income.name] = monthly[month_key]["income_items"].get(income.name, Decimal("0.00")) + _as_money(income.value)

    for month_data in monthly.values():
        month_data["balance"] = month_data["incomes"] - month_data["expenses"]

    return monthly


def _json_monthly(monthly):
    return {
        month: {
            "expenses": _money_to_json(values["expenses"]),
            "incomes": _money_to_json(values["incomes"]),
            "balance": _money_to_json(values["balance"]),
            **({"expense_items": [{"name": n, "value": _money_to_json(v)} for n, v in values["expense_items"].items()]} if "expense_items" in values else {}),
            **({"income_items": [{"name": n, "value": _money_to_json(v)} for n, v in values["income_items"].items()]} if "income_items" in values else {}),
        }
        for month, values in sorted(monthly.items())
    }


@api_csrf_or_token_auth
@api_rate_limit(action='list_expenses')
def api_list_expenses(request):
    return JsonResponse(
        _expanded_expenses(
            _expense_parents(request.user),
            include_projected=True,
            materialize=True,
        ),
        safe=False,
    )


@api_csrf_or_token_auth
@api_rate_limit(action='write_expense')
def api_create_expense(request):
    data = parse_json_body_safe(request)
    if not data:
        return JsonResponse({"detail": "Dados invalidos"}, status=400)

    name = data.get("name")
    notes = data.get("notes", "")
    method = data.get("method", "credit")

    try:
        value = _parse_money_value(data.get("value"))
        repeat_times = _parse_repeat_times(data.get("repeat_times", 1))
        parsed_date = _parse_treasury_date(data.get("date"))
        validate_expense_income_name(name)
        validate_notes_length(notes, 350)
        if method not in dict(Expense.METHOD_CHOICES):
            raise ValidationError("Metodo de pagamento invalido.")
    except ValidationError as e:
        return JsonResponse({"detail": str(e)}, status=400)

    expense = Expense.objects.create(
        user=request.user,
        name=name,
        value=value,
        date=parsed_date,
        method=method,
        notes=notes,
        repeat_times=repeat_times,
        parent=None,
        installment_number=1,
    )
    expense.parent = expense
    expense.save(update_fields=["parent"])

    _invalidate_treasury_cache(request.user)

    return JsonResponse(_serialize_expense_installment(expense, expense.date, 1, False), status=201)


@api_csrf_or_token_auth
@api_rate_limit(action='write_expense')
def api_update_expense(request, expense_id):
    data = parse_json_body_safe(request)
    if not data:
        return JsonResponse({"detail": "Dados invalidos"}, status=400)

    try:
        # Mae e filhos materializados (installment_number>1) sao editaveis.
        expense = Expense.objects.get(id=expense_id, user=request.user)
    except Expense.DoesNotExist:
        return JsonResponse({"detail": "Despesa nao encontrada"}, status=404)

    is_child = expense.installment_number > 1

    try:
        if "name" in data and data["name"] is not None:
            validate_expense_income_name(data["name"])
            expense.name = data["name"]
        if "value" in data and data["value"] is not None:
            expense.value = _parse_money_value(data["value"])
        if "date" in data and data["date"] is not None and not is_child:
            # Filhos tem vida propria; nao permitimos re-alinhar a serie pelo filho.
            expense.date = _parse_treasury_date(data["date"])
        if "method" in data and data["method"] is not None:
            if data["method"] not in dict(Expense.METHOD_CHOICES):
                raise ValidationError("Metodo de pagamento invalido.")
            expense.method = data["method"]
        if "notes" in data:
            validate_notes_length(data["notes"], 350)
            expense.notes = data["notes"]
        if "repeat_times" in data and data["repeat_times"] is not None and not is_child:
            # repeat_times e um atributo da serie (mae), nao de uma parcela isolada.
            expense.repeat_times = _parse_repeat_times(data["repeat_times"])
    except ValidationError as e:
        return JsonResponse({"detail": str(e)}, status=400)

    if not expense.parent_id:
        expense.parent = expense
    expense.save()

    _invalidate_treasury_cache(request.user)

    return JsonResponse(_serialize_expense_installment(expense, expense.date, expense.installment_number, False))


@api_csrf_or_token_auth
@api_rate_limit(action='write_expense')
def api_delete_expense(request, expense_id):
    try:
        expense = Expense.objects.get(id=expense_id, user=request.user)
    except Expense.DoesNotExist:
        return JsonResponse({"detail": "Despesa nao encontrada"}, status=404)

    expense.expense_children.update(parent=None)
    expense.delete()
    _invalidate_treasury_cache(request.user)
    return HttpResponse(status=204)


@api_csrf_or_token_auth
@api_rate_limit(action='expenses')
def api_expenses_router(request, expense_id=None):
    if expense_id is None:
        if request.method == "GET":
            return api_list_expenses(request)
        if request.method == "POST":
            return api_create_expense(request)
        return JsonResponse({"detail": "Metodo nao permitido"}, status=405)

    if request.method == "GET":
        try:
            expense = Expense.objects.get(id=expense_id, user=request.user)
        except Expense.DoesNotExist:
            return JsonResponse({"detail": "Despesa nao encontrada"}, status=404)
        return JsonResponse(
            _serialize_expense_installment(
                expense, expense.date, expense.installment_number, False
            )
        )
    if request.method == "PUT":
        return api_update_expense(request, expense_id)
    if request.method == "DELETE":
        return api_delete_expense(request, expense_id)
    return JsonResponse({"detail": "Metodo nao permitido"}, status=405)


@api_csrf_or_token_auth
@api_rate_limit(action='list_incomes')
def api_list_incomes(request):
    return JsonResponse(
        _expanded_incomes(
            _income_parents(request.user),
            include_projected=True,
            materialize=True,
        ),
        safe=False,
    )


@api_csrf_or_token_auth
@api_rate_limit(action='write_income')
def api_create_income(request):
    data = parse_json_body_safe(request)
    if not data:
        return JsonResponse({"detail": "Dados invalidos"}, status=400)

    name = data.get("name")
    notes = data.get("notes", "")

    try:
        value = _parse_money_value(data.get("value"))
        repeat_times = _parse_repeat_times(data.get("repeat_times", 1))
        parsed_date = _parse_treasury_date(data.get("date"))
        validate_expense_income_name(name)
        validate_notes_length(notes, 200)
    except ValidationError as e:
        return JsonResponse({"detail": str(e)}, status=400)

    income = Income.objects.create(
        user=request.user,
        name=name,
        value=value,
        date=parsed_date,
        notes=notes,
        repeat_times=repeat_times,
        parent=None,
        installment_number=1,
    )
    income.parent = income
    income.save(update_fields=["parent"])

    _invalidate_treasury_cache(request.user)

    return JsonResponse(_serialize_income_installment(income, income.date, 1, False), status=201)


@api_csrf_or_token_auth
@api_rate_limit(action='write_income')
def api_update_income(request, income_id):
    data = parse_json_body_safe(request)
    if not data:
        return JsonResponse({"detail": "Dados invalidos"}, status=400)

    try:
        # Mae e filhos materializados (installment_number>1) sao editaveis.
        income = Income.objects.get(id=income_id, user=request.user)
    except Income.DoesNotExist:
        return JsonResponse({"detail": "Receita nao encontrada"}, status=404)

    is_child = income.installment_number > 1

    try:
        if "name" in data and data["name"] is not None:
            validate_expense_income_name(data["name"])
            income.name = data["name"]
        if "value" in data and data["value"] is not None:
            income.value = _parse_money_value(data["value"])
        if "date" in data and data["date"] is not None and not is_child:
            # Filhos tem vida propria; nao permitimos re-alinhar a serie pelo filho.
            income.date = _parse_treasury_date(data["date"])
        if "notes" in data:
            validate_notes_length(data["notes"], 200)
            income.notes = data["notes"]
        if "repeat_times" in data and data["repeat_times"] is not None and not is_child:
            # repeat_times e um atributo da serie (mae), nao de uma parcela isolada.
            income.repeat_times = _parse_repeat_times(data["repeat_times"])
    except ValidationError as e:
        return JsonResponse({"detail": str(e)}, status=400)

    if not income.parent_id:
        income.parent = income
    income.save()

    _invalidate_treasury_cache(request.user)

    return JsonResponse(
        _serialize_income_installment(income, income.date, income.installment_number, False)
    )


@api_csrf_or_token_auth
@api_rate_limit(action='write_income')
def api_delete_income(request, income_id):
    try:
        income = Income.objects.get(id=income_id, user=request.user)
    except Income.DoesNotExist:
        return JsonResponse({"detail": "Receita nao encontrada"}, status=404)

    income.income_children.update(parent=None)
    income.delete()
    _invalidate_treasury_cache(request.user)
    return HttpResponse(status=204)


@api_csrf_or_token_auth
@api_rate_limit(action='incomes')
def api_incomes_router(request, income_id=None):
    if income_id is None:
        if request.method == "GET":
            return api_list_incomes(request)
        if request.method == "POST":
            return api_create_income(request)
        return JsonResponse({"detail": "Metodo nao permitido"}, status=405)

    if request.method == "GET":
        try:
            income = Income.objects.get(id=income_id, user=request.user)
        except Income.DoesNotExist:
            return JsonResponse({"detail": "Receita nao encontrada"}, status=404)
        return JsonResponse(
            _serialize_income_installment(
                income, income.date, income.installment_number, False
            )
        )
    if request.method == "PUT":
        return api_update_income(request, income_id)
    if request.method == "DELETE":
        return api_delete_income(request, income_id)
    return JsonResponse({"detail": "Metodo nao permitido"}, status=405)


@api_csrf_or_token_auth
@api_rate_limit(action='analytics')
def api_analytics_summary(request):
    period = request.GET.get("period", "6m")
    period_start = _get_period_start(period)
    period_end = _get_period_end(period)

    expenses_total = _sum_installments(_expense_parents(request.user), period_start, period_end)
    incomes_total = _sum_installments(_income_parents(request.user), period_start, period_end)
    balance = incomes_total - expenses_total

    return JsonResponse(
        {
            "period": period,
            "expenses_total": _money_to_json(expenses_total),
            "incomes_total": _money_to_json(incomes_total),
            "balance": _money_to_json(balance),
        }
    )


@api_csrf_or_token_auth
@api_rate_limit(action='analytics')
def api_analytics_future(request):
    """Totais de despesas e receitas projetadas (apenas parcelas futuras).

    O parametro `period` define quantos meses a frente olhar a partir
    do proximo mes (1m, 3m, 6m, 12m). So inclui installments cuja
    data e estritamente maior que hoje (i.e. projecoes verdadeiras).
    """
    period = request.GET.get("period", "6m")
    period_months = _get_period_months(period)
    today = timezone.localdate()
    next_month_start = today.replace(day=1) + relativedelta(months=1)
    period_end = next_month_start + relativedelta(months=period_months)
    # Janela de inclusao: apenas installments futuras dentro do periodo
    future_start = next_month_start

    expenses_total = _sum_installments(
        _expense_parents(request.user),
        period_start=future_start,
        period_end=period_end,
    )
    incomes_total = _sum_installments(
        _income_parents(request.user),
        period_start=future_start,
        period_end=period_end,
    )
    balance = incomes_total - expenses_total

    return JsonResponse(
        {
            "period": period,
            "expenses_total": _money_to_json(expenses_total),
            "incomes_total": _money_to_json(incomes_total),
            "balance": _money_to_json(balance),
        }
    )


@api_csrf_or_token_auth
@api_rate_limit(action='analytics')
def api_analytics_by_method(request):
    period = request.GET.get("period", "6m")
    detailed = request.GET.get("detailed") == "true"
    period_start = _get_period_start(period)
    period_end = _get_period_end(period)

    by_method = {}
    for expense, _installment_date, _number, _is_virtual in _iter_installments(
        _expense_parents(request.user),
        period_start=period_start,
        period_end=period_end,
        include_projected=True,
    ):
        key = expense.method
        if detailed:
            by_method.setdefault(key, {"total": Decimal("0.00"), "items": {}})
            by_method[key]["total"] += _as_money(expense.value)
            by_method[key]["items"][expense.name] = by_method[key]["items"].get(expense.name, Decimal("0.00")) + _as_money(expense.value)
        else:
            by_method.setdefault(key, Decimal("0.00"))
            by_method[key] += _as_money(expense.value)

    if detailed:
        return JsonResponse({
            m: {
                "total": _money_to_json(d["total"]),
                "items": [{"name": n, "value": _money_to_json(v)} for n, v in d["items"].items()]
            }
            for m, d in by_method.items()
        })
    return JsonResponse({method: _money_to_json(total) for method, total in by_method.items()})


@api_csrf_or_token_auth
@api_rate_limit(action='analytics')
def api_analytics_monthly(request):
    period = request.GET.get("period", "12m")
    detailed = request.GET.get("detailed") == "true"
    monthly = _monthly_totals(_expense_parents(request.user), _income_parents(request.user), period, detailed=detailed)
    return JsonResponse(_json_monthly(monthly))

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
def api_analytics_monthly_future(request):
    """Projecao mensal de despesas e receitas para meses futuros.

    Retorna apenas meses futuros (a partir do proximo mes) com dados
    projetados. Meses com installments reais (repeat_times) usam dados
    reais; meses sem installments usam a media dos ultimos 6 meses.
    Cada entrada inclui is_projection para o frontend estilizar.
    """
    period = request.GET.get("period", "6m")
    period_months = _get_period_months(period)
    today = timezone.localdate()
    current_month_start = today.replace(day=1)

    all_expenses = list(_expense_parents(request.user))
    all_incomes = list(_income_parents(request.user))

    # Media dos ultimos 6 meses para projecao (apenas realizado)
    recent_start = current_month_start - relativedelta(months=6)
    recent_end = current_month_start - relativedelta(days=1)
    total_recent_expenses = _sum_installments(
        all_expenses, recent_start, recent_end, include_projected=False
    )
    total_recent_incomes = _sum_installments(
        all_incomes, recent_start, recent_end, include_projected=False
    )
    avg_monthly_expenses = (total_recent_expenses / Decimal("6")).quantize(MONEY_QUANT)
    avg_monthly_incomes = (total_recent_incomes / Decimal("6")).quantize(MONEY_QUANT)

    # Range futuro: proximo mes ate N meses a frente
    future_start = current_month_start + relativedelta(months=1)
    future_end = future_start + relativedelta(months=period_months)

    months_data = {}
    for i in range(period_months):
        target_date = future_start + relativedelta(months=i)
        next_date = target_date + relativedelta(months=1)
        month_key = target_date.strftime("%Y-%m")

        month_expenses = _sum_installments(
            all_expenses, target_date, next_date, include_projected=True
        )
        month_incomes = _sum_installments(
            all_incomes, target_date, next_date, include_projected=True
        )

        is_pure_projection = (month_expenses == Decimal("0") and month_incomes == Decimal("0"))

        if is_pure_projection:
            month_expenses = avg_monthly_expenses
            month_incomes = avg_monthly_incomes

        month_balance = month_incomes - month_expenses

        months_data[month_key] = {
            "expenses": _money_to_json(month_expenses),
            "incomes": _money_to_json(month_incomes),
            "balance": _money_to_json(month_balance),
            "is_projection": is_pure_projection,
        }

    return JsonResponse({
        "months": months_data,
        "avg_monthly_expenses": _money_to_json(avg_monthly_expenses),
        "avg_monthly_incomes": _money_to_json(avg_monthly_incomes),
    })


@api_csrf_or_token_auth
@api_rate_limit(action='analytics')
def api_analytics_by_method_future(request):
    """Projecao de despesas por metodo de pagamento para meses futuros.

    Para o periodo futuro selecionado, calcula o total projetado por
    metodo. Usa a distribuicao percentual dos ultimos 6 meses aplicada
    ao total projetado do periodo quando nao ha installments futuras.
    """
    period = request.GET.get("period", "6m")
    period_months = _get_period_months(period)
    today = timezone.localdate()
    current_month_start = today.replace(day=1)

    all_expenses = list(_expense_parents(request.user))

    # Distribuicao percentual historica por metodo (ultimos 6 meses, apenas realizado)
    historical_start = current_month_start - relativedelta(months=6)
    historical_end = current_month_start - relativedelta(days=1)

    historical_by_method = {}
    total_historical = Decimal("0.00")
    for expense, _installment_date, _number, _is_virtual in _iter_installments(
        all_expenses,
        period_start=historical_start,
        period_end=historical_end,
        include_projected=False,
    ):
        historical_by_method.setdefault(expense.method, Decimal("0.00"))
        historical_by_method[expense.method] += _as_money(expense.value)
        total_historical += _as_money(expense.value)

    # Total projetado futuro por metodo
    future_start = current_month_start + relativedelta(months=1)
    future_end = future_start + relativedelta(months=period_months)

    future_by_method = {}
    for expense, _installment_date, _number, _is_virtual in _iter_installments(
        all_expenses,
        period_start=future_start,
        period_end=future_end,
        include_projected=True,
    ):
        future_by_method.setdefault(expense.method, Decimal("0.00"))
        future_by_method[expense.method] += _as_money(expense.value)

    future_total = sum(future_by_method.values(), Decimal("0.00"))

    # Se nao ha dados futuros, projeta usando distribuicao historica
    if future_total == Decimal("0.00") and total_historical > Decimal("0.00"):
        projected_total = (total_historical / Decimal("6") * Decimal(str(period_months))).quantize(MONEY_QUANT)
        for method, hist_total in historical_by_method.items():
            ratio = hist_total / total_historical
            future_by_method[method] = (projected_total * ratio).quantize(MONEY_QUANT)

    return JsonResponse({method: _money_to_json(total) for method, total in future_by_method.items()})


@api_csrf_or_token_auth
@api_rate_limit(action='analytics')
def api_analytics_patrimony(request):
    """Projecao de saldo acumulado de 12 meses a partir do mes atual.

    Duas passagens:
      1a passagem: coleta dados de installments de cada mes (incluindo
         parcelas futuras). Meses sem installments sao marcados como
         pure_projection.
      2a passagem: calcula a media dos meses COM dados.
      3a passagem: preenche meses sem dados e calcula o accumulated
         balance cumulativo. A flag is_projection e determinada por
         tempo (mes futuro = projetado), nao por existencia de dados.
         Meses passados/atual sem dados recebem 0 (nao a media).
    """
    current_month_start = timezone.localdate().replace(day=1)
    all_expenses = list(_expense_parents(request.user))
    all_incomes = list(_income_parents(request.user))

    months_raw = []

    # --- 1a passagem: coletar dados de cada mes ---
    for i in range(12):
        target_date = current_month_start + relativedelta(months=i)
        next_date = target_date + relativedelta(months=1)
        month_expenses = _sum_installments(
            all_expenses, target_date, next_date, include_projected=True
        )
        month_incomes = _sum_installments(
            all_incomes, target_date, next_date, include_projected=True
        )
        months_raw.append({
            "expenses": month_expenses,
            "incomes": month_incomes,
            "is_pure_projection": (month_expenses == Decimal("0") and month_incomes == Decimal("0")),
        })

    # --- 2a passagem: calcular media dos meses com dados ---
    months_with_data = [m for m in months_raw if not m["is_pure_projection"]]
    if months_with_data:
        sum_exp = sum(m["expenses"] for m in months_with_data)
        sum_inc = sum(m["incomes"] for m in months_with_data)
        count = len(months_with_data)
        avg_monthly_expenses = (sum_exp / Decimal(str(count))).quantize(MONEY_QUANT)
        avg_monthly_incomes = (sum_inc / Decimal(str(count))).quantize(MONEY_QUANT)
    else:
        avg_monthly_expenses = Decimal("0.00")
        avg_monthly_incomes = Decimal("0.00")

    # --- 3a passagem: preencher meses sem dados + accumulated ---
    months_data = {}
    accumulated_balance = Decimal("0.00")

    for i, raw in enumerate(months_raw):
        target_date = current_month_start + relativedelta(months=i)
        month_key = target_date.strftime("%Y-%m")

        # is_projection baseado em tempo, nao em existencia de dados
        is_proj = _is_strictly_future_month(target_date)

        if raw["is_pure_projection"]:
            if is_proj:
                # Mes futuro sem dados → usa media
                month_expenses = avg_monthly_expenses
                month_incomes = avg_monthly_incomes
            else:
                # Mes passado/atual sem dados → usa 0
                month_expenses = Decimal("0.00")
                month_incomes = Decimal("0.00")
        else:
            month_expenses = raw["expenses"]
            month_incomes = raw["incomes"]

        month_balance = month_incomes - month_expenses
        accumulated_balance += month_balance

        months_data[month_key] = {
            "expenses": _money_to_json(month_expenses),
            "incomes": _money_to_json(month_incomes),
            "balance": _money_to_json(month_balance),
            "accumulated_balance": _money_to_json(accumulated_balance),
            "is_projection": is_proj,
        }

    return JsonResponse({
        "months": months_data,
        "statistics": {
            "avg_monthly_expenses": _money_to_json(avg_monthly_expenses),
            "avg_monthly_incomes": _money_to_json(avg_monthly_incomes),
            "monthly_net_balance": _money_to_json(avg_monthly_incomes - avg_monthly_expenses),
            "accumulated_balance_end": _money_to_json(accumulated_balance),
            "will_be_positive": (avg_monthly_incomes - avg_monthly_expenses) > 0,
            "note": "Projeção baseada na média dos meses com dados dentro do período",
        },
    })
    



class CustomPasswordResetView(PasswordResetView):
    """View customizada para reset de senha.

    Herda de PasswordResetView do Django e adiciona verificacao
    de existencia de email ativo antes de enviar o email de reset.

    Attributes:
        template_name: Template usado para o formulario de email.
    """

    template_name = 'EmailReset.html'

@login_required(login_url="/login/")
@ensure_csrf_cookie
def meu_perfil(request):
    """View para exibir o perfil do usuario com configuracoes de seguranca.

    Alem dos dados do perfil, gerencia a configuracao do intervalo
    MFA (mfa_trust_days) e exibe os dispositivos confiados.
    """
    if request.method == "POST":
        if 'mfa_trust_days' in request.POST:
            try:
                days = int(request.POST.get('mfa_trust_days'))
            except (ValueError, TypeError):
                messages.error(request, "Valor invalido para intervalo de verificacao.")
                return redirect("meu_perfil")
            if days in (7, 14, 30):
                request.user.mfa_trust_days = days
                request.user.save()
                messages.success(request, "Intervalo de verificacao atualizado!")
            else:
                messages.error(request, "Valor invalido. Escolha 7, 14 ou 30 dias.")
            return redirect("meu_perfil")
        form = EditNameForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "Nome atualizado com sucesso!")
            return redirect("meu_perfil")
        else:
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f"{error}")
    trusted_devices = TrustedDevice.objects.filter(
        user=request.user
    ).order_by('-last_used_at')
    login_sessions = LoginSession.objects.filter(
        user=request.user
    ).order_by('-logged_in_at')[:10]
    has_mfa_keys = request.user.mfakey_set.exists()
    return render(request, "meu_perfil.html", {
        "trusted_devices": trusted_devices,
        "login_sessions": login_sessions,
        "has_mfa_keys": has_mfa_keys,
        "mfa_trust_days": request.user.mfa_trust_days or getattr(settings, 'MFA_TRUST_DAYS', 7),
    })


@login_required(login_url="/login/")
@require_POST
def revoke_device(request, device_id):
    """Remove um unico dispositivo confiado."""
    device = get_object_or_404(TrustedDevice, pk=device_id, user=request.user)
    device.delete()
    messages.success(request, "Dispositivo removido com sucesso.")
    return redirect("meu_perfil")


@login_required(login_url="/login/")
def save_pfp(request):
    if request.method == "POST":
        file = request.FILES.get("photo")

        if not file:
            messages.error(request, "Nenhum arquivo enviado.")
            return redirect("meu_perfil")

        if file.size > 2000 * 1024:
            messages.error(request, "Arquivo muito grande. Máximo 2MB.")
            return redirect("meu_perfil")

        allowed_types = ["image/jpeg", "image/png", "image/webp"]
        if file.content_type not in allowed_types:
            messages.error(request, "Formato de arquivo inválido. Apenas JPEG, PNG e WEBP.")
            return redirect("meu_perfil")

        header = file.read(12)
        file.seek(0)
        is_png = header[:4] == b"\x89\x50\x4e\x47"
        is_jpeg = header[:2] == b"\xff\xd8"
        is_webp = header[:4] == b"RIFF" and header[8:12] == b"WEBP"
        if not (is_png or is_jpeg or is_webp):
            messages.error(request, "Formato de arquivo inválido. Apenas JPEG, PNG e WEBP.")
            return redirect("meu_perfil")

        try:
            with Image.open(file) as img:
                img = img.convert("RGB")
                img = img.resize((200, 200), Image.LANCZOS)
                output = io.BytesIO()
                img.save(output, format="WEBP", quality=80)
                request.user.pfp = output.getvalue()
                request.user.save(update_fields=["pfp"])
        except Exception:
            messages.error(request, "Erro ao processar a imagem. Arquivo pode estar corrompido.")
            return redirect("meu_perfil")

    return redirect("meu_perfil")

@login_required(login_url="/login/")
def serve_pfp(request, user_id):
    if request.user.id != user_id:
        return HttpResponseNotFound()
    if request.user.pfp:
        return HttpResponse(bytes(request.user.pfp), content_type="image/webp")
    return HttpResponseNotFound()

@api_csrf_or_token_auth
@api_rate_limit(action="delete_account")
def api_delete_account(request):
    if request.method != "POST":
        return JsonResponse({"detail": "Método não permitido"}, status=405)

    data = parse_json_body_safe(request)
    if not data:
        return JsonResponse({"detail": "JSON inválido"}, status=400)

    username = data.get("username", "")
    confirmation = data.get("confirmation", "")

    if username != request.user.username:
        return JsonResponse({"detail": "Nome de usuário incorreto."}, status=400)

    if confirmation != "DELETAR":
        return JsonResponse({"detail": "Confirmação incorreta. Digite 'DELETAR' para confirmar."}, status=400)

    if request.user.has_usable_password():
        password = data.get("password", "")
        if not request.user.check_password(password):
            return JsonResponse({"detail": "Senha incorreta."}, status=403)

    user = request.user
    auth_logout(request)
    user.delete()
    return JsonResponse({"detail": "Conta deletada com sucesso"}, status=204)


class HoneypotedAdminSite(AdminSite):
    """Admin site que previne redirect loop para usuarios nao-staff.

    Django's AdminSite redirects unauthenticated users to the admin login
    page. If the user logs in but is not staff, the redirect back to the
    admin index triggers another redirect to login, creating an infinite
    loop (ERR_TOO_MANY_REDIRECTS).

    This override renders a 403 page for already-authenticated non-staff
    users instead of redirecting to login again.
    """

    def has_permission(self, request):
        return request.user.is_active and request.user.is_staff

    def login(self, request, extra_context=None):
        if request.method == 'GET' and self.has_permission(request):
            return redirect(reverse('admin:index', current_app=self.name))
        if request.user.is_authenticated and not request.user.is_staff:
            return render(request, "403.html", status=403)
        return super().login(request, extra_context=extra_context)


admin_site = HoneypotedAdminSite(name='honeypoted_admin')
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


from mfa.views import MFACreateView

class DashboardMFACreateView(MFACreateView):
    def get_success_url(self):
        return '/dashboard/'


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


def privacy(request):
    """Pagina estatica da Politica de Privacidade."""
    return render(request, "privacy.html")


def terms(request):
    """Pagina estatica dos Termos de Uso."""
    return render(request, "terms.html")


@login_required(login_url="/login/")
def lgpd_rights(request):
    """Pagina de direitos do titular LGPD com historico de consentimentos."""
    user = request.user
    consents = ConsentLog.objects.filter(user=user).order_by('-created_at')
    return render(request, "lgpd.html", {"consents": consents})


@require_POST
def cookie_consent(request):
    """Registra o consentimento de cookies."""
    if request.user.is_authenticated:
        ConsentLog.objects.create(
            user=request.user,
            consent_type='cookies',
            version='1.0',
            ip_address=get_client_ip(request) if request.user.is_authenticated else None,
        )
    return JsonResponse({"status": "ok"})


@login_required(login_url="/login/")
@require_POST
def accept_consent(request):
    """Registra consentimento de privacidade e termos para usuario logado."""
    user = request.user
    if not ConsentLog.objects.filter(user=user, consent_type='privacy').exists():
        ConsentLog.objects.create(
            user=user,
            consent_type='privacy',
            version='1.0',
            ip_address=get_client_ip(request),
            user_agent=request.META.get('HTTP_USER_AGENT', '')[:500],
        )
    if not ConsentLog.objects.filter(user=user, consent_type='terms').exists():
        ConsentLog.objects.create(
            user=user,
            consent_type='terms',
            version='1.0',
            ip_address=get_client_ip(request),
            user_agent=request.META.get('HTTP_USER_AGENT', '')[:500],
        )
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({"status": "ok"})
    return redirect("lgpd")


@login_required(login_url="/login/")
@require_POST
def revoke_consent(request, consent_type):
    """Revoga um tipo de consentimento do usuario."""
    user = request.user
    ConsentLog.objects.filter(user=user, consent_type=consent_type).delete()
    return redirect("lgpd")


@login_required(login_url="/login/")
@require_POST
def dpo_contact(request):
    """Envia mensagem de contato para o DPO via email."""
    from utils.email_admin import enviar_email_generico
    motivo = request.POST.get("motivo", "").strip()
    mensagem = request.POST.get("mensagem", "").strip()
    if not motivo or not mensagem:
        return JsonResponse({"status": "error", "detail": "Preencha todos os campos."}, status=400)
    user = request.user
    corpo = f"Motivo: {motivo}\n\nMensagem:\n{mensagem}\n\n---\nEnviado por: {user.get_full_name() or user.username} <{user.email}>"
    enviar_email_generico(
        assunto=f"[LGPD - DPO] {motivo}",
        mensagem=corpo,
    )
    return JsonResponse({"status": "ok", "detail": "Mensagem enviada com sucesso. Responderemos em breve."})


@login_required(login_url="/login/")
@require_POST
def lgpd_export(request):
    """Exporta todos os dados do usuario em formato JSON (Art. 18, V LGPD)."""
    from django.db.models import Prefetch
    user = User.objects.prefetch_related(
        'social_auth',
        Prefetch('credentials', queryset=Credential.objects.only('service_name', 'username', 'notes', 'created_at')),
        Prefetch('expenses', queryset=Expense.objects.only('name', 'value', 'date', 'method', 'notes', 'repeat_times')),
        Prefetch('incomes', queryset=Income.objects.only('name', 'value', 'date', 'notes', 'repeat_times')),
        Prefetch('login_sessions', queryset=LoginSession.objects.only('browser', 'os', 'device_name', 'ip_address', 'logged_in_at')),
        Prefetch('consent_logs', queryset=ConsentLog.objects.only('consent_type', 'version', 'ip_address', 'created_at')),
    ).get(pk=request.user.pk)

    data = {
        "usuario": {
            "username": user.username,
            "email": user.email,
            "data_criacao": user.date_joined.isoformat(),
            "ultimo_login": user.last_login.isoformat() if user.last_login else None,
            "mfa_trust_days": user.mfa_trust_days,
            "tem_foto": user.pfp is not None,
        },
        "autenticacao_social": [
            {
                "provedor": sa.provider,
                "uid": sa.uid,
                "data_conexao": sa.created.isoformat() if hasattr(sa, 'created') and sa.created else None,
            }
            for sa in user.social_auth.all()
        ],
        "credenciais": [
            {
                "servico": c.service_name,
                "usuario": c.username,
                "observacoes": c.notes,
                "criada_em": c.created_at.isoformat(),
            }
            for c in user.credentials.all()
        ],
        "despesas": [
            {
                "nome": e.name,
                "valor": str(e.value),
                "data": e.date.isoformat(),
                "metodo": e.method,
                "observacoes": e.notes,
                "parcelas": e.repeat_times,
            }
            for e in user.expenses.all()
        ],
        "receitas": [
            {
                "nome": i.name,
                "valor": str(i.value),
                "data": i.date.isoformat(),
                "observacoes": i.notes,
                "parcelas": i.repeat_times,
            }
            for i in user.incomes.all()
        ],
        "sessoes_login": [
            {
                "navegador": s.browser,
                "so": s.os,
                "dispositivo": s.device_name,
                "ip": s.ip_address,
                "login_em": s.logged_in_at.isoformat(),
            }
            for s in user.login_sessions.all()
        ],
        "consentimentos": [
            {
                "tipo": c.get_consent_type_display(),
                "versao": c.version,
                "ip": c.ip_address,
                "data": c.created_at.isoformat(),
            }
            for c in user.consent_logs.all()
        ],
    }

    import json
    json_str = json.dumps(data, ensure_ascii=False, indent=2, default=str)
    response = HttpResponse(json_str, content_type='application/json')
    response['Content-Disposition'] = f'attachment; filename="margaridas-garden-dados-{user.username}.json"'
    return response


import logging
logger = logging.getLogger(__name__)

@csrf_exempt
def csp_report(request):
    if request.method == "POST":
        try:
            import json
            logger.warning("CSP violation: %s", json.loads(request.body))
        except Exception:
            pass
    return HttpResponse(status=204)
