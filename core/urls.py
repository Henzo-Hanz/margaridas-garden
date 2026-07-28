"""
Mapeamento de URLs do aplicativo core (Margarida's Garden).

Define todas as rotas da aplicacao organizadas por categoria:

Page Views:
    /, /index, /login, /cadastro, /dashboard, /treasury, /garden, /logout

Credential API (Garden):
    /api/passwords, /api/passwords/<id>, /api/passwords/<id>/reveal

Treasury API (Financas):
    /api/treasury/expenses, /api/treasury/incomes (CRUD)
    /api/treasury/analytics/* (summary, by-method, monthly, download, patrimony)

Auth:
    /api/csrf, /social/, /password_reset/, /reset/<uidb64>/<token>/
"""

from django.urls import path, include
from django.contrib.auth import views as auth_views
from honeypot.decorators import check_honeypot
from .views import (
    index,
    CustomLoginView,
    cadastro,
    dashboard,
    treasury,
    garden,
    temas,
    logout,
    api_credentials_router,
    api_expenses_router,
    api_incomes_router,
    api_analytics_summary,
    api_analytics_by_method,
    api_analytics_by_method_future,
    api_analytics_monthly,
    api_analytics_monthly_future,
    api_analytics_download,
    api_analytics_patrimony,
    api_analytics_future,
    api_reveal_credential_password,
    api_csrf_token,
    CustomPasswordResetView,
    meu_perfil,
    save_pfp,
    serve_pfp,
    api_delete_account,
    privacy,
    terms,
    lgpd_rights,
    lgpd_export,
    dpo_contact,
    cookie_consent,
    accept_consent,
    revoke_consent,
    csp_report,
)

from mfa.views import MFAAuthView, MFADeleteView, MFAListView
from mfa.decorators import public
from .views import (
    RateLimitedMFAAuthView, NoKeyCheckinView, SemiAuthMFACreateView, DashboardMFACreateView,
    OAuth2CheckinView, revoke_all_devices, revoke_device
)
from django.views.decorators.csrf import csrf_exempt

mfa_patterns = [
    path('', public(MFAListView.as_view(template_name='mfa/mfakey_list.html')), name='list'),
    path('<int:pk>/delete/', public(MFADeleteView.as_view()), name='delete'),
    path('create/<method>/', public(DashboardMFACreateView.as_view()), name='create'),
    path('auth/<method>/', public(RateLimitedMFAAuthView.as_view()), name='auth'),
    path('checkin/', public(NoKeyCheckinView.as_view()), name='checkin'),
    path('create/TOTP/semi/', SemiAuthMFACreateView.as_view(), name='semi_create_totp'),
]

urlpatterns = [
    # ==================== Page Views ====================
    path("", index, name="index"),
    path("index/", index, name="index"),
    path("login/", CustomLoginView.as_view(), name="login"),
    path('mfa/', include((mfa_patterns, 'mfa'), namespace='mfa')),
    path('captcha/',include('captcha.urls')),
    path("cadastro/", cadastro, name="cadastro"),
    path("dashboard/", dashboard, name="dashboard"),
    path("treasury/", treasury, name="treasury"),
    path("garden/", garden, name="garden"),
    path("logout/", logout, name="logout"),
    path("temas/", temas, name="temas"),
    path("mfa/device/revoke-all/", revoke_all_devices, name="revoke_all"),
    path("mfa/device/<int:device_id>/revoke/", revoke_device, name="revoke_device"),
    path("oauth2/checkin/", OAuth2CheckinView.as_view(), name="oauth2_checkin"),
    path("meu_perfil/", meu_perfil, name="meu_perfil"),
    path("save_pfp/",save_pfp,name="save_pfp"),
    path("pfp/<int:user_id>/", serve_pfp, name="serve_pfp"),
    # ==================== Credential API (Garden) ====================
    path("api/passwords", api_credentials_router, name="api_credentials"),
    path(
        "api/passwords/<int:credential_id>",
        api_credentials_router,
        name="api_credentials_detail",
    ),
    path(
        "api/passwords/<int:credential_id>/reveal",
        api_reveal_credential_password,
        name="api_credential_reveal",
    ),

    # ==================== Treasury - Expenses API ====================
    path("api/treasury/expenses", api_expenses_router, name="api_expenses"),
    path(
        "api/treasury/expenses/<int:expense_id>",
        api_expenses_router,
        name="api_expenses_detail",
    ),

    # ==================== Treasury - Incomes API ====================
    path("api/treasury/incomes", api_incomes_router, name="api_incomes"),
    path(
        "api/treasury/incomes/<int:income_id>",
        api_incomes_router,
        name="api_incomes_detail",
    ),

    # ==================== CSRF Token (Frontend) ====================
    path("api/csrf", api_csrf_token, name="api_csrf"),
    path("api/delete_account/", api_delete_account, name="api_delete_account"),

    # ==================== Treasury - Analytics API ====================
    path(
        "api/treasury/analytics/summary",
        api_analytics_summary,
        name="api_analytics_summary",
    ),
    path(
        "api/treasury/analytics/future",
        api_analytics_future,
        name="api_analytics_future",
    ),
    path(
        "api/treasury/analytics/by-method",
        api_analytics_by_method,
        name="api_analytics_by_method",
    ),
    path(
        "api/treasury/analytics/monthly",
        api_analytics_monthly,
        name="api_analytics_monthly",
    ),
    path(
        "api/treasury/analytics/download",
        api_analytics_download,
        name="api_analytics_download",
    ),
    path(
        "api/treasury/analytics/patrimony",
        api_analytics_patrimony,
        name="api_analytics_patrimony",
    ),
    path(
        "api/treasury/analytics/monthly-future",
        api_analytics_monthly_future,
        name="api_analytics_monthly_future",
    ),
    path(
        "api/treasury/analytics/by-method-future",
        api_analytics_by_method_future,
        name="api_analytics_by_method_future",
    ),

    # ==================== Social Auth (OAuth2) ====================
    path('social/', include('social_django.urls', namespace='social')),

    # ==================== LGPD / Privacidade ====================
    path("privacidade/", privacy, name="privacy"),
    path("termos/", terms, name="terms"),
    path("lgpd/", lgpd_rights, name="lgpd"),
    path("lgpd/export/", lgpd_export, name="lgpd_export"),
    path("api/dpo-contact/", dpo_contact, name="dpo_contact"),
    path("api/cookie-consent/", cookie_consent, name="cookie_consent"),
    path("api/accept-consent/", accept_consent, name="accept_consent"),
    path("api/revoke-consent/<str:consent_type>/", revoke_consent, name="revoke_consent"),
    path("csp-report/", csp_report, name="csp_report"),

    # ==================== Password Reset ====================
    path(
        'password_reset/',
        check_honeypot(CustomPasswordResetView.as_view()),
        name='password_reset',
    ),
    path(
        'password_reset/done/',
        auth_views.PasswordResetDoneView.as_view(
            template_name='password_success_reset.html'
        ),
        name='password_reset_done',
    ),
    path(
        'reset/<uidb64>/<token>/',
        auth_views.PasswordResetConfirmView.as_view(
            template_name='define_password.html'
        ),
        name='password_reset_confirm',
    ),
    path(
        'reset/done/',
        auth_views.PasswordResetCompleteView.as_view(
            template_name='password_reset_complete.html'
        ),
        name='password_reset_complete',
    ),
]