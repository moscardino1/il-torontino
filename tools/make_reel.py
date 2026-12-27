"""Build private Il Torontino Reel previews from reviewed pilot dossiers.

Preview mode uses the draft card as temporary visual material. Production mode
requires one real video clip per spoken scene. Neither mode publishes media.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps


ROOT = Path(__file__).resolve().parents[1]
SIZE = (1080, 1920)
FPS = 24
COVER_SECONDS = 2.5
END_SECONDS = 3.0
FONT_CANDIDATES = (
    Path('/System/Library/Fonts/Supplemental/Arial Black.ttf'),
    Path('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'),
)


def run(*args):
    subprocess.run([str(a) for a in args], check=True, stdout=subprocess.DEVNULL)


def probe(path: Path) -> dict:
    result = subprocess.run(
        ['ffprobe', '-v', 'error', '-show_entries',
         'format=duration:stream=codec_type,width,height', '-of', 'json', str(path)],
        check=True, capture_output=True, text=True,
    )
    return json.loads(result.stdout)


def duration(path: Path) -> float:
    return float(probe(path)['format']['duration'])


def font(size: int):
    path = next((p for p in FONT_CANDIDATES if p.exists()), None)
    if path is None:
        raise RuntimeError('A bold font is required to render captions')
    return ImageFont.truetype(str(path), size)


def lines(draw, value: str, face, max_width: int) -> list[str]:
    result, current = [], ''
    for word in value.split():
        trial = f'{current} {word}'.strip()
        if draw.textlength(trial, font=face) <= max_width:
            current = trial
        else:
            if not current:
                raise ValueError(f'Word too wide for layout: {word}')
            result.append(current)
            current = word
    if current:
        result.append(current)
    return result


def text_box(draw, value, xy, width, *, max_size, min_size, max_lines,
             ink='white', fill='#101010', padding=22, gap=12):
    x, y = xy
    for size in range(max_size, min_size - 1, -2):
        face = font(size)
        wrapped = lines(draw, value, face, width - 2 * padding)
        if len(wrapped) <= max_lines:
            break
    else:
        raise ValueError(f'Text does not fit: {value}')
    line_height = size + gap
    height = len(wrapped) * line_height + padding * 2 - gap
    draw.rounded_rectangle((x, y, x + width, y + height), radius=10, fill=fill)
    for index, line in enumerate(wrapped):
        draw.text((x + padding, y + padding + index * line_height), line,
                  fill=ink, font=face, stroke_width=0)
    return height


def backdrop(card: Path) -> Image.Image:
    with Image.open(card) as original:
        image = ImageOps.fit(original.convert('RGB'), SIZE, method=Image.Resampling.LANCZOS)
    image = image.filter(ImageFilter.GaussianBlur(30)).convert('RGBA')
    shade = Image.new('RGBA', SIZE, (0, 0, 0, 152))
    return Image.alpha_composite(image, shade)


def brand(draw, lane: str, *, dark=False):
    draw.rectangle((55, 72, 445, 142), fill='#FFD72E')
    draw.text((75, 86), lane, font=font(34), fill='#101010')
    draw.rounded_rectangle((715, 72, 1025, 142), radius=8, fill='#101010')
    draw.text((735, 88), 'IL TORONTINO', font=font(31), fill='#FFFFFF')


def draw_cover(card: Path, story: dict, target: Path):
    canvas = backdrop(card)
    draw = ImageDraw.Draw(canvas)
    brand(draw, story['lane'], dark=True)
    text_box(draw, story['title'].upper(), (55, 520), 970,
             max_size=86, min_size=50, max_lines=4, fill='#101010')
    draw.rectangle((55, 1400, 1025, 1411), fill='#FFD72E')
    draw.text((60, 1440), 'TORONTO · ' + story['as_of'], font=font(32), fill='#FFFFFF')
    canvas.convert('RGB').save(target, quality=94)


def draw_scene_overlay(story: dict, text: str, target: Path):
    canvas = Image.new('RGBA', SIZE, (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    brand(draw, story['lane'])
    text_box(draw, text, (55, 1120), 970, max_size=62, min_size=42,
             max_lines=5, fill='#111111', ink='#FFFFFF')
    draw.rectangle((55, 1580, 1025, 1592), fill='#FFD72E')
    canvas.save(target)


def draw_end(story: dict, target: Path):
    canvas = Image.new('RGB', SIZE, '#101010')
    draw = ImageDraw.Draw(canvas)
    brand(draw, story['lane'], dark=True)
    text_box(draw, 'COSA CAMBIA PER ME?', (55, 520), 970,
             max_size=78, min_size=58, max_lines=2, fill='#FFD72E', ink='#101010')
    text_box(draw, 'Fonte: ' + story['source_name'], (55, 840), 970,
             max_size=52, min_size=38, max_lines=3)
    draw.text((55, 1500), 'Fonte completa nella caption', font=font(37), fill='#FFFFFF')
    draw.text((55, 1570), 'Verificato il ' + story['as_of'], font=font(34), fill='#FFFFFF')
    canvas.save(target, quality=94)


def italian_voice() -> str:
    voices = subprocess.run(['say', '-v', '?'], check=True, capture_output=True, text=True).stdout
    italian = [line.split(' it_IT')[0].strip() for line in voices.splitlines() if ' it_IT ' in line]
    if not italian:
        raise RuntimeError('No Italian macOS speech voice is installed')
    return 'Alice' if any(name.startswith('Alice') for name in italian) else italian[0]


def speech(text: str, target: Path, chosen_voice: str):
    intermediate = target.with_suffix('.aiff')
    run('say', '-v', chosen_voice, '-o', intermediate, text)
    run('ffmpeg', '-v', 'error', '-y', '-i', intermediate, '-ar', '48000',
        '-ac', '2', '-c:a', 'aac', '-b:a', '160k', target)
    intermediate.unlink()
    if not any(s.get('codec_type') == 'audio' for s in probe(target)['streams']):
        raise RuntimeError('macOS did not produce audible narration')


def encode_visual(source: Path, overlay: Path | None, target: Path, seconds: float,
                  *, moving: bool):
    if moving:
        args = ['ffmpeg', '-v', 'error', '-y', '-stream_loop', '-1', '-i', str(source)]
    else:
        args = ['ffmpeg', '-v', 'error', '-y', '-loop', '1', '-framerate', str(FPS), '-i', str(source)]
    filters = '[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1[base]'
    if overlay:
        args += ['-i', str(overlay)]
        filters += ';[base][1:v]overlay=0:0:format=auto,format=yuv420p[out]'
    else:
        filters += ';[base]format=yuv420p[out]'
    run(*args, '-filter_complex', filters, '-map', '[out]', '-t', f'{seconds:.3f}',
        '-r', str(FPS), '-an', '-c:v', 'libx264', '-preset', 'veryfast',
        '-crf', '21', '-pix_fmt', 'yuv420p', target)


def concat_video(paths: list[Path], target: Path):
    manifest = target.with_suffix('.txt')
    manifest.write_text(''.join(f"file '{p.resolve()}'\n" for p in paths))
    run('ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', manifest,
        '-c', 'copy', target)


def concat_audio(paths: list[Path], target: Path):
    args = ['ffmpeg', '-v', 'error', '-y']
    for path in paths:
        args += ['-i', str(path)]
    inputs = ''.join(f'[{i}:a]' for i in range(len(paths)))
    args += ['-filter_complex', f'{inputs}concat=n={len(paths)}:v=0:a=1[a]',
             '-map', '[a]', '-c:a', 'aac', '-b:a', '160k', str(target)]
    run(*args)


def validate(story: dict, card: Path):
    required = ('id', 'lane', 'title', 'as_of', 'source_name', 'source_url', 'caption', 'segments')
    missing = [key for key in required if not story.get(key)]
    if missing:
        raise ValueError('Missing story fields: ' + ', '.join(missing))
    if not card.is_file() or not story['source_url'].startswith('https://'):
        raise ValueError('Cover and primary source URL are required')
    if not 2 <= len(story['segments']) <= 8:
        raise ValueError('Use 2–8 short spoken segments')
    if any(len(segment.split()) > 22 for segment in story['segments']):
        raise ValueError('A spoken segment is too long for the on-screen caption')


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make(story_id: str, mode: str, video_dir: Path | None, audio_dir: Path | None):
    for binary in ('ffmpeg', 'ffprobe'):
        if not shutil.which(binary):
            raise RuntimeError(binary + ' is required')
    if audio_dir is None and not shutil.which('say'):
        raise RuntimeError('macOS say is unavailable; supply --audio-dir')
    dossier = ROOT / 'pilots' / f'{story_id}.json'
    story = json.loads(dossier.read_text(encoding='utf-8'))
    card = ROOT / story['cover']
    validate(story, card)
    out = ROOT / 'output' / story_id / mode
    out.mkdir(parents=True, exist_ok=True)
    cover = out / 'cover.jpg'
    ending = out / 'end.jpg'
    draw_cover(card, story, cover)
    draw_end(story, ending)
    preview_background = out / 'preview_background.jpg'
    if mode == 'preview':
        backdrop(card).convert('RGB').save(preview_background, quality=92)
    audio_paths, visual_paths = [], []
    footage = []
    if mode == 'production':
        if video_dir is None:
            raise ValueError('Production needs --video-dir')
        footage_file = video_dir / 'footage.json'
        if not footage_file.is_file():
            raise ValueError('Production needs footage.json with source and license for each clip')
        footage = json.loads(footage_file.read_text(encoding='utf-8'))
        if (not isinstance(footage, list) or len(footage) != len(story['segments'])
                or any(not isinstance(item, dict) or not item.get('source_url', '').startswith('https://')
                       or not item.get('license') or item.get('reviewed') is not True for item in footage)):
            raise ValueError('Every scene needs a reviewed source URL and license')
    chosen_voice = italian_voice() if audio_dir is None else 'supplied_audio'
    for index, segment in enumerate(story['segments'], start=1):
        audio = out / f'audio_{index:02}.m4a'
        if audio_dir is None:
            speech(segment, audio, chosen_voice)
        else:
            source_audio = audio_dir / f'{index:02}.m4a'
            if not source_audio.is_file() or not any(s.get('codec_type') == 'audio' for s in probe(source_audio)['streams']):
                raise ValueError(f'Missing usable narration: {source_audio}')
            shutil.copyfile(source_audio, audio)
        audio_paths.append(audio)
    lengths = [duration(p) for p in audio_paths]
    if lengths[0] <= COVER_SECONDS:
        raise ValueError('Opening narration must outlast the cover')
    encode_visual(cover, None, out / 'video_00.mp4', COVER_SECONDS, moving=False)
    visual_paths.append(out / 'video_00.mp4')
    for index, (segment, seconds) in enumerate(zip(story['segments'], lengths), start=1):
        overlay = out / f'overlay_{index:02}.png'
        draw_scene_overlay(story, segment, overlay)
        if mode == 'production':
            source = video_dir / f'{index:02}.mp4'
            if not source.is_file() or not any(s.get('codec_type') == 'video' for s in probe(source)['streams']):
                raise ValueError(f'Missing real footage: {source}')
            moving = True
        else:
            source = preview_background
            moving = False
        visual = out / f'video_{index:02}.mp4'
        encode_visual(source, overlay, visual,
                      seconds - COVER_SECONDS if index == 1 else seconds,
                      moving=moving)
        visual_paths.append(visual)
    final_card = out / 'video_end.mp4'
    encode_visual(ending, None, final_card, END_SECONDS, moving=False)
    visual_paths.append(final_card)
    silent = out / 'silent.mp4'
    narration = out / 'narration.m4a'
    concat_video(visual_paths, silent)
    concat_audio(audio_paths, narration)
    export = out / 'reel.mp4'
    run('ffmpeg', '-v', 'error', '-y', '-i', silent, '-i', narration,
        '-filter_complex', f'[1:a]apad=pad_dur={END_SECONDS + .5}[a]',
        '-map', '0:v', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac',
        '-b:a', '160k', '-t', f'{duration(silent):.3f}', '-movflags', '+faststart', export)
    media = probe(export)
    video = next(s for s in media['streams'] if s['codec_type'] == 'video')
    audio = [s for s in media['streams'] if s['codec_type'] == 'audio']
    if (video['width'], video['height']) != SIZE or not audio or duration(export) > 60:
        raise ValueError('Export failed vertical, audio or 60-second quality gate')
    credits = '\n'.join(f"Video {index}: {item['source_url']} ({item['license']})"
                        for index, item in enumerate(footage, start=1))
    caption = story['caption'] + '\n\n' + story['source_url']
    if credits:
        caption += '\n\n' + credits
    (out / 'caption.txt').write_text(caption + '\n', encoding='utf-8')
    receipt = {'id': story_id, 'mode': mode, 'voice': chosen_voice, 'status': 'PRIVATE_REVIEW',
               'publishable_visuals': mode == 'production', 'source_url': story['source_url'],
               'as_of': story['as_of'], 'duration_seconds': round(duration(export), 2),
               'dimensions': list(SIZE), 'video_sha256': sha(export),
               'cover_sha256': sha(cover), 'caption_sha256': sha(out / 'caption.txt'),
               'source_card_sha256': sha(card),
               'footage': [{**item, 'sha256': sha(video_dir / f'{index:02}.mp4')}
                           for index, item in enumerate(footage, start=1)]}
    (out / 'manifest.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps({'reel': str(export), 'cover': str(cover), **receipt}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('id', choices=('ttc', 'express-entry', 'cittadinanza'))
    parser.add_argument('--mode', choices=('preview', 'production'), default='preview')
    parser.add_argument('--video-dir', type=Path)
    parser.add_argument('--audio-dir', type=Path)
    args = parser.parse_args()
    make(args.id, args.mode, args.video_dir, args.audio_dir)
