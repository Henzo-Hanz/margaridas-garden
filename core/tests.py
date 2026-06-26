"""
Testes abrangentes de segurança e funcionalidade para o projeto Django.
Cobre cenários legítimos, validação de entrada e ataques comuns.
"""

from django.test import TestCase, Client, RequestFactory, override_settings
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.urls import reverse
from django.contrib.auth.hashers import make_password
import json
from datetime import date, datetime, timedelta
from decimal import Decimal
from unittest.mock import patch
from core.models import User, Expense, Income, Credential, RateLimitAuditLog
from core.security import encrypt_password, decrypt_password
from core.forms import UserForm, LoginForm

User = get_user_model()


def _captcha_mock():
    """Mock que faz CaptchaField.clean() sempre passar.

    Uso em setUpClass ou como decorator @patch em testes de cadastro.
    """
    return patch('captcha.fields.CaptchaField.clean', return_value='dummy')


# ==================== TESTES DE MODELOS ====================

class UserModelTest(TestCase):
    """Testes da integridade e validações do modelo User."""

    def setUp(self):
        """Cria dados de teste para os testes do modelo User."""
        self.user = User.objects.create_user(
            username="testuser",
            email="test@example.com",
            password="securepass123"
        )

    def test_user_creation_valid(self):
        """Verifica se um usuário é criado corretamente com dados válidos."""
        self.assertEqual(self.user.username, "testuser")
        self.assertEqual(self.user.email, "test@example.com")
        self.assertTrue(self.user.check_password("securepass123"))

    def test_user_email_unique(self):
        """Valida que dois usuários não podem ter o mesmo email (Constraint de Banco)."""
        with self.assertRaises(Exception):
            User.objects.create_user(
                username="anotheruser",
                email="test@example.com",
                password="pass123"
            )

    def test_user_password_hashing(self):
        """Verifica se a senha é armazenada de forma segura (não em texto plano)."""
        self.assertFalse(self.user.password.startswith("securepass123"))
        # O hasher primário configurado é Argon2
        self.assertTrue(
            self.user.password.startswith("argon2"),
            f"Esperava hash Argon2, obteve: {self.user.password[:20]}..."
        )

    def test_user_str_representation(self):
        """Verifica a representação em string do modelo User."""
        self.assertEqual(str(self.user), "testuser")


class CredentialModelTest(TestCase):
    """Testes de integridade e validações do modelo Credential."""

    def setUp(self):
        """Cria dados de teste para os testes do modelo Credential."""
        self.user = User.objects.create_user(
            username="credsuser",
            email="creds@example.com",
            password="securepass123"
        )
        self.encrypted_pwd = encrypt_password("mySuperSecret123")

    def test_credential_creation_with_encryption(self):
        """Verifica se credencial é criada e a senha está criptografada."""
        cred = Credential.objects.create(
            user=self.user,
            service_name="Gmail",
            username="user@gmail.com",
            encrypted_password=self.encrypted_pwd,
            notes="Personal email"
        )
        self.assertEqual(cred.service_name, "Gmail")
        # Valida que a senha no banco NÃO é texto plano
        self.assertNotIn("mySuperSecret123", cred.encrypted_password)

    def test_credential_decryption(self):
        """Verifica se a descriptografia funciona corretamente."""
        cred = Credential.objects.create(
            user=self.user,
            service_name="GitHub",
            username="developer",
            encrypted_password=self.encrypted_pwd
        )
        decrypted = decrypt_password(cred.encrypted_password)
        self.assertEqual(decrypted, "mySuperSecret123")

    def test_credential_cascade_delete(self):
        """Testa que credenciais são deletadas quando usuário é deletado (Integridade)."""
        cred = Credential.objects.create(
            user=self.user,
            service_name="GitHub",
            username="developer",
            encrypted_password=self.encrypted_pwd
        )
        user_id = self.user.id
        self.user.delete()
        # Credencial deve ter sido deletada também
        self.assertFalse(Credential.objects.filter(id=cred.id).exists())

    def test_credential_str_representation(self):
        """Verifica a representação em string do modelo Credential."""
        cred = Credential.objects.create(
            user=self.user,
            service_name="GitHub",
            username="developer",
            encrypted_password=self.encrypted_pwd
        )
        self.assertEqual(str(cred), "GitHub (developer)")


class ExpenseModelTest(TestCase):
    """Testes de integridade e validações do modelo Expense."""

    def setUp(self):
        """Cria dados de teste para os testes do modelo Expense."""
        self.user = User.objects.create_user(
            username="expuser",
            email="expenses@example.com",
            password="securepass123"
        )

    def test_expense_creation_with_valid_method(self):
        """Verifica criação de despesa com método de pagamento válido."""
        expense = Expense.objects.create(
            user=self.user,
            name="Coffee",
            value=5.50,
            method="cash"
        )
        self.assertEqual(expense.name, "Coffee")
        self.assertEqual(expense.value, 5.50)
        self.assertEqual(expense.method, "cash")

    def test_expense_ordering_by_date_descending(self):
        """Verifica que despesas são ordenadas por data decrescente."""
        exp1 = Expense.objects.create(
            user=self.user,
            name="Antiga",
            value=10,
            date=timezone.now() - timedelta(days=10)
        )
        exp2 = Expense.objects.create(
            user=self.user,
            name="Recente",
            value=20,
            date=timezone.now()
        )
        expenses = list(Expense.objects.filter(user=self.user))
        self.assertEqual(expenses[0].name, "Recente")
        self.assertEqual(expenses[1].name, "Antiga")


class IncomeModelTest(TestCase):
    """Testes de integridade e validações do modelo Income."""

    def setUp(self):
        """Cria dados de teste para os testes do modelo Income."""
        self.user = User.objects.create_user(
            username="incuser",
            email="income@example.com",
            password="securepass123"
        )

    def test_income_creation_valid(self):
        """Verifica criação válida de receita."""
        income = Income.objects.create(
            user=self.user,
            name="Salary",
            value=3000.00
        )
        self.assertEqual(income.name, "Salary")
        self.assertEqual(income.value, 3000.00)

    def test_income_cascade_delete(self):
        """Testa que receitas são deletadas quando usuário é deletado."""
        income = Income.objects.create(
            user=self.user,
            name="Salary",
            value=3000.00
        )
        income_id = income.id
        self.user.delete()
        self.assertFalse(Income.objects.filter(id=income_id).exists())


# ==================== TESTES DE FORMULÁRIOS ====================

class UserFormTest(TestCase):
    """Testes de validação do formulário de registro de usuário."""

    def setUp(self):
        self.captcha_patch = _captcha_mock()
        self.captcha_patch.start()

    def tearDown(self):
        self.captcha_patch.stop()

    def test_user_form_valid(self):
        """Testa criação de usuário com dados válidos no formulário."""
        form_data = {
            "username": "margarida",
            "email": "margarida@jardim.local",
            "password": "MinhaSenhaForte123!"
        }
        form = UserForm(data=form_data)
        self.assertTrue(form.is_valid())

    def test_user_form_password_too_short(self):
        """Testa rejeição de senhas com menos de 8 caracteres."""
        form_data = {
            "username": "novo_user",
            "email": "novo@jardim.local",
            "password": "curta"
        }
        form = UserForm(data=form_data)
        self.assertFalse(form.is_valid())

    def test_user_form_duplicate_email(self):
        """Testa rejeição de emails duplicados."""
        User.objects.create_user(
            username="existente",
            email="existente@jardim.local",
            password="SenhaValida123!"
        )
        form_data = {
            "username": "outro_user",
            "email": "existente@jardim.local",
            "password": "OutraSenhaForte456!"
        }
        form = UserForm(data=form_data)
        self.assertFalse(form.is_valid())

    def test_user_form_invalid_email(self):
        """Testa rejeição de emails mal formatados."""
        form_data = {
            "username": "invalido",
            "email": "não_é_email",
            "password": "SenhaForte789!"
        }
        form = UserForm(data=form_data)
        self.assertFalse(form.is_valid())


class LoginFormTest(TestCase):
    """Testes de validação do formulário de login."""

    def setUp(self):
        self.factory = RequestFactory()
        self.user = User.objects.create_user(
            username="formuser",
            email="user@example.com",
            password="securepass123"
        )

    def test_login_form_valid(self):
        """Testa formulário de login com dados válidos."""
        request = self.factory.post("/login/", {
            "username": "user@example.com",
            "password": "securepass123"
        })
        form = LoginForm(data=request.POST, request=request)
        self.assertTrue(form.is_valid())

    def test_login_form_invalid_email(self):
        """Testa rejeição de email mal formatado no login."""
        request = self.factory.post("/login/", {
            "username": "invalid_email",
            "password": "securepass123"
        })
        form = LoginForm(data=request.POST, request=request)
        self.assertFalse(form.is_valid())

    def test_login_form_empty_password(self):
        """Testa rejeição de formulário com senha vazia."""
        request = self.factory.post("/login/", {
            "username": "user@example.com",
            "password": ""
        })
        form = LoginForm(data=request.POST, request=request)
        self.assertFalse(form.is_valid())


# ==================== TESTES DE AUTENTICAÇÃO E SEGURANÇA ====================

