"""
Modelos de dados do Margarida's Garden.

Define a estrutura do banco de dados e os relacionamentos
entre usuarios, credenciais, despesas e receitas.

Modelos:
    User:       Usuario com autenticacao por email (unique).
    Expense:    Despesa financeira com metodo de pagamento.
    Income:     Receita financeira.
    Credential: Credencial com senha criptografada (Fernet).
    CredentialAccessLog: Auditoria de acesso a senhas.
    SiteConfig: Chave/valor para config de deploy.
    TrustedDevice: Dispositivo confiado para skip de MFA.
"""

from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone
from datetime import timedelta
from django.conf import settings
import secrets


class User(AbstractUser):
    """Modelo de usuario personalizado com email unico.

    Herda de AbstractUser do Django e define email como campo
    unico para autenticacao alternativa ao username.

    Attributes:
        email: Email do usuario (unique, usado no login).
        password: Hash da senha (AbstractUser ja fornece este campo,
                  a redefinicao aqui e redundante mas mantida para
                  compatibilidade com migracoes existentes).
        mfa_trust_days: Intervalo em dias para re-autenticacao MFA
                        (7, 14 ou 30). Usado como intervalo de confianca
                        de dispositivo e cadencia do check-in de seguranca.

    Note:
        O campo 'username' herdado de AbstractUser continua existindo,
        mas o login e feito prioritariamente por email via LoginForm.
    """

    email = models.EmailField(unique=True)
    pfp = models.BinaryField(null=True, blank=True, editable=True)
    mfa_trust_days = models.PositiveSmallIntegerField(
        default=7, null=True, blank=True,
        verbose_name="Intervalo MFA (dias)",
        help_text="A cada quantos dias o MFA e exigido (7, 14 ou 30)."
    )

    def __str__(self):
        return self.username


