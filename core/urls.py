from django.urls import path, include
from django.contrib.auth import views as auth_views
from .views import (
    index,
    login,
    cadastro,
    dashboard,
    treasury,
    garden,
    logout,
    api_credentials_router,
    api_expenses_router,
    api_incomes_router,
    api_analytics_summary,
    api_analytics_by_method,
    api_analytics_monthly,
    api_analytics_download,
    api_analytics_patrimony,
    
)

urlpatterns = [
    # Page views
    path("", index),
    path("login/", login),
    path("cadastro/", cadastro),
    path("dashboard/", dashboard),
    path("treasury/", treasury),
    path("garden/", garden),
    path("logout/", logout),
    # API - Credentials (Garden)
    path("api/passwords", api_credentials_router),
    path("api/passwords/<int:credential_id>", api_credentials_router),
    # API - Treasury Expenses
    path("api/treasury/expenses", api_expenses_router),
    path("api/treasury/expenses/<int:expense_id>", api_expenses_router),
    # API - Treasury Incomes
    path("api/treasury/incomes", api_incomes_router),
    path("api/treasury/incomes/<int:income_id>", api_incomes_router),
    # API - Treasury Analytics
    path("api/treasury/analytics/summary", api_analytics_summary),
    path("api/treasury/analytics/by-method", api_analytics_by_method),
    path("api/treasury/analytics/monthly", api_analytics_monthly),
    path("api/treasury/analytics/download",api_analytics_download),
    path("api/treasury/analytics/patrimony", api_analytics_patrimony),
    # Social Auth URLs
    # Sem isso a autenticação por redes sociais não funciona,não remova essa linha 
    # a não ser que queira remover a funcionalidade de autenticação por redes sociais.
    path('social/', include('social_django.urls', namespace='social')),

    # forgot password urls from django-contrib-auth
    path('password_reset/', auth_views.PasswordResetView.as_view(), name='password_reset'),
    path('password_reset/done/', auth_views.PasswordResetDoneView.as_view(), name='password_reset_done'),
    path('reset/<uidb64>/<token>/', auth_views.PasswordResetConfirmView.as_view(), name='password_reset_confirm'),
    path('reset/done/', auth_views.PasswordResetCompleteView.as_view(), name='password_reset_complete'),
]