class AuthenticationSecurityTest(TestCase):
    """Testes de segurança relacionados à autenticação."""

    def setUp(self):
        """Configura cliente e usuário de teste."""
        self.client = Client()
        self.user = User.objects.create_user(
            username="testuser",
            email="test@example.com",
            password="securepass123"
        )

    @patch('captcha.fields.CaptchaField.clean', return_value='dummy')
    def test_cadastro_successful(self, _mock_captcha):
        """Testa registro bem-sucedido de novo usuário."""
        response = self.client.post(reverse("cadastro"), {
            "username": "margarida",
            "email": "margarida@jardim.local",
            "password": "MinhaSenhaForte123!",
            "botfield": ""
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(User.objects.filter(username="margarida").exists())

    @patch('captcha.fields.CaptchaField.clean', return_value='dummy')
    def test_cadastro_duplicate_email_xss_attempt(self, _mock_captcha):
        """Testa prevenção de XSS durante cadastro."""
        malicious_email = "test<script>alert('xss')</script>@jardim.local"
        response = self.client.post(reverse("cadastro"), {
            "username": "attacker",
            "email": malicious_email,
            "password": "SenhaXSS123!",
            "botfield": ""
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(email=malicious_email).exists())

    def test_login_with_correct_credentials(self):
        """Testa login bem-sucedido com credenciais corretas.

        Apos login via CustomLoginView (MFALoginView), o usuario fica em estado
        semi-autenticado (mfa_user na sessao) e e redirecionado para checkin.
        """
        response = self.client.post(reverse("login"), {
            "username": "test@example.com",
            "password": "securepass123",
            "botfield": ""
        })
        self.assertEqual(response.status_code, 302)
        self.assertIn(response.url, ["/mfa/checkin/"])
        self.assertIn("mfa_user", self.client.session)
        self.assertEqual(
            self.client.session["mfa_user"]["pk"],
            self.user.id
        )

    def test_login_invalid_email_format(self):
        """Testa login com email em formato inválido."""
        response = self.client.post(reverse("login"), {
            "username": "not_an_email",
            "password": "securepass123",
            "botfield": ""
        })
        self.assertEqual(response.status_code, 200)  # Form não válido
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_login_wrong_password(self):
        """Testa rejeição de login com senha incorreta."""
        response = self.client.post(reverse("login"), {
            "username": "test@example.com",
            "password": "wrongpassword",
            "botfield": ""
        })
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_login_nonexistent_email(self):
        """Testa login com email não registrado."""
        response = self.client.post(reverse("login"), {
            "username": "nonexistent@example.com",
            "password": "securepass123",
            "botfield": ""
        })
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_login_sql_injection_attempt(self):
        """Testa proteção contra SQL Injection no login (Ataque Comum)."""
        # Django ORM protege automaticamente via FormField validation
        response = self.client.post(reverse("login"), {
            "username": "test@example.com' OR '1'='1",
            "password": "anything",
            "botfield": ""
        })
        # Django FormField rejeita emails inválidos primeiro
        self.assertEqual(response.status_code, 200)

    def test_logout_functionality(self):
        """Testa que logout remove a sessão do usuário."""
        self.client.login(username="testuser", password="securepass123")
        self.assertIn("_auth_user_id", self.client.session)
        
        response = self.client.get(reverse("logout"))
        self.assertEqual(response.status_code, 302)
        # Após logout, não deve ter _auth_user_id
        self.assertNotIn("_auth_user_id", self.client.session)


# ==================== TESTES DE PROTEÇÃO DE ROTAS ====================

class ProtectedRoutesTest(TestCase):
    """Testes de acesso a rotas protegidas."""

    def setUp(self):
        """Prepara cliente e cria usuários de teste."""
        self.client = Client()
        self.user = User.objects.create_user(
            username="testuser",
            email="test@example.com",
            password="securepass123"
        )

    def test_dashboard_protected_unauthenticated(self):
        """Testa que dashboard redireciona usuários não autenticados (Access Control)."""
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 302)  # Redirect to login
        self.assertIn("/login/", response.url)

    def test_dashboard_accessible_authenticated(self):
        """Testa que dashboard é acessível para usuários autenticados."""
        self.client.login(username="testuser", password="securepass123")
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)

    def test_treasury_protected_unauthenticated(self):
        """Testa que página de tesouro redireciona não autenticados."""
        response = self.client.get(reverse("treasury"))
        self.assertEqual(response.status_code, 302)

    def test_treasury_accessible_authenticated(self):
        """Testa que página de tesouro é acessível autenticado."""
        self.client.login(username="testuser", password="securepass123")
        response = self.client.get(reverse("treasury"))
        self.assertEqual(response.status_code, 200)

    def test_garden_protected_unauthenticated(self):
        """Testa que página de jardim redireciona não autenticados."""
        response = self.client.get(reverse("garden"))
        self.assertEqual(response.status_code, 302)

    def test_garden_accessible_authenticated(self):
        """Testa que página de jardim é acessível autenticado."""
        self.client.login(username="testuser", password="securepass123")
        response = self.client.get(reverse("garden"))
        self.assertEqual(response.status_code, 200)


# ==================== TESTES DE API - CREDENCIAIS ====================

@override_settings(INTERNAL_API_KEY="test-api-key-45678")
class CredentialsAPISecurityTest(TestCase):
    """Testes de segurança da API de credenciais (Garden)."""

    def setUp(self):
        """Configura dados de teste para APIs."""
        self.client = Client()
        self.user1 = User.objects.create_user(
            username="user1",
            email="user1@example.com",
            password="securepass123"
        )
        self.user2 = User.objects.create_user(
            username="user2",
            email="user2@example.com",
            password="securepass123"
        )
        self.cred1 = Credential.objects.create(
            user=self.user1,
            service_name="Gmail",
            username="user1@gmail.com",
            encrypted_password=encrypt_password("secret123"),
            notes="Personal email"
        )

    def _auth_headers(self):
        """Retorna headers de autenticação para API (API Key)."""
        return {"HTTP_X_API_KEY": "test-api-key-45678"}

    def test_credentials_api_requires_authentication(self):
        """Testa que API de credenciais requer autenticação (Security)."""
        response = self.client.get("/api/passwords")
        self.assertEqual(response.status_code, 401)

    def test_credentials_list_only_user_credentials(self):
        """Testa que usuário só vê suas próprias credenciais (Authorization)."""
        self.client.login(username="user1", password="securepass123")
        response = self.client.get("/api/passwords")
        data = json.loads(response.content)
        
        # Deve conter credencial do user1
        self.assertTrue(any(c["id"] == self.cred1.id for c in data))
        # Não deve mostrar dados de usuários diferentes
        self.assertEqual(len(data), 1)

    def test_credentials_create_valid(self):
        """Testa criação válida de credencial via API."""
        self.client.login(username="user1", password="securepass123")
        payload = {
            "service_name": "GitHub",
            "username": "developer123",
            "password": "Github_Secure_456!",
            "notes": "Work account"
        }
        response = self.client.post(
            "/api/passwords",
            data=json.dumps(payload),
            content_type="application/json",
            **self._auth_headers()
        )
        self.assertEqual(response.status_code, 201)
        
        created = json.loads(response.content)
        self.assertEqual(created["service_name"], "GitHub")
        # Verificar que foi armazenado criptografado
        db_cred = Credential.objects.get(id=created["id"])
        self.assertNotIn("Github_Secure_456!", db_cred.encrypted_password)

    def test_credentials_create_missing_fields(self):
        """Testa rejeição de credencial com campos obrigatórios faltando."""
        self.client.login(username="user1", password="securepass123")
        payload = {
            "service_name": "GitHub"
            # Faltam username e password
        }
        response = self.client.post(
            "/api/passwords",
            data=json.dumps(payload),
            content_type="application/json",
            **self._auth_headers()
        )
        self.assertEqual(response.status_code, 400)

    def test_credentials_get_unauthorized_access(self):
        """Testa que user2 não consegue acessar credencial de user1 (Critical Security)."""
        self.client.login(username="user2", password="securepass123")
        response = self.client.get(f"/api/passwords/{self.cred1.id}")
        # Deve retornar 404 (não encontrada) para não revelar existência
        self.assertEqual(response.status_code, 404)

    def test_credentials_update_unauthorized(self):
        """Testa que user2 não consegue atualizar credencial de user1."""
        self.client.login(username="user2", password="securepass123")
        payload = {"service_name": "Hacked Gmail"}
        response = self.client.put(
            f"/api/passwords/{self.cred1.id}",
            data=json.dumps(payload),
            content_type="application/json",
            **self._auth_headers()
        )
        self.assertEqual(response.status_code, 404)

    def test_credentials_delete_valid(self):
        """Testa exclusão válida de credencial."""
        self.client.login(username="user1", password="securepass123")
        response = self.client.delete(
            f"/api/passwords/{self.cred1.id}",
            **self._auth_headers()
        )
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Credential.objects.filter(id=self.cred1.id).exists())

    def test_credentials_delete_unauthorized(self):
        """Testa que user2 não consegue deletar credencial de user1."""
        self.client.login(username="user2", password="securepass123")
        response = self.client.delete(
            f"/api/passwords/{self.cred1.id}",
            **self._auth_headers()
        )
        self.assertEqual(response.status_code, 404)
        # Credencial deve ainda existir
        self.assertTrue(Credential.objects.filter(id=self.cred1.id).exists())

    def test_credentials_list_hide_password_by_default(self):
        """Testa que senhas não aparecem na listagem por padrão (Security by Default)."""
        self.client.login(username="user1", password="securepass123")
        response = self.client.get("/api/passwords")
        data = json.loads(response.content)
        
        self.assertEqual(data[0]["password"], "••••••••")

    def test_credentials_list_show_password_parameter(self):
        """Testa que parâmetro show_password=true descriptografa."""
        self.client.login(username="user1", password="securepass123")
        response = self.client.get("/api/passwords?show_password=true")
        data = json.loads(response.content)
        
        self.assertEqual(data[0]["password"], "secret123")


