# utils/discord_pipeline.py

def save_discord_avatar_url(strategy, details, user, response, backend, uid, *args, **kwargs):
    if not user:
        return

    user_id = response.get('id')
    avatar_hash = response.get('avatar')

    avatar_url = None

    if user_id and avatar_hash:
        ext = 'webp' if avatar_hash.startswith('a_') else 'png'
        avatar_url = f"https://cdn.discordapp.com/avatars/{user_id}/{avatar_hash}.{ext}"

    try:
        social = backend.strategy.storage.user.get_social_auth(
            provider=backend.name,
            uid=uid
        )
        if social:
            social.extra_data['avatar_url'] = avatar_url
            social.extra_data['avatar_hash'] = avatar_hash
            social.save()
    except Exception:
        pass

    return {'avatar_url': avatar_url}