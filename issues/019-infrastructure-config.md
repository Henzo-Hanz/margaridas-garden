# [Infra] Multiple infrastructure and configuration inconsistencies

## What's wrong

Several configuration issues across the deployment setup, environment documentation, and dependency management:

**1. `vercel.json` specifies `python3.14`** — The Vercel Python build configuration requests Python 3.14 as the runtime. As of this writing, the latest stable Python version is 3.12–3.13, and Vercel's `@vercel/python` officially supports up to Python 3.12. This could cause build failures on deployment.

**2. Dev/CI dependencies shipped to production** — The `requirements.txt` includes packages that have no role in production: `playwright`, `pyee`, `httpx`, `djcheckup`, `pipreqs`, `typer`, `rich`, `markdown-it-py`, `mdurl`, `Pygments`, `shellingham`. These inflate the deployment size and increase the attack surface. They should be in a separate development requirements file.

**3. `.env.example` is missing critical environment variables** — Several required variables are not documented:
   - `CREDENTIALS_ENCRYPT_KEY` (required for credential vault encryption)
   - `INTERNAL_API_KEY` (used by API security for external integrations)
   - `EMAIL_ADMIN` (used for admin notifications)
   - `BASE_DOMAIN` (used to construct the production BASE_URL)
   - `SOCIAL_AUTH_STEAM_KEY` (listed in AUTHENTICATION_BACKENDS but not in .env.example)

**4. Live secrets committed to the repository** — The `.env` and `.env.local` files contain real credentials: OAuth client IDs and secrets (Google, GitHub, Discord, Steam), Supabase database URL with authentication credentials, Gmail SMTP password, Django `SECRET_KEY`, and Vercel OIDC token. These are committed in the working tree and would be pushed with the repository.

**5. `SOCIAL_AUTH_RAISE_EXCEPTIONS = DEBUG`** — In production (`DEBUG=False`), all OAuth authentication errors are silently swallowed. If a social auth provider changes their API or the credentials are revoked, the user sees a generic error page with no useful diagnostic information, and the admin receives no notification.

**6. Facebook OAuth2 keys documented but not configured** — The `.env.example` contains a commented block with Facebook OAuth2 key variables, but `FacebookOAuth2` is not in `AUTHENTICATION_BACKENDS`. This is misleading.

**7. `dnspython` dependency still listed despite dead code removal** — The `dnspython` package was used for DNS MX lookup validation which was removed, but it remains in `requirements.txt`.

## What I expected

1. `vercel.json` should specify a Python runtime that actually exists and is supported by Vercel (e.g. `python3.12`).
2. Development dependencies should be separated into a `requirements-dev.txt` and excluded from the production build.
3. `.env.example` should document every variable that `settings.py` reads from the environment.
4. All `.env` and `.env.local` files should be in `.gitignore` and never committed.
5. OAuth errors should at least be logged, and ideally send an admin notification, even in production.
6. Configurations for services not in use should be removed.

## Steps to reproduce

1. Run `vercel deploy` — the build may fail with a Python 3.14 runtime error.
2. Review `.env.example` — compare against the `env.str()` and `env.list()` calls in `settings.py`. Several required variables are missing.
3. Run `git status` and verify that `.env` and `.env.local` are tracked (they should not be).
4. Attempt a Facebook OAuth2 login — there is no Facebook backend configured.

## Additional context

The `PASSWORD_HASHERS` has a comment "fix this later" for the PBKDF2 fallback, indicating known tech debt. The `CACHES` backend uses DatabaseCache instead of Redis `django-redis` is installed in requirements.txt but never configured.