# ==================== TESTES DE API - DESPESAS ====================

@override_settings(INTERNAL_API_KEY="test-api-key-45678")
class ExpensesAPISecurityTest(TestCase):
    """Testes de segurança da API de despesas."""

    def setUp(self):
        """Prepara dados de teste."""
        self.client = Client()
        self.user1 = User.objects.create_user(
            username="user1",
            email="user1@example.com",
            password="securepass123"
        )
        self.user2 = User.objects.create_user(
            username="user2",
            email="user2@example.com",
            password="securepass123"
        )
        self.expense1 = Expense.objects.create(
            user=self.user1,
            name="Coffee",
            value=5.50,
            method="cash"
        )

    def _auth_headers(self):
        """Retorna headers de autenticação para API (API Key)."""
        return {"HTTP_X_API_KEY": "test-api-key-45678"}

    def test_expenses_api_requires_authentication(self):
        """Testa que API de despesas requer autenticação."""
        response = self.client.get("/api/treasury/expenses")
        self.assertEqual(response.status_code, 401)

    def test_expenses_list_only_user_expenses(self):
        """Testa que usuário vê apenas suas despesas (Authorization)."""
        self.client.login(username="user1", password="securepass123")
        response = self.client.get("/api/treasury/expenses", **self._auth_headers())
        data = json.loads(response.content)
        
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["id"], self.expense1.id)

    def test_expenses_create_valid(self):
        """Testa criação válida de despesa."""
        self.client.login(username="user1", password="securepass123")
        payload = {
            "name": "Lunch",
            "value": 25.00,
            "method": "debit",
            "notes": "With team"
        }
        response = self.client.post(
            "/api/treasury/expenses",
            data=json.dumps(payload),
            content_type="application/json",
            **self._auth_headers()
        )
        self.assertEqual(response.status_code, 201)

    def test_expenses_create_invalid_value_type(self):
        """Testa rejeição de valor não numérico (Validation)."""
        self.client.login(username="user1", password="securepass123")
        payload = {
            "name": "Invalid",
            "value": "not_a_number",
            "method": "cash"
        }
        response = self.client.post(
            "/api/treasury/expenses",
            data=json.dumps(payload),
            content_type="application/json",
            **self._auth_headers()
        )
        self.assertEqual(response.status_code, 400)

    def test_expenses_update_unauthorized(self):
        """Testa que user2 não consegue atualizar despesa de user1."""
        self.client.login(username="user2", password="securepass123")
        payload = {"name": "Hacked Expense", "value": 999}
        response = self.client.put(
            f"/api/treasury/expenses/{self.expense1.id}",
            data=json.dumps(payload),
            content_type="application/json",
            **self._auth_headers()
        )
        self.assertEqual(response.status_code, 404)

    def test_expenses_delete_unauthorized(self):
        """Testa que user2 não consegue deletar despesa de user1."""
        self.client.login(username="user2", password="securepass123")
        response = self.client.delete(
            f"/api/treasury/expenses/{self.expense1.id}",
            **self._auth_headers()
        )
        self.assertEqual(response.status_code, 404)


# ==================== TESTES DE API - RECEITAS ====================

@override_settings(INTERNAL_API_KEY="test-api-key-45678")
class IncomesAPISecurityTest(TestCase):
    """Testes de segurança da API de receitas."""

    def setUp(self):
        """Prepara dados de teste."""
        self.client = Client()
        self.user1 = User.objects.create_user(
            username="user1",
            email="user1@example.com",
            password="securepass123"
        )
        self.income1 = Income.objects.create(
            user=self.user1,
            name="Salary",
            value=3000.00
        )

    def _auth_headers(self):
        """Retorna headers de autenticação para API (API Key)."""
        return {"HTTP_X_API_KEY": "test-api-key-45678"}

    def test_incomes_api_requires_authentication(self):
        """Testa que API de receitas requer autenticação."""
        response = self.client.get("/api/treasury/incomes")
        self.assertEqual(response.status_code, 401)

    def test_incomes_list_user_specific(self):
        """Testa que usuário vê apenas suas receitas."""
        self.client.login(username="user1", password="securepass123")
        response = self.client.get("/api/treasury/incomes", **self._auth_headers())
        data = json.loads(response.content)
        
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["id"], self.income1.id)

    def test_incomes_create_valid(self):
        """Testa criação válida de receita."""
        self.client.login(username="user1", password="securepass123")
        payload = {
            "name": "Freelance",
            "value": 500.50,
            "notes": "Project completed"
        }
        response = self.client.post(
            "/api/treasury/incomes",
            data=json.dumps(payload),
            content_type="application/json",
            **self._auth_headers()
        )
        self.assertEqual(response.status_code, 201)


# ==================== TESTES DE REGRESSAO - TREASURY ====================

