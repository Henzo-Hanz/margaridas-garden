from django.urls import path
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
    api_analytics_graph,
    # LoginView,
    # LogoutView,
    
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
    # passar income e expense id para o grafico, abre apenas o base, e o fundo 
    path("api/treasury/analytics/graph",api_analytics_graph, name="api_analytics_graph"),
    # Social Auth
    # path("social/", LoginView.as_view(), name="social_login"),
    # path("social/logout/", LogoutView.as_view(), name="social_logout"),

    # # Social Auth URLs
    # path("social/", include("social_django.urls", namespace="social")),
    # path("social/complete/", include("social_django.urls", namespace="social")),

    # undo this before fix the views login and logout
    # path("login/", LoginView.as_view(), name="login"),
    # path("logout/", LogoutView.as_view(), name="logout"),
]