class Expense(models.Model):
    """Modelo de despesa financeira vinculada a um usuario.

    Registra saidas financeiras com metodo de pagamento, valor e data.
    Cada despesa pertence exclusivamente a um usuario (ForeignKey),
    garantindo isolamento de dados entre usuarios.

    Attributes:
        METHOD_CHOICES: Metodos de pagamento aceitos.
            Opcoes: credit, cash, transfer, debit, pix, bill.
        user: Usuario proprietario da despesa.
        name: Descricao da despesa (max 200 caracteres).
        value: Valor monetario com duas casas decimais.
        date: Data da ocorrencia (nao de criacao).
        method: Metodo de pagamento (limitado a METHOD_CHOICES).
        notes: Observacoes opcionais (max 350 caracteres no template).
        repeat_times: Numero de parcelas (default 1).
        parent_id: ID da despesa mae (null se nao for parcela).
        installment_number: Numero da parcela (1, 2, 3...).
        created_at: Timestamp de criacao (auto-adicionado).
    """

    METHOD_CHOICES = [
        ("credit", "Crédito"),
        ("cash", "Dinheiro"),
        ("transfer", "Transferência"),
        ("debit", "Débito"),
        ("pix", "Pix"),
        ("bill", "Boleto"),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="expenses", db_index=True)
    name = models.CharField(max_length=200)
    value = models.DecimalField(max_digits=12, decimal_places=2)
    date = models.DateField(default=timezone.localdate, db_index=True)
    method = models.CharField(max_length=20, choices=METHOD_CHOICES, default="cash")
    notes = models.TextField(blank=True, null=True)
    repeat_times = models.PositiveIntegerField(default=1)
    parent = models.ForeignKey(
        'self', on_delete=models.CASCADE, null=True, blank=True,
        related_name='expense_children', db_index=True
    )
    installment_number = models.PositiveIntegerField(default=1, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date"]
        unique_together = [["parent", "installment_number"]]
        indexes = [
            models.Index(fields=["user", "installment_number", "-date", "-id"], name="idx_expense_user_inst"),
            models.Index(fields=["user", "date"], name="idx_expense_user_date"),
        ]

    def __str__(self):
        return f"{self.name} - R${self.value}"


class Income(models.Model):
    """Modelo de receita financeira vinculada a um usuario.

    Similar a Expense, sem metodo de pagamento (renda
    nao possui distincao de metodo).

    Attributes:
        user: Usuario proprietario da receita.
        name: Descricao da receita (max 200 caracteres).
        value: Valor monetario com duas casas decimais.
        date: Data do recebimento.
        notes: Observacoes opcionais.
        repeat_times: Numero de parcelas (default 1).
        parent: Receita mae (null se nao for parcela).
        installment_number: Numero da parcela (1, 2, 3...).
        created_at: Timestamp de criacao (auto-adicionado).
    """

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="incomes", db_index=True)
    name = models.CharField(max_length=200)
    value = models.DecimalField(max_digits=12, decimal_places=2)
    date = models.DateField(default=timezone.localdate, db_index=True)
    notes = models.TextField(blank=True, null=True)
    repeat_times = models.PositiveIntegerField(default=1)
    parent = models.ForeignKey(
        'self', on_delete=models.CASCADE, null=True, blank=True,
        related_name='income_children', db_index=True
    )
    installment_number = models.PositiveIntegerField(default=1, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date"]
        unique_together = [["parent", "installment_number"]]
        indexes = [
            models.Index(fields=["user", "installment_number", "-date", "-id"], name="idx_income_user_inst"),
            models.Index(fields=["user", "date"], name="idx_income_user_date"),
        ]

    def __str__(self):
        return f"{self.name} - R${self.value}"


class Credential(models.Model):
    """Modelo de credencial (senha) com criptografia.

    Armazena senhas de servicos externos de forma criptografada
    usando Fernet (symmetric encryption). A senha em texto plano
    so e acessivel via endpoint /reveal com autenticacao.

    Attributes:
        user: Usuario proprietario da credencial.
        service_name: Nome do servico (ex: "Gmail", "GitHub").
        username: Nome de usuario no servico (opcional).
        encrypted_password: Senha criptografada (Fernet).
        notes: Observacoes opcionais.
        created_at: Timestamp de criacao (auto-adicionado).

    Note:
        A sena em texto plano nunca e armazenada. A criptografia
        e feita em security.encrypt_password() antes do save.
        A chave de criptografia vem de CREDENTIALS_ENCRYPT_KEY
        ou SECRET_KEY (fallback).
    """

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="credentials", db_index=True)
    service_name = models.CharField(max_length=200)
    username = models.CharField(max_length=200, blank=True, null=True)
    encrypted_password = models.TextField()
    notes = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.service_name} ({self.username})"