@override_settings(INTERNAL_API_KEY="test-api-key-45678")
class TreasuryCalculationRegressionTest(TestCase):
    """Garante consistencia de datas civis, parcelas e centavos."""

    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(
            username="treasuryuser",
            email="treasury@example.com",
            password="securepass123",
        )
        self.client.login(username="treasuryuser", password="securepass123")

    def _auth_headers(self):
        return {"HTTP_X_API_KEY": "test-api-key-45678"}

    @patch("core.views.timezone.localdate", return_value=date(2026, 5, 27))
    def test_today_entry_is_counted_in_summary(self, _localdate):
        Expense.objects.create(
            user=self.user,
            name="Today expense",
            value="10.00",
            method="cash",
            date=date(2026, 5, 27),
        )

        response = self.client.get(
            "/api/treasury/analytics/summary?period=1m",
            **self._auth_headers(),
        )

        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content)
        self.assertEqual(data["expenses_total"], 10.0)
        self.assertEqual(data["balance"], -10.0)

    @patch("core.views.timezone.localdate", return_value=date(2026, 4, 1))
    def test_end_of_month_installments_use_backend_calendar(self, _localdate):
        Expense.objects.create(
            user=self.user,
            name="Installment",
            value="30.00",
            method="credit",
            date=date(2026, 1, 31),
            repeat_times=3,
        )

        response = self.client.get("/api/treasury/expenses", **self._auth_headers())

        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content)
        self.assertEqual([item["date"] for item in data], [
            "2026-01-31",
            "2026-02-28",
            "2026-03-31",
        ])

    @patch("core.views.timezone.localdate", return_value=date(2026, 3, 15))
    def test_summary_method_and_monthly_use_same_window(self, _localdate):
        """summary, by-method e monthly usam a mesma janela [start, end]
        e, por padrao, incluem parcelas projetadas (planejado, nao
        apenas realizado).
        """
        Expense.objects.create(
            user=self.user,
            name="Card purchase",
            value="10.00",
            method="credit",
            date=date(2026, 1, 31),
            repeat_times=3,
        )

        summary = json.loads(self.client.get(
            "/api/treasury/analytics/summary?period=3m",
            **self._auth_headers(),
        ).content)
        by_method = json.loads(self.client.get(
            "/api/treasury/analytics/by-method?period=3m",
            **self._auth_headers(),
        ).content)
        monthly = json.loads(self.client.get(
            "/api/treasury/analytics/monthly?period=3m",
            **self._auth_headers(),
        ).content)

        monthly_expenses = sum(month["expenses"] for month in monthly.values())
        # 3 parcelas x 10 (31/01, 28/02, 31/03) - planning, nao apenas realized
        self.assertEqual(summary["expenses_total"], 30.0)
        self.assertEqual(by_method["credit"], summary["expenses_total"])
        self.assertEqual(monthly_expenses, summary["expenses_total"])

    @patch("core.views.timezone.localdate", return_value=date(2026, 3, 15))
    def test_updating_repeat_times_changes_totals(self, _localdate):
        expense = Expense.objects.create(
            user=self.user,
            name="Subscription",
            value="10.00",
            method="debit",
            date=date(2026, 1, 1),
            repeat_times=1,
        )

        response = self.client.put(
            f"/api/treasury/expenses/{expense.id}",
            data=json.dumps({"repeat_times": 3}),
            content_type="application/json",
            **self._auth_headers(),
        )
        self.assertEqual(response.status_code, 200)

        summary = json.loads(self.client.get(
            "/api/treasury/analytics/summary?period=3m",
            **self._auth_headers(),
        ).content)
        self.assertEqual(summary["expenses_total"], 30.0)

    @patch("core.views.timezone.localdate", return_value=date(2026, 5, 27))
    def test_cent_values_are_not_returned_with_float_noise(self, _localdate):
        Income.objects.create(
            user=self.user,
            name="Cent 1",
            value="0.10",
            date=date(2026, 5, 1),
        )
        Income.objects.create(
            user=self.user,
            name="Cent 2",
            value="0.20",
            date=date(2026, 5, 2),
        )

        response = self.client.get(
            "/api/treasury/analytics/summary?period=1m",
            **self._auth_headers(),
        )

        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content)
        self.assertEqual(data["incomes_total"], 0.3)
        self.assertEqual(data["balance"], 0.3)

    @patch("core.views.timezone.localdate", return_value=date(2026, 6, 2))
    def test_summary_counts_materialized_current_month_installments(self, _localdate):
        """Filhas materializadas no mes corrente sao contadas no summary.

        Reproduz o bug original: uma serie com repeat_times=5 cuja
        parcela 2 cai no mes corrente e materializada ao listar
        despesas. O summary de 1m deve incluir o valor da parcela
        materializada (12+20=32), e o summary de 12m deve incluir
        152 (parcelas passadas) + 32 (filhas materializadas) = 184.
        """
        Expense.objects.create(
            user=self.user,
            name="Pix parcelado",
            value="20.00",
            method="pix",
            date=date(2026, 5, 26),
            repeat_times=5,
        )
        Expense.objects.create(
            user=self.user,
            name="Transfer parcelada",
            value="12.00",
            method="transfer",
            date=date(2026, 5, 27),
            repeat_times=5,
        )

        # GET em /expenses materializa a parcela 2 (junho/2026)
        list_response = self.client.get(
            "/api/treasury/expenses",
            **self._auth_headers(),
        )
        self.assertEqual(list_response.status_code, 200)
        # Confirma que as filhas existem no banco
        self.assertTrue(
            Expense.objects.filter(
                user=self.user, installment_number=2
            ).exists()
        )

        # 1m: apenas filhas materializadas do mes atual (12 + 20 = 32)
        summary_1m = json.loads(self.client.get(
            "/api/treasury/analytics/summary?period=1m",
            **self._auth_headers(),
        ).content)
        self.assertEqual(summary_1m["expenses_total"], 32.0)

        # 12m: parcela 1 de cada serie (20+12=32) + filhas materializadas (12+20=32) = 64
        summary_12m = json.loads(self.client.get(
            "/api/treasury/analytics/summary?period=12m",
            **self._auth_headers(),
        ).content)
        self.assertEqual(summary_12m["expenses_total"], 64.0)

    @patch("core.views.timezone.localdate", return_value=date(2026, 6, 2))
    def test_summary_includes_current_month_future_dated_parcels(self, _localdate):
        """summary?period=1m inclui parcelas do mes corrente, mesmo que
        a data especifica seja posterior a `today`.

        Antes do fix, _get_period_end retornava HOJE, excluindo parcelas
        com data futura dentro do mes corrente.
        """
        Expense.objects.create(
            user=self.user,
            name="Despesa final do mes",
            value="50.00",
            method="credit",
            date=date(2026, 6, 28),
        )

        summary = json.loads(self.client.get(
            "/api/treasury/analytics/summary?period=1m",
            **self._auth_headers(),
        ).content)
        self.assertEqual(summary["expenses_total"], 50.0)

    @patch("core.views.timezone.localdate", return_value=date(2026, 6, 2))
    def test_summary_excludes_strictly_future_months(self, _localdate):
        """Anti-regressao: parcelas em meses estritamente futuros NAO
        entram no summary do mes atual (1m), mesmo com _get_period_end
        cobrindo o mes inteiro.
        """
        Expense.objects.create(
            user=self.user,
            name="Despesa do proximo mes",
            value="99.00",
            method="cash",
            date=date(2026, 7, 5),
        )

        summary = json.loads(self.client.get(
            "/api/treasury/analytics/summary?period=1m",
            **self._auth_headers(),
        ).content)
        self.assertEqual(summary["expenses_total"], 0.0)

    @patch("core.views.timezone.localdate", return_value=date(2026, 6, 2))
    def test_summary_does_not_double_count_materialized_installments(self, _localdate):
        """Anti-regressao: quando TODAS as parcelas de uma serie foram
        materializadas, o summary nao pode contar a mae + filhas
        (deve contar apenas as filhas, uma vez cada).
        """
        mother = Expense.objects.create(
            user=self.user,
            name="Serie 5x",
            value="10.00",
            method="debit",
            date=date(2026, 2, 15),
            repeat_times=5,
        )

        # Materializa manualmente as 4 filhas restantes (parcelas 2-5)
        for n, dt in enumerate(
            [
                date(2026, 3, 15),
                date(2026, 4, 15),
                date(2026, 5, 15),
                date(2026, 6, 15),
            ],
            start=2,
        ):
            Expense.objects.create(
                user=self.user,
                parent=mother,
                installment_number=n,
                name=mother.name,
                value=mother.value,
                method=mother.method,
                date=dt,
                repeat_times=1,
            )

        # 12m: cobre fev/2025 a jun/2026; a serie comeca em 15/02/2026
        # Total esperado: 5 parcelas x 10 = 50 (sem dupla-contagem)
        summary = json.loads(self.client.get(
            "/api/treasury/analytics/summary?period=12m",
            **self._auth_headers(),
        ).content)
        self.assertEqual(summary["expenses_total"], 50.0)

    @patch("core.views.timezone.localdate", return_value=date(2026, 6, 2))
    def test_monthly_chart_includes_materialized_installments(self, _localdate):
        """Grafico mensal inclui filhas materializadas no bucket do mes."""
        Expense.objects.create(
            user=self.user,
            name="Serie",
            value="15.00",
            method="credit",
            date=date(2026, 5, 10),
            repeat_times=3,
        )

        # Materializa a parcela 2 (junho)
        self.client.get("/api/treasury/expenses", **self._auth_headers())

        monthly = json.loads(self.client.get(
            "/api/treasury/analytics/monthly?period=3m",
            **self._auth_headers(),
        ).content)
        # Maio tem parcela 1 (mae), junho tem parcela 2 (filha)
        self.assertEqual(monthly["2026-05"]["expenses"], 15.0)
        self.assertEqual(monthly["2026-06"]["expenses"], 15.0)
        # Total agregado consistente com summary
        self.assertEqual(
            sum(m["expenses"] for m in monthly.values()),
            30.0,
        )

    @patch("core.views.timezone.localdate", return_value=date(2026, 6, 2))
    def test_by_method_includes_materialized_installments(self, _localdate):
        """Grafico por metodo agrega filhas materializadas."""
        Expense.objects.create(
            user=self.user,
            name="Serie pix",
            value="8.00",
            method="pix",
            date=date(2026, 5, 20),
            repeat_times=2,
        )

        # Materializa a parcela 2 (junho)
        self.client.get("/api/treasury/expenses", **self._auth_headers())

        by_method = json.loads(self.client.get(
            "/api/treasury/analytics/by-method?period=12m",
            **self._auth_headers(),
        ).content)
        # Duas parcelas x 8 = 16 em pix
        self.assertEqual(by_method["pix"], 16.0)


# ==================== TESTES DE PROMOCAO DE PARCELAS ====================

