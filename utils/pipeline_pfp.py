import logging

logger = logging.getLogger(__name__)


def save_avatar_url(strategy, details, user, response, backend, uid, *args, **kwargs):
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
        # DEBUG: Isso vai printar no console o dicionário completo que a Steam retornou.
        # Use isso para descobrir exatamente o que está vindo. Se não tiver 'avatarfull', 
        # é porque a SOCIAL_AUTH_STEAM_API_KEY não está configurada no settings.py!
        logger.info("DADOS DA STEAM NO RESPONSE: %s", response)
        
        # Puxando o avatarfull diretamente (ele é a URL completa da imagem)
        avatar_url = response.get('avatarfull')

    if avatar_url:
        try:
            social = backend.strategy.storage.user.get_social_auth(
                provider=backend.name,
                uid=uid
            )
            if social:
                social.extra_data['avatar_url'] = avatar_url
                # avatar_hash só existe no Discord
                if avatar_hash:
                    social.extra_data['avatar_hash'] = avatar_hash
                social.save()
                logger.info("Avatar salvo com sucesso para o user %s via %s", user, backend.name)
        except Exception as e:
            logger.error("Erro ao salvar avatar do usuario %s (%s): %s", user, backend.name, e)

    return {'avatar_url': avatar_url}