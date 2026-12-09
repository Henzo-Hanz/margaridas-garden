# Margarida's Garden

Aplicação web **full stack** para gestão pessoal, com **tesouraria** (despesas/receitas), **cofre de credenciais** criptografado e camada forte de **autenticação/segurança**.  
Projeto desenvolvido em **Python + Django** no backend e **JavaScript/CSS** no frontend (templates Django + JS vanilla).

> Este repositório representa a evolução (v2) de um protótipo inicial feito em FastAPI. O foco desta versão é maturidade de produto: segurança, modelagem, UX e preparação para deploy.

![image_index](https://github.com/Henzo-Hanz/margaridas-garden/blob/main/images/Index_page.png)

## Destaques do projeto

- **Gestão financeira (Treasury):** controle de despesas e receitas, parcelas/recorrências, resumo mensal, analytics por método, visão patrimonial e projeções futuras.
- **Cofre de credenciais (Garden):** cadastro de credenciais com senha criptografada, revelação/cópia sob autenticação e trilha de auditoria de acessos.
- **Autenticação completa:** login por usuário/senha, cadastro com validação de senha forte, reset de senha por e-mail e OAuth2 (Google, GitHub, Discord, Steam).
- **MFA e confiança de dispositivo:** suporte a MFA (TOTP/FIDO2/recovery via `django-mfa3`), fluxo de check-in e dispositivos confiáveis com revogação.
- **Privacidade/LGPD:** páginas de privacidade/termos, consentimento de cookies, exportação/exclusão de conta e registro de consentimento.
- **Segurança aplicada:** Argon2 para hash de senha, criptografia Fernet (chave derivada com Argon2id) para segredos do cofre, rate limiting, headers de segurança/CSP, honeypot e proteções CSRF.
- **Perfil e sessões:** foto de perfil, configurações de segurança e visualização/revogação de sessões/dispositivos.

## Stack

**Backend**
- Python 3 / Django 6
- `django-environ` (configuração por `.env`)
- `social-auth-app-django` (OAuth2)
- `django-mfa3` + `fido2` (MFA)
- `cryptography` + `argon2-cffi` (criptografia/derivação)
- `django-simple-captcha`, `django-honeypot`, `django-csp`, `django-modern-csrf`
- PostgreSQL (produção, via `DATABASE_URL`) ou SQLite (desenvolvimento)
- Gunicorn + UvicornWorker (ASGI) / WhiteNoise (static files)

**Frontend**
- HTML (Django Templates)
- CSS (`core/static/css/style.css`)
- JavaScript vanilla (`core/static/js/*.js`) para interações de dashboard, tesouraria, cofre, perfil, MFA e consentimento

**Infra/Deploy**
- Docker / Docker Compose
- Configuração para Vercel (`vercel.json`)

## Estrutura do projeto (resumo)

```text
.
├── core/                  # App principal (models, views, urls, forms, security, templates, static)
│   ├── migrations/        # Migrações do banco
│   ├── static/            # CSS/JS/imagens
│   └── templates/         # Páginas e componentes (inclui MFA/LGPD)
├── Rebuild/               # Configuração Django (settings/urls/asgi/wsgi)
├── utils/                 # Middlewares e utilitários
├── Dockerfile
├── compose.yaml
├── vercel.json
├── requirements.txt
├── .env.example           # Modelo de variáveis de ambiente
└── manage.py
```
## Aparência de Garden 

![image_index](https://github.com/Henzo-Hanz/margaridas-garden/blob/main/images/garden_page.png)

## Aparência de Treasury 

![image_index](https://github.com/Henzo-Hanz/margaridas-garden/blob/main/images/treasury_page.png)


## Como rodar localmente

### 1) Pré-requisitos
- Python 3.12+ (recomendado 3.12/3.14)
- `pip`
- (Opcional) Docker + Docker Compose

### 2) Clonar e configurar ambiente

```bash
git clone https://github.com/Henzo-Hanz/margaridas-garden.git
cd margaridas-garden

python -m venv .venv
# Linux/macOS
source .venv/bin/activate
# Windows (PowerShell)
# .venv\Scripts\Activate.ps1

pip install -r requirements.txt
```

### 3) Preparar o `.env`

Crie seu `.env` a partir do modelo:

```bash
cp .env.example .env
```

Preencha os valores reais (o mínimo para subir localmente está abaixo).

#### Variáveis essenciais

| Variável | Obrigatória | Descrição |
|---|---:|---|
| `SECRET_KEY` | Sim | Chave secreta do Django. |
| `CREDENTIALS_ENCRYPT_KEY` | Sim | Chave mestra para criptografar senhas do cofre (Garden). **Não altere depois sem plano de rotação**. |
| `DEBUG` | Sim | `True` em dev, `False` em produção. |
| `DATABASE_URL` | Sim | Ex.: `sqlite:///db.sqlite3` (dev) ou URL PostgreSQL (prod). |
| `EMAIL_HOST_USER` / `EMAIL_HOST_PASSWORD` | Sim* | SMTP (reset de senha/notificações). Em dev, configure um SMTP válido ou ajuste o backend de e-mail. |
| `EMAIL_ADMIN` | Sim* | E-mail do administrador. |
| `BASE_DOMAIN` / `BASE_URL` | Recomendado | Domínio/URL pública da aplicação. |
| `MFA_DOMAIN` | Recomendado | Domínio usado no fluxo MFA/FIDO2. |
| `INTERNAL_API_KEY` | Opcional | Chave para integrações internas. |
| `SOCIAL_AUTH_*` | Opcional | Chaves OAuth (Google/GitHub/Discord/Steam) — só se for habilitar login social. |

\* O `settings.py` carrega essas variáveis no startup; para rodar sem SMTP real, use credenciais de teste/ambiente apropriadas.

#### Gerar chaves

```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Use o comando acima para gerar `SECRET_KEY` e `CREDENTIALS_ENCRYPT_KEY` (valores diferentes).

### 4) Migrar e executar

```bash
python manage.py migrate
python manage.py createsuperuser  # opcional (admin)
python manage.py runserver
```

Acesse: `http://localhost:8000`

## Deploy (preparar `.env` e subir)

### Opção A — Docker Compose (mais direta)

1. Prepare o `.env` (mesmo modelo do `.env.example`).
2. Suba a aplicação:

```bash
docker compose up --build
```

3. Em outro terminal, aplique as migrações no container:

```bash
docker compose exec server python manage.py migrate
```

A aplicação ficará disponível em `http://localhost:8000`.

> O `compose.yaml` já carrega o `.env` (`env_file: .env`). Para produção, defina `DEBUG=False`, `BASE_DOMAIN/BASE_URL` corretos e um `DATABASE_URL` de banco gerenciado (PostgreSQL).

### Opção B — Docker (imagem)

```bash
docker build -t margaridas-garden .
docker run --env-file .env -p 8000:8000 margaridas-garden
```

Depois, execute as migrações no ambiente/container conforme sua estratégia de deploy.

### Opção C — Vercel

O projeto inclui `vercel.json` (runtime Python, entrada WSGI). Para deploy:

1. Importe o repositório na Vercel.
2. Configure as variáveis de ambiente (as mesmas do `.env.example`) no painel da Vercel.
3. Defina `DEBUG=False`, `BASE_DOMAIN/BASE_URL` e `DATABASE_URL` (PostgreSQL recomendado).
4. Faça o deploy.

> Observação: em ambientes serverless, prefira banco externo (PostgreSQL) em vez de SQLite.

## Segurança (visão técnica)

- **Senhas de usuário:** hash com Argon2 (`PASSWORD_HASHERS`).
- **Cofre de credenciais:** criptografia simétrica Fernet; chave derivada com Argon2id a partir de `CREDENTIALS_ENCRYPT_KEY` (`core/security.py`).
- **MFA:** TOTP/FIDO2/recovery + dispositivos confiáveis com expiração.
- **Rate limiting:** proteção de login/API com contador persistido em banco e auditoria de bloqueios.
- **Auditoria:** logs de acesso a credenciais e registros de consentimento.
- **Headers/CSP:** configuração de cookies seguros, CSP, referrer/policy headers e integrações defensivas (honeypot/CSRF moderno).

## Rotas principais (visão funcional)

- Páginas: `/`, `/login/`, `/cadastro/`, `/dashboard/`, `/treasury/`, `/garden/`, `/meu_perfil/`, `/temas/`
- MFA: `/mfa/...` (criação/autenticação/gerenciamento)
- APIs internas (JSON): `/api/passwords...`, `/api/treasury/expenses...`, `/api/treasury/incomes...`, `/api/treasury/analytics...`

## Status

Projeto pessoal em evolução, usado como vitrine full stack (Python/Django + JS).  
Melhorias planejadas/contínuas incluem refinamento de UX, cobertura de testes e ajustes operacionais de deploy.

## Licença

Este projeto está licenciado sob a **Apache License 2.0**. Veja o arquivo [`LICENSE`](./LICENSE) para detalhes.