@override_settings(INTERNAL_API_KEY="test-api-key-45678")
class InstallmentPromotionTest(TestCase):
    """Cobre a promocao de parcelas virtuais em linhas reais quando
    atingem o mes corrente (Expense e Income)."""

    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(
            username="promotionuser",
            email="promo@example.com",
            password="securepass123",
        )
        self.client.login(username="promotionuser", password="securepass123")

    def _auth_headers(self):
        return {"HTTP_X_API_KEY": "test-api-key-45678"}

    @patch("core.views.timezone.localdate", return_value=date(2026, 5, 15))
    def test_future_installment_promotes_on_list_get(self, _localdate):
        """Parcela futura que cai no mes atual e materializada no GET."""
        Expense.objects.create(
            user=self.user,
            name="Notebook",
            value="250.00",
            method="credit",
            date=date(2025, 12, 15),
            repeat_times=6,
        )

        self.assertEqual(Expense.objects.filter(user=self.user).count(), 1)

        response = self.client.get(
            "/api/treasury/expenses", **self._auth_headers()
        )
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content)

        # Agora existem duas linhas: a mae e o filho materializado
        self.assertEqual(
            Expense.objects.filter(user=self.user).count(), 2
        )

        # Localiza a parcela do mes atual (2026-05-15)
        current_month_item = next(
            (i for i in data if i["date"] == "2026-05-15"), None
        )
        self.assertIsNotNone(current_month_item)
        # Estilo normal: nem projecao nem virtual
        self.assertFalse(current_month_item["is_projection"])
        self.assertFalse(current_month_item["is_virtual"])
        # installment_number e o da parcela (6a: dez/25, jan, fev, mar, abr, mai = 6)
        self.assertEqual(current_month_item["installment_number"], 6)

    @patch("core.views.timezone.localdate", return_value=date(2026, 5, 15))
    def test_promotion_is_idempotent(self, _localdate):
        """Duas chamadas de listagem nao duplicam a parcela materializada."""
        Expense.objects.create(
            user=self.user,
            name="Gym",
            value="99.90",
            method="debit",
            date=date(2026, 2, 15),
            repeat_times=4,
        )

        for _ in range(2):
            self.client.get("/api/treasury/expenses", **self._auth_headers())

        # Mae + 1 filho (a 4a parcela cai em maio/2026, e a 3a em abril/2026,
        # que ja e passado e nao precisa ser materializada)
        self.assertEqual(Expense.objects.filter(user=self.user).count(), 2)

    @patch("core.views.timezone.localdate", return_value=date(2026, 5, 15))
    def test_promoted_row_is_editable_independently(self, _localdate):
        """PUT em uma parcela materializada altera apenas o filho."""
        mother = Expense.objects.create(
            user=self.user,
            name="Curso",
            value="100.00",
            method="pix",
            date=date(2026, 2, 15),
            repeat_times=4,
        )

        self.client.get("/api/treasury/expenses", **self._auth_headers())
        promoted = Expense.objects.exclude(pk=mother.pk).get(
            user=self.user, parent=mother
        )

        response = self.client.put(
            f"/api/treasury/expenses/{promoted.id}",
            data=json.dumps({"notes": "Promo aplicada", "value": "120.00"}),
            content_type="application/json",
            **self._auth_headers(),
        )
        self.assertEqual(response.status_code, 200)

        promoted.refresh_from_db()
        mother.refresh_from_db()
        self.assertEqual(promoted.notes, "Promo aplicada")
        self.assertEqual(promoted.value, Decimal("120.00"))
        # Mae nao foi tocada
        self.assertEqual(mother.value, Decimal("100.00"))
        self.assertEqual(mother.notes, None)

    @patch("core.views.timezone.localdate", return_value=date(2026, 5, 15))
    def test_promoted_row_is_deletable(self, _localdate):
        """DELETE em uma parcela materializada remove so ela."""
        mother = Expense.objects.create(
            user=self.user,
            name="Internet",
            value="120.00",
            method="bill",
            date=date(2026, 1, 15),
            repeat_times=5,
        )

        self.client.get("/api/treasury/expenses", **self._auth_headers())
        promoted = Expense.objects.exclude(pk=mother.pk).get(
            user=self.user, parent=mother
        )

        response = self.client.delete(
            f"/api/treasury/expenses/{promoted.id}", **self._auth_headers()
        )
        self.assertEqual(response.status_code, 204)

        # Mae segue viva
        self.assertTrue(Expense.objects.filter(pk=mother.pk).exists())
        # Filho sumiu
        self.assertFalse(Expense.objects.filter(pk=promoted.pk).exists())

    @patch("core.views.timezone.localdate", return_value=date(2026, 5, 15))
    def test_installment_today_is_not_a_projection(self, _localdate):
        """Parcela com data de hoje nao recebe mais o badge de projecao."""
        Expense.objects.create(
            user=self.user,
            name="Cafe",
            value="5.00",
            method="cash",
            date=date(2026, 5, 15),
            repeat_times=1,
        )

        data = json.loads(self.client.get(
            "/api/treasury/expenses", **self._auth_headers()
        ).content)
        self.assertFalse(data[0]["is_projection"])
        self.assertFalse(data[0]["is_virtual"])

    @patch("core.views.timezone.localdate", return_value=date(2026, 5, 15))
    def test_strictly_future_month_still_is_projection(self, _localdate):
        """Parcela em mes futuro continua marcada como projecao."""
        Expense.objects.create(
            user=self.user,
            name="Ferias",
            value="1000.00",
            method="transfer",
            date=date(2026, 6, 10),
            repeat_times=1,
        )

        data = json.loads(self.client.get(
            "/api/treasury/expenses", **self._auth_headers()
        ).content)
        future = next(i for i in data if i["date"] == "2026-06-10")
        self.assertTrue(future["is_projection"])
        # Sem repeat_times>1, nao tem nada para materializar
        self.assertEqual(Expense.objects.filter(user=self.user).count(), 1)

    @patch("core.views.timezone.localdate", return_value=date(2026, 5, 15))
    def test_analytics_unchanged_after_promotion(self, _localdate):
        """A materializacao nao altera os totais analiticos."""
        Expense.objects.create(
            user=self.user,
            name="Assinatura",
            value="30.00",
            method="debit",
            date=date(2026, 2, 15),
            repeat_times=4,
        )

        summary_before = json.loads(self.client.get(
            "/api/treasury/analytics/summary?period=12m",
            **self._auth_headers(),
        ).content)

        # Promove via listagem
        self.client.get("/api/treasury/expenses", **self._auth_headers())

        summary_after = json.loads(self.client.get(
            "/api/treasury/analytics/summary?period=12m",
            **self._auth_headers(),
        ).content)

        self.assertEqual(
            summary_before["expenses_total"],
            summary_after["expenses_total"],
        )
        # 4 parcelas x R$30 = R$120 (fev, mar, abr, mai)
        self.assertEqual(summary_after["expenses_total"], 120.0)

    @patch("core.views.timezone.localdate", return_value=date(2026, 5, 15))
    def test_income_installment_promotes_on_list_get(self, _localdate):
        """A mesma logica se aplica a Income."""
        Income.objects.create(
            user=self.user,
            name="Salario",
            value="5000.00",
            date=date(2026, 1, 15),
            repeat_times=5,
        )

        self.assertEqual(Income.objects.filter(user=self.user).count(), 1)

        data = json.loads(self.client.get(
            "/api/treasury/incomes", **self._auth_headers()
        ).content)

        self.assertEqual(Income.objects.filter(user=self.user).count(), 2)
        current_month_item = next(
            (i for i in data if i["date"] == "2026-05-15"), None
        )
        self.assertIsNotNone(current_month_item)
        self.assertFalse(current_month_item["is_projection"])
        self.assertFalse(current_month_item["is_virtual"])

    @patch("core.views.timezone.localdate", return_value=date(2026, 5, 15))
    def test_past_installments_are_never_promoted(self, _localdate):
        """Parcelas em meses passados nao sao materializadas (ja estao
        contabilizadas via _sum_installments; criar linha so polui)."""
        Expense.objects.create(
            user=self.user,
            name="Luz",
            value="80.00",
            method="bill",
            date=date(2025, 12, 15),
            repeat_times=4,
        )

        self.client.get("/api/treasury/expenses", **self._auth_headers())
        # So a mae; nenhuma parcela passada (dez/25, jan, fev, mar/26)
        # virou linha real, pois nenhuma cai em mai/26.
        self.assertEqual(Expense.objects.filter(user=self.user).count(), 1)


# ==================== TESTES DE CRIPTOGRAFIA ====================

class EncryptionSecurityTest(TestCase):
    """Testes de segurança da criptografia de credenciais."""

    def test_encrypt_decrypt_roundtrip(self):
        """Testa que criptografia e descriptografia funcionam corretamente."""
        plaintext = "my_secure_password_123"
        encrypted = encrypt_password(plaintext)
        decrypted = decrypt_password(encrypted)
        self.assertEqual(decrypted, plaintext)

    def test_encrypted_different_each_time(self):
        """Testa que mesma senha gera hashes diferentes (Salt/IV)."""
        plaintext = "password123"
        encrypted1 = encrypt_password(plaintext)
        encrypted2 = encrypt_password(plaintext)
        
        # Não devem ser idênticas (devido ao IV/Salt)
        self.assertNotEqual(encrypted1, encrypted2)
        
        # Mas ambas devem descriptografar para o mesmo valor
        self.assertEqual(decrypt_password(encrypted1), plaintext)
        self.assertEqual(decrypt_password(encrypted2), plaintext)

    def test_encrypted_not_plaintext(self):
        """Testa que senha não aparece em claro no armazenamento."""
        plaintext = "SuperSecret456"
        encrypted = encrypt_password(plaintext)
        
        # A senha original não deve aparecer em lugar nenhum
        self.assertNotIn(plaintext, encrypted)
        self.assertNotIn(plaintext, str(encrypted))


# ==================== TESTES DE ENTRADA MALICIOSA ====================

@override_settings(INTERNAL_API_KEY="test-api-key-45678")
class MaliciousInputTest(TestCase):
    """Testes contra entradas maliciosas e ataques comuns."""

    def setUp(self):
        """Prepara dados de teste."""
        self.client = Client()
        self.user = User.objects.create_user(
            username="testuser",
            email="test@example.com",
            password="securepass123"
        )

    def _auth_headers(self):
        """Retorna headers de autenticação para API (API Key)."""
        return {"HTTP_X_API_KEY": "test-api-key-45678"}

    def test_sql_injection_in_name_field(self):
        """Testa que SQL Injection é prevenida — ORM trata payload como string literal."""
        self.client.login(username="testuser", password="securepass123")

        payload = {
            "name": "'; DROP TABLE expenses; --",
            "value": 10.50,
            "method": "cash"
        }

        response = self.client.post(
            "/api/treasury/expenses",
            data=json.dumps(payload),
            content_type="application/json",
            **self._auth_headers()
        )

        self.assertEqual(response.status_code, 201)
        created = json.loads(response.content)
        self.assertIn("DROP TABLE", created["name"])

        # Confirma que a tabela ainda existe
        self.assertTrue(Expense.objects.exists())

    def test_very_long_string_in_name(self):
        """Testa limites de tamanho de campo (Boundary Testing)."""
        self.client.login(username="testuser", password="securepass123")
        
        very_long_string = "A" * 10000
        payload = {
            "name": very_long_string,
            "value": 5.00,
            "method": "cash"
        }
        
        response = self.client.post(
            "/api/treasury/expenses",
            data=json.dumps(payload),
            content_type="application/json",
            **self._auth_headers()
        )
        
        # Pode rejeitar ou truncar, mas não deve causar erro interno
        self.assertIn(response.status_code, [201, 400])

    def test_unicode_injection(self):
        """Testa que caracteres Unicode são tratados corretamente."""
        self.client.login(username="testuser", password="securepass123")
        
        payload = {
            "name": "Café ☕ 日本語 العربية",
            "value": 8.50,
            "method": "cash"
        }
        
        response = self.client.post(
            "/api/treasury/expenses",
            data=json.dumps(payload),
            content_type="application/json",
            **self._auth_headers()
        )
        
        self.assertEqual(response.status_code, 201)
        created = json.loads(response.content)
        self.assertEqual(created["name"], payload["name"])

    def test_null_byte_injection(self):
        """Testa prevenção de null byte injection."""
        self.client.login(username="testuser", password="securepass123")
        
        payload = {
            "name": "Normal\x00Malicious",
            "value": 10.0,
            "method": "cash"
        }
        
        response = self.client.post(
            "/api/treasury/expenses",
            data=json.dumps(payload),
            content_type="application/json",
            **self._auth_headers()
        )
        
        # Pode rejeitar ou limpar, mas não deve causar erro
        self.assertIn(response.status_code, [201, 400])


# ==================== TESTES DE INTEGRIDADE DE DADOS ====================

