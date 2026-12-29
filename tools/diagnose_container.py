"""Create an Instagram media container and report its status. Never publishes.

Used to tell apart "Meta cannot fetch this URL" from "Meta rejects this video":
run it against the real reel and against a tiny known-good clip on the same host.
A container that is never published leaves no trace on the profile.

  python3 -m tools.diagnose_container https://example.com/a.mp4
"""
from __future__ import annotations

import json
import os
import sys
import time

import requests

HOST = 'https://graph.instagram.com'


def main() -> int:
    url = sys.argv[1]
    token = os.getenv('IG_TORONTINO_TOKEN', '').strip()
    user = os.getenv('IG_TORONTINO_USER_ID', '').strip()
    version = os.getenv('IG_TORONTINO_API_VERSION', 'v23.0').strip()
    if not token or not user:
        raise SystemExit('Missing IG_TORONTINO_TOKEN or IG_TORONTINO_USER_ID')

    base = f'{HOST}/{version}/{user}'
    created = requests.post(base + '/media', data={
        'media_type': 'REELS', 'video_url': url, 'access_token': token,
        'caption': 'container diagnostic, never published'}, timeout=(5, 30)).json()
    print('create:', json.dumps(created)[:400], flush=True)
    container = str(created.get('id', ''))
    if not container:
        return 1

    for i in range(12):
        time.sleep(5)
        info = requests.get(f'{HOST}/{version}/{container}',
                            params={'fields': 'status_code,status',
                                    'access_token': token}, timeout=(5, 20)).json()
        print(f'poll {i}:', json.dumps(info)[:400], flush=True)
        if info.get('status_code') in ('FINISHED', 'ERROR', 'EXPIRED'):
            break

    head = requests.head(url, timeout=(5, 20), allow_redirects=True)
    print('head:', head.status_code, head.headers.get('content-type'),
          head.headers.get('content-length'), flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