class CredentialAccessLog(models.Model):
    """Registro de auditoria de acesso a senhas.

    Armazena cada revelacao ou copia de senha para trilha
    de auditoria. Consultavel via Django Admin.

    Attributes:
        user: Usuario que realizou o acesso.
        credential: Credencial acessada.
        action: "reveal" ou "copy".
        ip_address: IP de origem da requisicao.
        timestamp: Momento do acesso (auto-adicionado).
    """

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="credential_access_logs")
    credential = models.ForeignKey(Credential, on_delete=models.CASCADE, related_name="access_logs")
    action = models.CharField(max_length=20)
    ip_address = models.GenericIPAddressField(blank=True, null=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-timestamp"]
        verbose_name = "Log de Acesso a Credencial"
        verbose_name_plural = "Logs de Acesso a Credenciais"

    def __str__(self):
        return f"{self.user} {self.action} {self.credential} em {self.timestamp}"


class SiteConfig(models.Model):
    """Configuracao chave-valor para estado do deploy.

    Usada para rastrear o ultimo deploy notificado e evitar
    envio duplicado de email de inicializacao em ambientes
    serverless (ex: Vercel) que podem reiniciar frequentemente.

    Attributes:
        chave: Identificador unico da configuracao.
        valor: Valor associado a chave.
    """

    chave = models.CharField(max_length=100, unique=True)
    valor = models.TextField()

    class Meta:
        verbose_name = "Configuração do Site"

    def __str__(self):
        return f"{self.chave}: {self.valor}"


class RateLimitAuditLog(models.Model):
    """Registro de auditoria de eventos de bloqueio por rate limiting.

    Armazena cada bloqueio efetivo (login ou API) para trilha de auditoria
    e deteccao de ataques. Consultavel via Django Admin.

    O email nunca e armazenado em texto claro — apenas seu hash SHA-256
    para preservar privacidade (PII compliance).

    Attributes:
        event_type: Tipo do evento de bloqueio (login_ip, login_email, api).
        ip_address: Endereco IP do requisitante.
        email_hash: SHA-256 do email (apenas para eventos login_email).
        action: Nome da action da API bloqueada (apenas para eventos api).
        attempt_count: Numero de tentativas ativas no momento do bloqueio.
        timestamp: Momento do bloqueio (auto-adicionado).
        user_agent: User-Agent do requisitante.
        path: Path HTTP da requisicao.
    """

    EVENT_CHOICES = [
        ("login_ip",    "Login bloqueado por IP"),
        ("login_email", "Login bloqueado por email"),
        ("api",         "API bloqueada por rate limit"),
    ]

    event_type    = models.CharField(max_length=20, choices=EVENT_CHOICES, db_index=True)
    ip_address    = models.GenericIPAddressField(blank=True, null=True, db_index=True)
    email_hash    = models.CharField(max_length=64, blank=True, null=True)
    action        = models.CharField(max_length=60, blank=True, null=True)
    attempt_count = models.PositiveIntegerField(default=0)
    timestamp     = models.DateTimeField(auto_now_add=True, db_index=True)
    user_agent    = models.TextField(blank=True, null=True)
    path          = models.CharField(max_length=500, blank=True, null=True)

    class Meta:
        ordering = ["-timestamp"]
        verbose_name = "Log de Rate Limit"
        verbose_name_plural = "Logs de Rate Limit"

    def __str__(self):
        return f"[{self.event_type}] {self.ip_address} em {self.timestamp}"


class RateLimitCounter(models.Model):
    """Contador de rate limiting persistido em banco.

    Substitui o DatabaseCache para evitar culling que removeria
    contadores antes do TTL. Cada identificador tem expiracao
    propria — sem limite de linhas, apenas TTL.
    """

    identifier = models.CharField(max_length=255, unique=True, db_index=True)
    count = models.PositiveIntegerField(default=1)
    expires_at = models.DateTimeField(db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Contador de Rate Limit"
        verbose_name_plural = "Contadores de Rate Limit"

    def is_expired(self):
        from django.utils import timezone
        return timezone.now() >= self.expires_at

    def __str__(self):
        return f"{self.identifier}: {self.count} (expira {self.expires_at})"


class TrustedDevice(models.Model):
    """Dispositivo confiado para adiar verificacao MFA.

    Registra que um dispositivo (identificado por token aleatorio
    armazenado em cookie signed) foi confiado por N dias, permitindo
    login sem desafio MFA durante esse periodo.

    Attributes:
        METHOD_CHOICES:
            mfa_done    - Usuario completou o desafio MFA e confiou.
            skip_mfa    - Usuario pulou o MFA mesmo tendo chave.
            no_key_skip - Usuario sem chave MFA adiou o check-in.
        user: Usuario dono do dispositivo.
        token: Token aleatorio unico (cookie signed).
        trusted_at: Quando a confianca foi estabelecida.
        expires_at: Quando a confianca expira (trusted_at + interval_days).
        method: Metodo usado para estabelecer a confianca.
        interval_days: Intervalo usado (snapshot do valor na epoca).
        last_used_at: Ultimo login com este dispositivo (auto).
    """

    METHOD_CHOICES = [
        ('mfa_done', 'Completou MFA'),
        ('skip_mfa', 'Pulou verificacao'),
        ('no_key_skip', 'Sem chave - adiou'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='trusted_devices'
    )
    token = models.CharField(max_length=64, db_index=True, null=True)
    trusted_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(db_index=True)
    method = models.CharField(max_length=20, choices=METHOD_CHOICES)
    interval_days = models.PositiveSmallIntegerField(default=7)
    last_used_at = models.DateTimeField(auto_now=True)
    user_agent = models.TextField(blank=True, null=True)
    ip_address = models.GenericIPAddressField(blank=True, null=True)
    browser = models.CharField(max_length=100, blank=True, null=True)
    os = models.CharField(max_length=100, blank=True, null=True)
    device_name = models.CharField(max_length=100, blank=True, null=True)

    class Meta:
        verbose_name = "Dispositivo Confiado"
        verbose_name_plural = "Dispositivos Confiados"

    def __str__(self):
        return f"{self.user} - {self.method} ate {self.expires_at:%d/%m/%Y}"

    @classmethod
    def is_trusted(cls, user, request):
        try:
            token = request.get_signed_cookie('trust_token', salt='trust')
        except (KeyError, Exception):
            return False
        return cls.objects.filter(
            user=user, token=token, expires_at__gt=timezone.now()
        ).exists()

    @classmethod
    def trust(cls, user, request, method):
        interval = user.mfa_trust_days or getattr(settings, 'MFA_TRUST_DAYS', 7)
        expires = timezone.now() + timedelta(days=interval)
        token = request.get_signed_cookie('trust_token', salt='trust', default=None)
        if not token:
            token = secrets.token_urlsafe(32)
        ua = request.META.get('HTTP_USER_AGENT', '')
        ip = request.META.get(
            'HTTP_X_FORWARDED_FOR',
            request.META.get('REMOTE_ADDR', '')
        ).split(',')[0].strip()
        browser, device_name = LoginSession.parse_user_agent(ua)
        os_parts = device_name.split(' (')
        os_name = os_parts[0]
        device_label = os_parts[1].rstrip(')') if len(os_parts) > 1 else 'Desktop'
        cls.objects.update_or_create(
            user=user,
            token=token,
            defaults={
                'expires_at': expires,
                'method': method,
                'interval_days': interval,
                'last_used_at': timezone.now(),
                'user_agent': ua,
                'ip_address': ip or None,
                'browser': browser,
                'os': os_name,
                'device_name': device_label,
            }
        )
        return token, interval


class LoginSession(models.Model):
    """Sessao de login do usuario com informacoes do dispositivo.

    Registra cada login com dados do navegador, SO, IP e localizacao
    aproximada. Usado na pagina de perfil para mostrar ao usuario
    de onde sua conta foi acessada.

    Attributes:
        user: Usuario dono da sessao.
        session_key: Chave da sessao Django para correlacao com request.session.
        user_agent: User-Agent completo do navegador.
        ip_address: Endereco IP de origem.
        browser: Navegador detectado (ex: 'Chrome 125').
        os: Sistema operacional detectado (ex: 'Windows 10').
        device_name: Nome amigavel do dispositivo.
        location: Localizacao aproximada (cidade, pais) ou 'Desconhecida'.
        logged_in_at: Timestamp do login.
        last_activity: Timestamp da ultima requisicao.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='login_sessions'
    )
    session_key = models.CharField(max_length=40, blank=True, null=True, db_index=True)
    user_agent = models.TextField(blank=True, null=True)
    ip_address = models.GenericIPAddressField(blank=True, null=True)
    browser = models.CharField(max_length=100, blank=True, null=True)
    os = models.CharField(max_length=100, blank=True, null=True)
    device_name = models.CharField(max_length=100, blank=True, null=True)
    location = models.CharField(max_length=200, blank=True, null=True)
    logged_in_at = models.DateTimeField(auto_now_add=True)
    last_activity = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-logged_in_at"]
        verbose_name = "Sessao de Login"
        verbose_name_plural = "Sessoes de Login"

    def __str__(self):
        return f"{self.user} - {self.browser or 'Navegador desconhecido'} em {self.logged_in_at:%d/%m/%Y %H:%M}"

    @staticmethod
    def parse_user_agent(ua):
        """Extrai browser e SO do User-Agent."""
        browser = "Navegador desconhecido"
        os_name = "SO desconhecido"

        if not ua:
            return browser, os_name

        ua_lower = ua.lower()

        # Navegador
        if 'edg/' in ua_lower or 'edge/' in ua_lower:
            browser = 'Edge'
        elif 'opr/' in ua_lower or 'opera/' in ua_lower:
            browser = 'Opera'
        elif 'chrome/' in ua_lower and 'chromium' not in ua_lower:
            browser = 'Chrome'
        elif 'firefox/' in ua_lower:
            browser = 'Firefox'
        elif 'safari/' in ua_lower and 'chrome/' not in ua_lower:
            browser = 'Safari'
        elif 'brave/' in ua_lower:
            browser = 'Brave'

        # Versao do navegador
        import re
        for b in ['Edg', 'Edge', 'OPR', 'Chrome', 'Firefox', 'Safari', 'Brave']:
            pattern = re.compile(rf'{b}[\/\s]?(\d+)', re.IGNORECASE)
            m = pattern.search(ua)
            if m:
                browser = f"{b} {m.group(1)}"
                break

        # SO
        if 'windows nt 10' in ua_lower:
            os_name = 'Windows 10'
        elif 'windows nt 11' in ua_lower:
            os_name = 'Windows 11'
        elif 'windows nt 6.3' in ua_lower:
            os_name = 'Windows 8.1'
        elif 'windows nt 6.1' in ua_lower:
            os_name = 'Windows 7'
        elif 'mac os x' in ua_lower:
            import re
            m = re.search(r'mac os x (\d+[._\d]*)', ua_lower)
            os_name = f'macOS {m.group(1).replace("_", ".")}' if m else 'macOS'
        elif 'android' in ua_lower:
            m = re.search(r'android (\d+)', ua_lower)
            os_name = f'Android {m.group(1)}' if m else 'Android'
        elif 'ios' in ua_lower or 'iphone os' in ua_lower:
            m = re.search(r'iphone os (\d+[._\d]*)', ua_lower)
            os_name = f'iOS {m.group(1).replace("_", ".")}' if m else 'iOS'
        elif 'linux' in ua_lower:
            os_name = 'Linux'

        # Nome amigavel do dispositivo
        if 'mobile' in ua_lower or 'android' in ua_lower or 'iphone' in ua_lower:
            device = 'Celular'
        elif 'tablet' in ua_lower or 'ipad' in ua_lower:
            device = 'Tablet'
        else:
            device = 'Desktop'

        return f"{browser}", f"{os_name} ({device})"
    @classmethod
    def record_login(cls, user, request):
        """Registra um novo login na sessao."""

        ua = request.META.get('HTTP_USER_AGENT', '')
        ip = request.META.get(
            'HTTP_X_FORWARDED_FOR',
            request.META.get('REMOTE_ADDR', '')
        ).split(',')[0].strip()
        browser, device_name = cls.parse_user_agent(ua)
        os_parts = device_name.split(' (')
        os_name = os_parts[0]
        device_label = os_parts[1].rstrip(')') if len(os_parts) > 1 else 'Desktop'

        return cls.objects.create(
            user=user,
            session_key=request.session.session_key,
            user_agent=ua,
            ip_address=ip or None,
            browser=browser,
            os=os_name,
            device_name=device_label,
            location='Desconhecida',
        )


class ConsentLog(models.Model):
    """Registro de consentimento LGPD do usuario.

    Armazena timestamp, IP e versao da politica aceita para
    comprovar o consentimento conforme Art. 7, §5 da LGPD.

    Attributes:
        user: Usuario que consentiu.
        consent_type: Tipo de consentimento (privacy, terms, cookies).
        version: Versao do documento aceito.
        ip_address: IP do usuario no momento do consentimento.
        user_agent: User-Agent do navegador.
        created_at: Timestamp do consentimento.
    """

    CONSENT_TYPES = [
        ('privacy', 'Politica de Privacidade'),
        ('terms', 'Termos de Uso'),
        ('cookies', 'Cookies'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='consent_logs'
    )
    consent_type = models.CharField(max_length=20, choices=CONSENT_TYPES, db_index=True)
    version = models.CharField(max_length=20, default='1.0')
    ip_address = models.GenericIPAddressField(blank=True, null=True)
    user_agent = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Registro de Consentimento'
        verbose_name_plural = 'Registros de Consentimento'

    def __str__(self):
        return f'{self.user} - {self.consent_type} v{self.version} em {self.created_at:%d/%m/%Y}'