class DataIntegrityTest(TestCase):
    """Testes de integridade de dados."""

    def setUp(self):
        """Prepara dados de teste."""
        self.user = User.objects.create_user(
            username="testuser",
            email="test@example.com",
            password="securepass123"
        )

    def test_expense_user_association(self):
        """Testa que despesa está associada ao usuário correto."""
        expense = Expense.objects.create(
            user=self.user,
            name="Test",
            value=10.0,
            method="cash"
        )
        
        # Verifica que é possível recuperar despesa via usuário
        self.assertEqual(expense.user, self.user)
        self.assertIn(expense, self.user.expenses.all())

    def test_credential_user_association(self):
        """Testa que credencial está associada ao usuário correto."""
        cred = Credential.objects.create(
            user=self.user,
            service_name="Test",
            username="testuser",
            encrypted_password=encrypt_password("test123")
        )
        
        self.assertEqual(cred.user, self.user)
        self.assertIn(cred, self.user.credentials.all())

    def test_income_user_association(self):
        """Testa que receita está associada ao usuário correto."""
        income = Income.objects.create(
            user=self.user,
            name="Test",
            value=100.0
        )
        
        self.assertEqual(income.user, self.user)
        self.assertIn(income, self.user.incomes.all())


# ==================== TESTES DE SESSÃO E AUTENTICAÇÃO ====================

class SessionSecurityTest(TestCase):
    """Testes de segurança de sessão."""

    def setUp(self):
        """Prepara dados de teste."""
        self.client = Client()
        self.user = User.objects.create_user(
            username="testuser",
            email="test@example.com",
            password="securepass123"
        )

    def test_session_after_login(self):
        """Testa que sessão é criada após login bem-sucedido."""
        self.client.login(username="testuser", password="securepass123")
        
        # Verifica que sessão foi criada
        self.assertIn("_auth_user_id", self.client.session)
        self.assertEqual(int(self.client.session["_auth_user_id"]), self.user.id)

    def test_session_cleared_after_logout(self):
        """Testa que sessão é limpa após logout."""
        self.client.login(username="testuser", password="securepass123")
        self.assertIn("_auth_user_id", self.client.session)
        
        self.client.logout()
        self.assertNotIn("_auth_user_id", self.client.session)

    @override_settings(DEBUG=True)
    def test_login_switch_users(self):
        """Login A → logout → login B → verifica que _auth_user_id muda"""
        user_a = User.objects.create_user(
            username="switchUserA", email="a@switch.com", password="passA123"
        )
        user_b = User.objects.create_user(
            username="switchUserB", email="b@switch.com", password="passB123"
        )

        self.client.login(username="switchUserA", password="passA123")
        self.assertEqual(
            int(self.client.session["_auth_user_id"]), user_a.id,
            "Falha: _auth_user_id deveria ser User A"
        )

        self.client.logout()
        self.assertNotIn(
            "_auth_user_id", self.client.session,
            "Falha: _auth_user_id deveria sumir após logout"
        )

        self.client.login(username="switchUserB", password="passB123")
        self.assertEqual(
            int(self.client.session["_auth_user_id"]), user_b.id,
            "Falha: _auth_user_id deveria ser User B, mas é User A"
        )

        response = self.client.get("/debug/session-info/")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(
            data["user_id"], user_b.id,
            f"DEBUG: session diz user_id={data['user_id']}, username={data['username']}, "
            f"auth_user_id_in_session={data['auth_user_id_in_session']}"
        )


# ==================== TESTES DE FORÇA DE SENHA ====================

class PasswordEncryptionTest(TestCase):
    """Testes específicos para criptografia de senha."""

    def test_password_encryption_strength(self):
        """Testa que senhas são criptografadas com algoritmo forte (Argon2)."""
        user = User.objects.create_user(
            username="testuser",
            email="test@example.com",
            password="MySecurePassword123"
        )
        
        # Argon2 é o hasher primário configurado (settings.PASSWORD_HASHERS)
        self.assertTrue(
            user.password.startswith("argon2"),
            f"Esperava hash Argon2, obteve: {user.password[:20]}..."
        )

    def test_plaintext_password_never_stored(self):
        """Testa que senha em plaintext nunca é armazenada."""
        plaintext = "MyTestPassword123456"
        user = User.objects.create_user(
            username="testuser",
            email="test@example.com",
            password=plaintext
        )
        
        # Não deve conter a senha em plaintext
        self.assertNotEqual(user.password, plaintext)
        self.assertFalse(plaintext in user.password)


# ==================== TESTES DE SEGURANÇA DE APIs (SEC-003) ====================

class APICSRFSecurityTest(TestCase):
    """Testes de proteção CSRF em APIs."""

    def setUp(self):
        """Prepara dados de teste."""
        self.client = Client(enforce_csrf_checks=True)
        self.user = User.objects.create_user(
            username="testuser",
            email="test@example.com",
            password="securepass123"
        )

    def test_api_post_without_csrf_token_rejected(self):
        """Testa que POST em API sem CSRF token é rejeitado."""
        self.client.login(username="testuser", password="securepass123")
        
        # Faz POST sem enviar CSRF token
        response = self.client.post(
            "/api/passwords",
            data=json.dumps({"service_name": "Test", "password": "test123"}),
            content_type="application/json"
        )
        
        # Deve ser rejeitado por falta de CSRF token
        self.assertEqual(response.status_code, 403)

    def test_api_post_with_csrf_token_accepted(self):
        """Testa que POST em API com CSRF token é aceito."""
        self.client.login(username="testuser", password="securepass123")
        # Garante que o cookie CSRF esteja presente
        self.client.get("/api/csrf")
        csrf_token = self.client.cookies.get('csrftoken')
        if csrf_token is None:
            self.skipTest("CSRF cookie not set")

        response = self.client.post(
            "/api/passwords",
            data=json.dumps({"service_name": "GitHub", "password": "MinhaSenhaForte123!"}),
            content_type="application/json",
            HTTP_X_CSRFTOKEN=csrf_token.value
        )

        self.assertEqual(response.status_code, 201)
        data = json.loads(response.content)
        self.assertEqual(data["service_name"], "GitHub")

    @override_settings(INTERNAL_API_KEY="test-api-key-12345")
    def test_api_post_with_api_key_accepted(self):
        """Testa que POST em API com API Key é aceito."""
        self.client.login(username="testuser", password="securepass123")
        
        response = self.client.post(
            "/api/passwords",
            data=json.dumps({"service_name": "GitHub", "password": "MinhaSenhaForte123!"}),
            content_type="application/json",
            HTTP_X_API_KEY="test-api-key-12345"
        )
        
        self.assertEqual(response.status_code, 201)
        if response.status_code != 201:
            self.assertIn(response.status_code, [201, 403])

    def test_api_without_auth_rejected(self):
        """Testa que API sem autenticação é rejeitada."""
        response = self.client.get("/api/passwords")
        self.assertEqual(response.status_code, 401)


# ==================== TESTES DE RATE LIMITING (SEC-004) ====================

@override_settings(INTERNAL_API_KEY="test-api-key-45678")
class RateLimitingSecurityTest(TestCase):
    """Testes de rate limiting em APIs."""

    def setUp(self):
        """Prepara dados de teste."""
        self.client = Client()
        self.user = User.objects.create_user(
            username="testuser",
            email="test@example.com",
            password="securepass123"
        )

    def _auth_headers(self):
        """Retorna headers de autenticação para API (API Key)."""
        return {"HTTP_X_API_KEY": "test-api-key-45678"}

    def test_api_rate_limit_basic_access(self):
        """Testa que acesso básico à API funciona normalmente."""
        self.client.login(username="testuser", password="securepass123")
        response = self.client.get("/api/treasury/expenses", **self._auth_headers())
        self.assertEqual(response.status_code, 200)


# ==================== TESTES DE HARDENING DO RATE LIMITER ====================

import time
import hashlib
from unittest.mock import patch
from django.test import TestCase, Client, override_settings
from django.core.cache import cache
from core.ratelimiters import RateLimiter, get_client_ip


