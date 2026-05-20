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
    api_reveal_credential_password,
    handler500,
    handler404,
    handler403,
    
)

urlpatterns = [
    # Page views
    path("", index, name="index"),
    path("index/", index, name="index"),
    path("login/", login,name="login"),
    path("cadastro/", cadastro,name="cadastro"),
    path("dashboard/", dashboard,name="dashboard"),
    path("treasury/", treasury,name="treasury"),
    path("garden/", garden,name="garden"),
    path("logout/", logout,name="logout"),
    # API - Credentials (Garden)
    path("api/passwords", api_credentials_router, name="api_credentials"),
    path("api/passwords/<int:credential_id>", api_credentials_router, name="api_credentials_detail"),
    path("api/passwords/<int:credential_id>/reveal", api_reveal_credential_password, name="api_credential_reveal"),
    # API - Treasury Expenses
    path("api/treasury/expenses", api_expenses_router, name="api_expenses"),
    path("api/treasury/expenses/<int:expense_id>", api_expenses_router, name="api_expenses_detail"),
    # API - Treasury Incomes
    path("api/treasury/incomes", api_incomes_router, name="api_incomes"),
    path("api/treasury/incomes/<int:income_id>", api_incomes_router, name="api_incomes_detail"),
    # API - Treasury Analytics
    path("api/treasury/analytics/summary", api_analytics_summary, name="api_analytics_summary"),
    path("api/treasury/analytics/by-method", api_analytics_by_method, name="api_analytics_by_method"),
    path("api/treasury/analytics/monthly", api_analytics_monthly, name="api_analytics_monthly"),
    path("api/treasury/analytics/download", api_analytics_download, name="api_analytics_download"),
    path("api/treasury/analytics/patrimony", api_analytics_patrimony, name="api_analytics_patrimony"),
    # Social Auth URLs
    # Sem isso a autenticação por redes sociais não funciona,não remova essa linha 
    # a não ser que queira remover a funcionalidade de autenticação por redes sociais.
    path('social/', include('social_django.urls', namespace='social')),

    # forgot password urls from django-contrib-auth
    path('password_reset/', auth_views.PasswordResetView.as_view( template_name='EmailReset.html' ), name='password_reset'),
    path('password_reset/done/', auth_views.PasswordResetDoneView.as_view( template_name='password_sucess_reset.html' ), name='password_reset_done'),
    path('reset/<uidb64>/<token>/', auth_views.PasswordResetConfirmView.as_view( template_name='define_password.html' ), name='password_reset_confirm'),
    path('reset/done/', auth_views.PasswordResetCompleteView.as_view( template_name='password_reset_complete.html' ), name='password_reset_complete'),

    # image renders:

    path('500erroteste', handler500, name='handler500'),
    path('404erroteste', handler404, name='handler404'),
    path('403erroteste', handler403, name='handler403'),

]