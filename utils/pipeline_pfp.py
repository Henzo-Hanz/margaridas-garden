import logging

logger = logging.getLogger(__name__)


def save_discord_avatar_url(strategy, details, user, response, backend, uid, *args, **kwargs):
    if not user:
        return

    avatar_url = None
    avatar_hash = None

    if backend.name == "discord":
        user_id = response.get('id')
        avatar_hash = response.get('avatar')
        if user_id and avatar_hash:
            ext = 'webp' if avatar_hash.startswith('a_') else 'png'
            avatar_url = f"https://cdn.discordapp.com/avatars/{user_id}/{avatar_hash}.{ext}"

    elif backend.name == "google-oauth2":
        avatar_url = response.get('picture')

    elif backend.name == "github":
        avatar_url = response.get('avatar_url')

    elif backend.name == "steam":
        avatar_url= response
        logger.error("tentando debuggar e pegar a estruct que essa coisa é ",avatar_url)

    if avatar_url:
        try:
            social = backend.strategy.storage.user.get_social_auth(
                provider=backend.name,
                uid=uid
            )
            if social:
                social.extra_data['avatar_url'] = avatar_url
                if avatar_hash:
                    social.extra_data['avatar_hash'] = avatar_hash
                social.save()
        except Exception as e:
            logger.error("Erro ao salvar avatar do usuario %s (%s): %s", user, backend.name, e)

    return {'avatar_url': avatar_url}