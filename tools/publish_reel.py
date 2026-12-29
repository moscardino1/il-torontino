"""Publish a rendered reel to @thetorontino.

  python3 -m tools.publish_reel ttc

Reads output/<pilot>/v4/{reel.mp4,caption.txt,manifest.json}, refuses to publish
a reel whose hash is already in data/post_history.json, publishes through the
Instagram API with Instagram Login, then records media id, permalink and hash.

Meta needs a public HTTPS URL, so the reel must already be served somewhere: the
workflow pushes it to the media branch served by GitHub Pages and passes the URL
in MEDIA_PUBLIC_BASE.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

from tools import instagram_graph, post_history

ROOT = Path(__file__).resolve().parents[1]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def public_url(reel: Path) -> str:
    base = os.getenv('MEDIA_PUBLIC_BASE', '').rstrip('/')
    if not base:
        raise SystemExit('MEDIA_PUBLIC_BASE is not set: Meta needs a public URL for the video')
    return f'{base}/{reel.name}'


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pilot', choices=('ttc',))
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

    account = instagram_graph.check_credentials()
    print(json.dumps({'account': account, 'publishing_limit': instagram_graph.publishing_limit()},
                     indent=2), flush=True)

    url = public_url(reel)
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
