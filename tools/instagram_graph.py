"""Instagram publishing for Il Torontino.

Instagram API with Instagram Login: host graph.instagram.com, Instagram User
access token, no Facebook Page involved.

The container endpoint on this API only accepts video_url, a public HTTPS URL
that Meta fetches itself; the resumable upload session that exists on the
Facebook Login API is not available here. So the caller must hand over a URL.

Never retry media_publish after an ambiguous response: reconcile with the post
history first, or the reel can go out twice.
"""
from __future__ import annotations

import os
import time
from pathlib import Path

import requests

DEFAULT_VERSION = 'v23.0'
HOST = 'https://graph.instagram.com'
CAPTION_LIMIT = 2200


class InstagramError(RuntimeError):
    pass


def _json_or_error(response: requests.Response) -> dict:
    try:
        data = response.json()
    except ValueError:
        raise InstagramError(
            f'Non-JSON response from Instagram: {response.status_code} {response.text[:300]}')
    if isinstance(data, dict) and data.get('error'):
        error = data['error']
        message = error.get('message') if isinstance(error, dict) else error
        raise InstagramError(f'Instagram error: {message}')
    return data


def _credentials() -> tuple[str, str, str]:
    token = os.getenv('IG_TORONTINO_TOKEN', '').strip()
    user = os.getenv('IG_TORONTINO_USER_ID', '').strip()
    version = os.getenv('IG_TORONTINO_API_VERSION', DEFAULT_VERSION).strip()
    if not token or not user:
        raise InstagramError('Missing IG_TORONTINO_TOKEN or IG_TORONTINO_USER_ID')
    return token, user, version


def check_credentials() -> dict:
    """Cheap call that proves the token is alive and belongs to the right account."""
    token, user, version = _credentials()
    response = requests.get(f'{HOST}/{version}/{user}',
                            params={'fields': 'user_id,username', 'access_token': token},
                            timeout=(5, 20))
    return _json_or_error(response)


def publishing_limit() -> dict:
    token, user, version = _credentials()
    response = requests.get(f'{HOST}/{version}/{user}/content_publishing_limit',
                            params={'fields': 'quota_usage,config', 'access_token': token},
                            timeout=(5, 20))
    return _json_or_error(response)


def _wait_until_ready(container: str, token: str, version: str,
                      attempts: int = 120, delay_seconds: int = 5) -> None:
    for _ in range(attempts):
        response = requests.get(f'{HOST}/{version}/{container}',
                                params={'fields': 'status_code,status', 'access_token': token},
                                timeout=(5, 15))
        data = _json_or_error(response)
        status = data.get('status_code')
        if status == 'FINISHED':
            return
        if status not in {'IN_PROGRESS', 'FINISHED'}:
            raise InstagramError(f'Media container failed: {data}')
        time.sleep(delay_seconds)
    raise InstagramError(f'Timed out waiting for media container {container}')


def publish_reel(video_url: str, caption: str, cover_url: str | None = None) -> dict:
    """Publish one reel from a public HTTPS URL. Returns the receipt to store."""
    token, user, version = _credentials()
    if not video_url.startswith('https://'):
        raise InstagramError('video_url must be a public HTTPS URL')

    base = f'{HOST}/{version}/{user}'
    payload = {
        'media_type': 'REELS',
        'access_token': token,
        'caption': caption.strip()[:CAPTION_LIMIT],
        'share_to_feed': 'true',
        'video_url': video_url,
    }
    if cover_url:
        payload['cover_url'] = cover_url
    created = _json_or_error(requests.post(base + '/media', data=payload, timeout=(5, 30)))
    container = str(created.get('id', ''))
    if not container.isdigit():
        raise InstagramError(f'Meta did not return a media container: {created}')

    _wait_until_ready(container, token, version)

    published = _json_or_error(requests.post(base + '/media_publish',
                                            data={'creation_id': container, 'access_token': token},
                                            timeout=(5, 30)))
    media_id = str(published.get('id', ''))
    if not media_id:
        raise InstagramError('Publish response has no media ID; reconcile before retrying')

    permalink = ''
    try:
        info = _json_or_error(requests.get(f'{HOST}/{version}/{media_id}',
                                          params={'fields': 'permalink', 'access_token': token},
                                          timeout=(5, 20)))
        permalink = str(info.get('permalink', ''))
    except InstagramError:
        permalink = ''

    return {'media_id': media_id, 'permalink': permalink, 'container_id': container,
            'username': check_credentials().get('username', ''),
            'video_url': video_url}