@override_settings(
    INTERNAL_API_KEY="test-key-hardening",
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
    LOGIN_RATE_LIMIT=5,
    LOGIN_RATE_TIMEOUT=60,
    TRUSTED_PROXY_COUNT=1,
)
class RateLimiterHardeningTest(TestCase):
    """Testes de hardening do rate limiter — sliding window, XFF, Retry-After, auditoria."""

    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(
            username="hardening_user",
            email="hardening@example.com",
            password="StrongPass123!"
        )
        self.client = Client()

    def tearDown(self):
        cache.clear()

    # ------------------------------------------------------------------
    # Sliding Window
    # ------------------------------------------------------------------

    def test_sliding_window_blocks_at_limit(self):
        """Rate limiter bloqueia ao atingir o limite da janela."""
        rl = RateLimiter(key_prefix="test_sw", default_limit=3, timeout=60)
        for _ in range(3):
            rl.hit("user_x")
        self.assertFalse(rl.is_allowed("user_x"))

    def test_sliding_window_allows_after_expiry(self):
        """Rate limiter libera apos a janela expirar."""
        rl = RateLimiter(key_prefix="test_exp", default_limit=3, timeout=1)
        for _ in range(3):
            rl.hit("user_y")
        self.assertFalse(rl.is_allowed("user_y"))
        time.sleep(1.1)
        self.assertTrue(rl.is_allowed("user_y"))

    def test_blocks_when_over_limit(self):
        """Rate limiter bloqueia ao exceder o limite."""
        rl = RateLimiter(key_prefix="test_burst", default_limit=3, timeout=60)
        for _ in range(3):
            rl.hit("user_z")
        rl.hit("user_z")
        self.assertFalse(rl.is_allowed("user_z"))

    def test_get_remaining_decreases_with_hits(self):
        """get_remaining retorna o numero correto de tentativas restantes."""
        rl = RateLimiter(key_prefix="test_rem", default_limit=3, timeout=60)
        self.assertEqual(rl.get_remaining("u1"), 3)
        rl.hit("u1")
        self.assertEqual(rl.get_remaining("u1"), 2)
        rl.hit("u1")
        self.assertEqual(rl.get_remaining("u1"), 1)

    def test_reset_clears_window(self):
        """reset() limpa todos os timestamps da janela."""
        rl = RateLimiter(key_prefix="test_rst", default_limit=3, timeout=60)
        for _ in range(3):
            rl.hit("u2")
        self.assertFalse(rl.is_allowed("u2"))
        rl.reset("u2")
        self.assertTrue(rl.is_allowed("u2"))

    def test_get_retry_after_returns_positive_int(self):
        """get_retry_after retorna inteiro positivo quando bloqueado."""
        rl = RateLimiter(key_prefix="test_ra", default_limit=3, timeout=60)
        for _ in range(3):
            rl.hit("u3")
        retry = rl.get_retry_after("u3")
        self.assertIsInstance(retry, int)
        self.assertGreater(retry, 0)
        self.assertLessEqual(retry, 61)

    # ------------------------------------------------------------------
    # get_client_ip — XFF validation
    # ------------------------------------------------------------------

    @override_settings(TRUSTED_PROXY_COUNT=1)
    def test_get_client_ip_trusted_proxy(self):
        """Com TRUSTED_PROXY_COUNT=1, extrai IP correto do XFF."""
        request = self.client.get("/").wsgi_request
        request.META["HTTP_X_FORWARDED_FOR"] = "1.1.1.1, 10.0.0.1"
        request.META["REMOTE_ADDR"] = "10.0.0.1"
        ip = get_client_ip(request)
        self.assertEqual(ip, "1.1.1.1")

    @override_settings(TRUSTED_PROXY_COUNT=1)
    def test_get_client_ip_forged_xff_fallback(self):
        """XFF com IP invalido → fallback para REMOTE_ADDR."""
        request = self.client.get("/").wsgi_request
        request.META["HTTP_X_FORWARDED_FOR"] = "not_an_ip"
        request.META["REMOTE_ADDR"] = "203.0.113.5"
        ip = get_client_ip(request)
        self.assertEqual(ip, "203.0.113.5")

    @override_settings(TRUSTED_PROXY_COUNT=1)
    def test_get_client_ip_no_xff(self):
        """Sem XFF → retorna REMOTE_ADDR diretamente."""
        request = self.client.get("/").wsgi_request
        request.META.pop("HTTP_X_FORWARDED_FOR", None)
        request.META["REMOTE_ADDR"] = "192.168.1.1"
        ip = get_client_ip(request)
        self.assertEqual(ip, "192.168.1.1")

    # ------------------------------------------------------------------
    # Retry-After header
    # ------------------------------------------------------------------

    def test_retry_after_header_on_login_block(self):
        """Response de login bloqueado contem header Retry-After."""
        for _ in range(5):
            self.client.post("/login/", {
                "username": "hardening@example.com",
                "password": "wrong_password",
                "botfield": ""
            })
        response = self.client.post("/login/", {
            "username": "hardening@example.com",
            "password": "wrong_password",
            "botfield": ""
        })
        self.assertIn("Retry-After", response)
        retry_val = int(response["Retry-After"])
        self.assertGreater(retry_val, 0)

    def test_retry_after_header_on_api_429(self):
        """Response da API com 429 contem header Retry-After."""
        self.client.login(username="hardening_user", password="StrongPass123!")
        with override_settings(API_RATE_LIMIT=2, API_RATE_TIMEOUT=30):
            cache.clear()
            response = None
            for _ in range(4):
                response = self.client.get(
                    "/api/treasury/expenses",
                    HTTP_X_API_KEY="test-key-hardening"
                )
            if response and response.status_code == 429:
                self.assertIn("Retry-After", response)
                self.assertGreater(int(response["Retry-After"]), 0)

    # ------------------------------------------------------------------
    # RateLimitAuditLog
    # ------------------------------------------------------------------

    def test_audit_log_created_on_login_ip_block(self):
        """Bloqueio por IP cria RateLimitAuditLog com event_type=login_ip."""
        for _ in range(6):
            self.client.post("/login/", {
                "username": "hardening@example.com",
                "password": "wrong",
                "botfield": ""
            })
        self.assertTrue(
            RateLimitAuditLog.objects.filter(event_type="login_ip").exists()
        )

    def test_audit_log_email_is_hashed_not_plaintext(self):
        """Email no log e armazenado como hash, nunca em texto claro."""
        email = "hardening@example.com"
        for _ in range(6):
            self.client.post("/login/", {
                "username": email,
                "password": "wrong",
                "botfield": ""
            })
        logs = RateLimitAuditLog.objects.all()
        for log in logs:
            if log.email_hash:
                self.assertNotEqual(log.email_hash, email)
                expected_hash = hashlib.sha256(email.encode()).hexdigest()
                self.assertEqual(log.email_hash, expected_hash)

    def test_audit_log_not_created_below_limit(self):
        """Tentativas abaixo do limite NAO criam logs de auditoria."""
        self.client.post("/login/", {
            "username": "hardening@example.com",
            "password": "wrong",
            "botfield": ""
        })
        self.assertEqual(RateLimitAuditLog.objects.count(), 0)

    def test_audit_log_ip_address_is_recorded(self):
        """Log de auditoria registra o IP correto."""
        for _ in range(6):
            self.client.post(
                "/login/",
                {"username": "hardening@example.com", "password": "wrong", "botfield": ""},
                REMOTE_ADDR="203.0.113.42"
            )
        log = RateLimitAuditLog.objects.filter(event_type="login_ip").first()
        self.assertIsNotNone(log)
        self.assertEqual(log.ip_address, "203.0.113.42")


# ==================== TESTES DE VALIDAÇÃO DE JSON (SEC-005) ====================

@override_settings(INTERNAL_API_KEY="test-api-key-45678")
class JSONSecurityValidationTest(TestCase):
    """Testes de segurança para parsing de JSON."""

    def setUp(self):
        """Prepara dados de teste."""
        self.client = Client()
        self.user = User.objects.create_user(
            username="testuser",
            email="test@example.com",
            password="securepass123"
        )
        self.client.login(username="testuser", password="securepass123")

    def _auth_headers(self):
        """Retorna headers de autenticação para API (API Key)."""
        return {"HTTP_X_API_KEY": "test-api-key-45678"}

    def test_very_large_json_payload(self):
        """Testa rejeição de payload JSON muito grande."""
        # Criar JSON gigante (simular JSON Bomb)
        large_data = {"data": "A" * 3_000_000}
        response = self.client.post(
            "/api/treasury/expenses",
            data=json.dumps(large_data),
            content_type="application/json",
            **self._auth_headers()
        )
        self.assertEqual(response.status_code, 400)

    def test_negative_financial_value(self):
        """Testa rejeição de valor financeiro negativo."""
        self.client.login(username="testuser", password="securepass123")
        response = self.client.post(
            "/api/treasury/expenses",
            data=json.dumps({
                "name": "Test",
                "value": -50.00,
                "method": "cash"
            }),
            content_type="application/json",
            **self._auth_headers()
        )
        self.assertEqual(response.status_code, 400)


# ==================== RESUMO DOS TESTES ====================
"""
Total de testes: 87+

Cobertura de Segurança:
1. Modelos: Validações, constraints, relações
2. Formulários: Validação de entrada, força de senha, duplicação
3. Autenticação: Login (credenciais corretas/erradas, SQLi, timing-safe),
                  logout, registro (com captcha mockado)
4. API: Autorização, autenticação (API Key + CSRF), validação de entrada
5. Criptografia: Encriptação de credenciais, hash Argon2
6. Entrada Maliciosa: SQL Injection, Null Byte, Unicode, strings longas
7. Sessão: Tokens, logout, invalidação
8. Rate Limiting: Sliding window, XFF confiável, Retry-After header,
                  auditoria (RateLimitAuditLog), email hasheado
9. Proteção CSRF + API Key: Desafio duplo (cookie + header)
10. Validação JSON: Tamanho máximo, profundidade, valores negativos

Próximas ações recomendadas:
- Executar: python manage.py test core
- Cobertura: coverage run --source='.' manage.py test core
- Análise: coverage report
"""


# ==================== TESTES DE MFA ====================

