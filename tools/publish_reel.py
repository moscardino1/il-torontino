"""Publish a rendered reel to @thetorontino.

  python3 -m tools.publish_reel ttc

Reads output/<pilot>/v4/{reel.mp4,caption.txt,manifest.json}, refuses to publish
a reel whose hash is already in data/post_history.json, publishes through the
Instagram API with Instagram Login, then records media id, permalink and hash.

Meta needs a public HTTPS URL, so the reel must already be served somewhere: the
workflow pushes a smaller copy to the media branch served by GitHub Pages and
passes its base URL and exact file name in MEDIA_PUBLIC_BASE and MEDIA_NAME.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

from tools import instagram_graph, post_history

ROOT = Path(__file__).resolve().parents[1]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def public_url() -> str:
    base = os.getenv('MEDIA_PUBLIC_BASE', '').rstrip('/')
    name = os.getenv('MEDIA_NAME', '')
    if not base.startswith('https://') or not re.fullmatch(r'reel-[0-9a-f]{12}\.mp4', name):
        raise SystemExit('MEDIA_PUBLIC_BASE or MEDIA_NAME is missing or invalid')
    return f'{base}/{name}'


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    pilots = tuple(sorted(path.name[:-len('-reel.json')]
                           for path in (ROOT / 'pilots').glob('*-reel.json')))
    parser.add_argument('pilot', choices=pilots)
    parser.add_argument('--dry-run', action='store_true',
                        help='check credentials and history without publishing')
    args = parser.parse_args()

    out = ROOT / 'output' / args.pilot / 'v4'
    reel = out / 'reel.mp4'
    caption_file = out / 'caption.txt'
    manifest_file = out / 'manifest.json'
    for required in (reel, caption_file, manifest_file):
        if not required.is_file():
            raise SystemExit(f'Missing {required}')

    manifest = json.loads(manifest_file.read_text(encoding='utf-8'))
    reel_hash = sha256(reel)
    if manifest.get('reel_sha256') and manifest['reel_sha256'] != reel_hash:
        raise SystemExit('reel.mp4 does not match its manifest; rebuild before publishing')

    previous = post_history.find_by_hash(reel_hash)
    if previous:
        print(json.dumps({'status': 'ALREADY_PUBLISHED', **previous}, indent=2))
        return 0

    source_url = manifest.get('source_url')
    history = json.loads((ROOT / 'data/post_history.json').read_text(encoding='utf-8'))
    reused = [entry for entry in history if source_url and entry.get('source_url') == source_url]
    if reused:
        raise SystemExit('This story was already published: '
                         + reused[0].get('permalink', reused[0].get('media_id', '')))

    account = instagram_graph.check_credentials()
    print(json.dumps({'account': account, 'publishing_limit': instagram_graph.publishing_limit()},
                     indent=2), flush=True)

    url = public_url()
    if args.dry_run:
        print(json.dumps({'status': 'DRY_RUN_OK', 'reel_sha256': reel_hash, 'video_url': url},
                         indent=2))
        return 0

    caption = caption_file.read_text(encoding='utf-8')
    result = instagram_graph.publish_reel(url, caption)
    entry = post_history.record({
        'pilot': args.pilot,
        'version': manifest.get('version'),
        'reel_sha256': reel_hash,
        'source_url': manifest.get('source_url'),
        **result,
    })
    print(json.dumps({'status': 'PUBLISHED', **entry}, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