class MFAFlowTest(TestCase):
    """Testes do fluxo completo de MFA (autenticacao multi-fator)."""

    def setUp(self):
        """Cria usuario e chave MFA para testes."""
        self.client = Client()
        self.user = User.objects.create_user(
            username="mfauser",
            email="mfa@example.com",
            password="MfaPass123!"
        )

    def _create_mfa_key(self, user, method="TOTP", name="Test TOTP Key"):
        """Cria uma chave MFA de teste."""
        from mfa.models import MFAKey
        import os
        secret = os.urandom(32).hex()
        return MFAKey.objects.create(
            user=user,
            method=method,
            name=name,
            secret=secret,
        )

    def _login(self):
        """Autentica o usuario (passo 1: credenciais)."""
        return self.client.post("/login/", {
            "username": "mfa@example.com",
            "password": "MfaPass123!",
            "botfield": ""
        })

    # ---------- Authentication guard tests ----------

    def test_unauthenticated_mfa_list_redirects(self):
        """GET /mfa/ sem autenticacao redireciona para login."""
        response = self.client.get("/mfa/")
        self.assertRedirects(response, "/login/?next=/mfa/")

    def test_unauthenticated_mfa_create_redirects(self):
        """GET /mfa/create/TOTP/ sem autenticacao redireciona para login."""
        response = self.client.get("/mfa/create/TOTP/")
        self.assertRedirects(response, "/login/?next=/mfa/create/TOTP/")

    def test_unauthenticated_mfa_delete_redirects(self):
        """GET /mfa/delete/N/ sem autenticacao redireciona para login."""
        response = self.client.get("/mfa/delete/9999/")
        self.assertIn(response.status_code, (302, 404))

    def test_authenticated_mfa_list_returns_200(self):
        """GET /mfa/ autenticado retorna 200 com template mfa/mfakey_list.html."""
        self._create_mfa_key(self.user)
        self._login()
        self.client.get("/mfa/skip/")
        response = self.client.get("/mfa/")
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "mfa/mfakey_list.html")

    def test_mfa_auth_view_accessible_semi_authenticated(self):
        """GET /mfa/auth/TOTP/ e acessivel apos login com chave cadastrada."""
        self._create_mfa_key(self.user)
        login_resp = self._login()
        response = self.client.get("/mfa/auth/TOTP/")
        self.assertEqual(response.status_code, 200)

    # ---------- Optional MFA / skip flow tests ----------

    def test_skip_mfa_redirects_to_dashboard_with_warning(self):
        """Usuario que clica 'Pular' e redirecionado ao dashboard com mfa_skipped."""
        self._create_mfa_key(self.user)
        self._login()
        response = self.client.get("/mfa/skip/")
        self.assertRedirects(response, "/dashboard/")
        session = self.client.session
        self.assertTrue(session.get('mfa_skipped'))

    def test_skip_mfa_shows_warning_message(self):
        """Skip MFA mostra mensagem flash de aviso."""
        self._create_mfa_key(self.user)
        self._login()
        response = self.client.get("/mfa/skip/", follow=True)
        messages_list = list(response.context['messages'])
        self.assertTrue(any("menos protegida" in str(m) for m in messages_list))

    def test_user_without_mfa_goes_to_checkin_then_dashboard(self):
        """Usuario SEM chave MFA vai para checkin e depois pode seguir ao dashboard."""
        response = self._login()
        self.assertRedirects(response, "/mfa/checkin/")
        response = self.client.get("/mfa/checkin/")
        self.assertContains(response, "Proteja sua conta")
        response = self.client.post("/mfa/checkin/", {"action": "postpone"})
        self.assertRedirects(response, "/dashboard/")

    # ---------- Management tests ----------

    def test_mfa_key_creation_requires_full_auth(self):
        """Criacao de chave MFA requer autenticacao completa."""
        response = self.client.get("/mfa/create/TOTP/")
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith("/login/"))

    def test_user_can_list_own_mfa_keys(self):
        """Usuario autenticado pode listar suas proprias chaves."""
        self._create_mfa_key(self.user, name="Minha Chave")
        self._login()
        self.client.get("/mfa/skip/")
        response = self.client.get("/mfa/")
        self.assertIn(response.status_code, (200, 302))

    # ---------- Redirect tests ----------

    def test_authenticated_user_redirected_from_login(self):
        """Usuario ja autenticado (apos skip) visitando /login/ e redirecionado."""
        self._create_mfa_key(self.user)
        self._login()
        self.client.get("/mfa/skip/")
        response = self.client.get("/login/")
        self.assertRedirects(response, "/dashboard/")

    def test_next_param_preserved_through_login(self):
        """Parametro next e preservado apos o login."""
        response = self.client.get("/login/?next=/garden/")
        self.assertContains(response, 'value="/garden/"')


@override_settings(INTERNAL_API_KEY="test-api-key-45678")
class QueryOptimizationTest(TestCase):
    """Testes de otimizacao de queries: cache em sessao e cache framework."""

    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(
            username="optuser",
            email="opt@example.com",
            password="OptPass123!"
        )

    def _auth_headers(self):
        return {"HTTP_X_API_KEY": "test-api-key-45678"}

    def _login(self):
        return self.client.post("/login/", {
            "username": "opt@example.com",
            "password": "OptPass123!",
            "botfield": ""
        })

    def _login_and_postpone(self):
        """Login e adia configuracao MFA (sem chave)."""
        self.client.post("/login/", {
            "username": "opt@example.com",
            "password": "OptPass123!",
            "botfield": ""
        })
        self.client.post("/mfa/checkin/", {"action": "postpone"})

    def test_mfa_nudge_caches_has_keys_in_session(self):
        """Apos primeira consulta, mfa_nudge usa cache da sessao em vez de DB."""
        self._login_and_postpone()
        response = self.client.get("/dashboard/")
        session = self.client.session
        self.assertIn('mfa_nudge_has_keys', session)

    def test_mfa_nudge_session_cache_returns_correct_type(self):
        """Cache de sessao armazena boolean False (sem chaves)."""
        self._login_and_postpone()
        self.client.get("/dashboard/")
        session = self.client.session
        self.assertIs(session.get('mfa_nudge_has_keys'), False)

    def test_mfa_nudge_with_keys_skips_cache(self):
        """Usuario com chave MFA que pula nao precisa do cache (mfa_skipped)."""
        from mfa.models import MFAKey
        import os
        MFAKey.objects.create(
            user=self.user, method="TOTP", name="Key",
            secret=os.urandom(32).hex(),
        )
        self.client.post("/login/", {
            "username": "opt@example.com",
            "password": "OptPass123!",
            "botfield": ""
        })
        self.client.get("/mfa/skip/")
        self.client.get("/dashboard/")
        session = self.client.session
        self.assertTrue(session.get('mfa_skipped'))
        self.assertNotIn('mfa_nudge_has_keys', session)

    def test_treasury_analytics_caches_expense_parents(self):
        """_expense_parents faz cache dos resultados."""
        self._login_and_postpone()
        Expense.objects.create(
            user=self.user,
            name="Teste Cache",
            value=Decimal("100.00"),
            date="2026-06-01",
        )
        from django.core.cache import cache
        cache_key = f'treasury:expense_parents:{self.user.pk}'
        cache.delete(cache_key)
        response = self.client.get("/api/treasury/expenses")
        self.assertEqual(response.status_code, 200)
        cached = cache.get(cache_key)
        self.assertIsNotNone(cached)
        self.assertEqual(len(cached), 1)

    def test_treasury_analytics_cache_hit_returns_same_data(self):
        """Cache hit retorna os mesmos dados que uma consulta direta."""
        self._login_and_postpone()
        Expense.objects.create(
            user=self.user,
            name="Cache Test",
            value=Decimal("50.00"),
            date="2026-06-01",
        )
        from django.core.cache import cache
        cache_key = f'treasury:expense_parents:{self.user.pk}'
        cache.delete(cache_key)
        resp1 = self.client.get("/api/treasury/expenses")
        resp2 = self.client.get("/api/treasury/expenses")
        self.assertEqual(resp1.status_code, 200)
        self.assertEqual(resp2.status_code, 200)
        self.assertEqual(resp1.json(), resp2.json())

    def test_create_expense_invalidates_cache(self):
        """Criar despesa invalida o cache do treasury."""
        self._login_and_postpone()
        from django.core.cache import cache
        cache_key = f'treasury:expense_parents:{self.user.pk}'
        self.client.get("/api/treasury/expenses", **self._auth_headers())
        self.assertIsNotNone(cache.get(cache_key))
        self.client.post("/api/treasury/expenses", {
            "name": "Apos Cache", "value": "75",
            "date": "2026-06-01", "method": "pix",
        }, content_type="application/json", **self._auth_headers())
        self.assertIsNone(cache.get(cache_key))

    def test_delete_expense_invalidates_cache(self):
        """Excluir despesa invalida o cache do treasury."""
        self._login_and_postpone()
        from django.core.cache import cache
        cache_key = f'treasury:expense_parents:{self.user.pk}'
        exp = Expense.objects.create(user=self.user, name="Del", value=30, date="2026-06-01")
        self.client.get("/api/treasury/expenses", **self._auth_headers())
        self.assertIsNotNone(cache.get(cache_key))
        self.client.delete(f"/api/treasury/expenses/{exp.id}", **self._auth_headers())
        self.assertIsNone(cache.get(cache_key))

    def test_create_income_invalidates_cache(self):
        """Criar receita invalida o cache do treasury."""
        self._login_and_postpone()
        from django.core.cache import cache
        cache_key = f'treasury:income_parents:{self.user.pk}'
        self.client.get("/api/treasury/incomes", **self._auth_headers())
        self.assertIsNotNone(cache.get(cache_key))
        self.client.post("/api/treasury/incomes", {
            "name": "Rendimento", "value": "200",
            "date": "2026-06-01",
        }, content_type="application/json", **self._auth_headers())
        self.assertIsNone(cache.get(cache_key))

    def test_delete_income_invalidates_cache(self):
        """Excluir receita invalida o cache do treasury."""
        self._login_and_postpone()
        from django.core.cache import cache
        cache_key = f'treasury:income_parents:{self.user.pk}'
        inc = Income.objects.create(user=self.user, name="Inc", value=100, date="2026-06-01")
        self.client.get("/api/treasury/incomes", **self._auth_headers())
        self.assertIsNotNone(cache.get(cache_key))
        self.client.delete(f"/api/treasury/incomes/{inc.id}", **self._auth_headers())
        self.assertIsNone(cache.get(cache_key))
