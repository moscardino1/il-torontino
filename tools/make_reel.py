"""Make a private Il Torontino Reel in the style of the supplied v2 pilots."""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import math
import random
import re
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
SIZE = (1080, 1920)
FPS = 24
BLACK = (12, 13, 17)
BLUE = (25, 79, 195)
GREEN = (38, 154, 82)
WHITE = (245, 246, 246)
FONT = ROOT / 'assets/fonts/BarlowCondensed-ExtraBold.ttf'
LOGO = ROOT / 'ideas/logo/IMG_5894.png'


def run(args: list[str]):
    subprocess.run(args, check=True, stdout=subprocess.DEVNULL)


def probe(path: Path) -> dict:
    result = subprocess.run(['ffprobe', '-v', 'error', '-show_entries',
                             'format=duration:stream=codec_type,width,height',
                             '-of', 'json', str(path)], check=True, capture_output=True, text=True)
    return json.loads(result.stdout)


def seconds(path: Path) -> float:
    return float(probe(path)['format']['duration'])


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def condensed(size: int):
    return ImageFont.truetype(str(FONT), size)


def subtitle_font(size: int):
    for path in ('/System/Library/Fonts/Supplemental/Arial.ttf',
                 '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'):
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return condensed(size)


def cropped_logo() -> Image.Image:
    image = Image.open(LOGO).convert('RGBA')
    # The logo's dark exterior is connected to the corners; enclosed black
    # letters stay intact when only that exterior region is removed.
    ImageDraw.floodfill(image, (0, 0), (0, 0, 0, 0), thresh=28)
    bounds = image.getchannel('A').getbbox()
    if bounds is None:
        raise ValueError('Logo extraction failed')
    return image.crop(bounds)


def paste_logo(canvas: Image.Image, *, width: int, top: int):
    logo = cropped_logo()
    height = round(logo.height * width / logo.width)
    logo = logo.resize((width, height), Image.Resampling.LANCZOS)
    canvas.alpha_composite(logo, ((SIZE[0] - width) // 2 if width > 200 else SIZE[0] - width - 20, top))


def headline_bar(draw: ImageDraw.ImageDraw, item: dict, x: int, y: int, *, cover: bool):
    content = item['text'].upper()
    accent = item.get('highlight', '').upper()
    if accent and accent not in content:
        raise ValueError(f'Highlight missing from headline: {accent}')
    max_width = SIZE[0] - x - 36
    for size in range(93 if cover else 81, 45, -2):
        face = condensed(size)
        if draw.textlength(content, font=face) + 48 <= max_width:
            break
    else:
        raise ValueError(f'Headline is too long: {content}')
    width = round(draw.textlength(content, font=face)) + 48
    height = size + 21
    draw.rectangle((x, y, x + width, y + height), fill=BLACK)
    before, after = (content.split(accent, 1) if accent else (content, ''))
    left = x + 20
    draw.text((left, y - 5), before, font=face, fill=WHITE)
    left += draw.textlength(before, font=face)
    if accent:
        draw.text((left, y - 5), accent, font=face, fill=GREEN)
        left += draw.textlength(accent, font=face)
    if after:
        draw.text((left, y - 5), after, font=face, fill=WHITE)
    return height


def wrap(draw, text: str, face, width: int):
    rows, row = [], ''
    for word in text.split():
        candidate = (row + ' ' + word).strip()
        if draw.textlength(candidate, font=face) <= width:
            row = candidate
        else:
            if row:
                rows.append(row)
            row = word
    if row:
        rows.append(row)
    return rows


def scene_overlay(story: dict, scene: dict, path: Path):
    canvas = Image.new('RGBA', SIZE, (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    draw.rectangle((0, 0, SIZE[0], 5), fill=GREEN)
    lane = story['lane']
    lane_face = condensed(38)
    lane_width = round(draw.textlength(lane, font=lane_face)) + 33
    draw.rectangle((45, 68, 45 + lane_width, 117), fill=BLUE)
    draw.text((62, 66), lane, font=lane_face, fill=WHITE)
    paste_logo(canvas, width=213, top=36)
    cover = scene['type'] == 'cover'
    y = 294 if cover else 1043
    if not cover:
        draw.rectangle((45, y - 65, 45 + lane_width, y - 20), fill=BLACK)
        draw.text((59, y - 68), lane, font=condensed(35), fill=GREEN)
    for item in scene['headline']:
        y += headline_bar(draw, item, 45, y, cover=cover) + 9
    face = subtitle_font(38)
    english = wrap(draw, scene['english'], face, 975)
    if len(english) > 2:
        raise ValueError('English subtitle exceeds two lines')
    sub_y = 1416 if cover else max(1398, y + 27)
    height = 33 + len(english) * 51
    draw.rounded_rectangle((45, sub_y, 1035, sub_y + height), radius=12, fill=(0, 0, 0, 195))
    for index, row in enumerate(english):
        x = round((SIZE[0] - draw.textlength(row, font=face)) / 2)
        draw.text((x, sub_y + 14 + index * 51), row, font=face, fill=WHITE)
    canvas.save(path)


def end_card(story: dict, path: Path):
    canvas = Image.new('RGBA', SIZE, BLACK + (255,))
    draw = ImageDraw.Draw(canvas)
    paste_logo(canvas, width=630, top=218)
    source = 'FONTE: ' + story['source_name'].upper()
    for size in range(123, 44, -2):
        face = condensed(size)
        if draw.textlength(source, font=face) < 1013:
            break
    width = draw.textlength(source, font=face)
    draw.text(((SIZE[0] - width) / 2, 1058), source, font=face, fill=WHITE)
    draw.rectangle((477, 1218, 603, 1226), fill=GREEN)
    handle = '@thetorontino'
    face = condensed(72)
    draw.text(((SIZE[0] - draw.textlength(handle, font=face)) / 2, 1283), handle, font=face, fill=GREEN)
    for index, line in enumerate(story['credits'] + [f"Dati: {story['source_name']} · {story['as_of']}"]):
        face = subtitle_font(27)
        for size in range(26, 15, -1):
            if draw.textlength(line, font=face) <= 1013:
                break
            face = subtitle_font(size)
        draw.text(((SIZE[0] - draw.textlength(line, font=face)) / 2,
                   1733 + index * 38), line, font=face, fill=WHITE)
    canvas.convert('RGB').save(path, quality=95)


def recap_card(story: dict, scene: dict, path: Path):
    """The save-me slide: one row per item, name, where, when and price."""
    rows = scene['rows']
    if not 2 <= len(rows) <= 5:
        raise ValueError('A recap slide takes two to five rows')
    canvas = Image.new('RGBA', SIZE, BLACK + (255,))
    draw = ImageDraw.Draw(canvas)
    paste_logo(canvas, width=250, top=84)
    title = scene.get('title', 'RIEPILOGO').upper()
    face = condensed(76)
    width = round(draw.textlength(title, font=face)) + 44
    draw.rectangle((60, 452, 60 + width, 452 + 94), fill=BLUE)
    draw.text((82, 444), title, font=face, fill=WHITE)
    y = 640
    for row in rows:
        draw.text((60, y), row['name'].upper(), font=condensed(52), fill=WHITE)
        for offset, key, colour in ((70, 'where', WHITE), (112, 'when_price', GREEN)):
            text = row[key]
            size = 31
            while size > 18 and draw.textlength(text, font=subtitle_font(size)) > 960:
                size -= 1
            draw.text((60, y + offset), text, font=subtitle_font(size), fill=colour)
        draw.rectangle((60, y + 172, 1020, y + 176), fill=(62, 64, 70))
        y += 222
    footer = scene.get('footer')
    if footer:
        size = 32
        while size > 20 and draw.textlength(footer, font=subtitle_font(size)) > 940:
            size -= 1
        face = subtitle_font(size)
        draw.text(((SIZE[0] - draw.textlength(footer, font=face)) / 2, 1618), footer, font=face, fill=WHITE)
    handle = '@thetorontino'
    face = condensed(64)
    draw.text(((SIZE[0] - draw.textlength(handle, font=face)) / 2, 1748), handle, font=face, fill=GREEN)
    canvas.convert('RGB').save(path, quality=95)


async def edge_speech(text: str, voice: str, path: Path):
    import edge_tts
    await edge_tts.Communicate(text, voice).save(str(path))


LOCAL_TAGS = ('toronto', 'gta', 'torontolife')
MAX_TAGS = 6

STILLS = {'.jpg', '.jpeg', '.png'}


def encode_scene(visual: Path, overlay: Path, output: Path, start: float, duration: float):
    filter_graph = ('[0:v]fps=24,scale=1080:1920:force_original_aspect_ratio=increase,'
                    'crop=1080:1920,eq=contrast=1.04:saturation=1.08,setsar=1[bg];'
                    '[bg][1:v]overlay=0:0:format=auto,format=yuv420p[out]')
    if visual.suffix.lower() in STILLS:
        source = ['-loop', '1', '-framerate', str(FPS), '-i', str(visual)]
    else:
        source = ['-stream_loop', '-1', '-ss', str(start), '-i', str(visual)]
    run(['ffmpeg', '-v', 'error', '-y', *source,
         '-i', str(overlay), '-filter_complex', filter_graph, '-map', '[out]', '-t', f'{duration:.3f}',
         '-r', str(FPS), '-an', '-c:v', 'libx264', '-preset', 'medium', '-crf', '18',
         '-pix_fmt', 'yuv420p', str(output)])


def concat_video(paths: list[Path], output: Path):
    listing = output.with_suffix('.txt')
    listing.write_text(''.join(f"file '{path.resolve()}'\n" for path in paths))
    run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', str(listing),
         '-c', 'copy', str(output)])


def concat_audio(paths: list[Path], output: Path):
    args = ['ffmpeg', '-v', 'error', '-y']
    for path in paths:
        args += ['-i', str(path)]
    feeds = ''.join(f'[{i}:a]' for i in range(len(paths)))
    args += ['-filter_complex', f'{feeds}concat=n={len(paths)}:v=0:a=1[a]',
             '-map', '[a]', '-c:a', 'aac', '-b:a', '160k', str(output)]
    run(args)


def mean_audio_level(path: Path, duration: float, *, offset: float = 0) -> float:
    result = subprocess.run(
        ['ffmpeg', '-hide_banner', '-ss', str(offset), '-i', str(path), '-t', str(duration),
         '-af', 'volumedetect', '-f', 'null', '-'], check=True, capture_output=True, text=True)
    matches = re.findall(r'mean_volume: (-?[\d.]+|-inf) dB', result.stderr)
    if not matches:
        raise ValueError(f'Cannot measure audio level: {path}')
    return float(matches[-1])


def choose_music(duration: float) -> tuple[Path, dict]:
    metadata_path = ROOT / 'ideas/music_posts/nautico.json'
    metadata = json.loads(metadata_path.read_text(encoding='utf-8'))
    music = metadata_path.with_name(metadata['audio'])
    if (metadata['version'] != 'nautico-excerpts-mp3-v1' or
            metadata['sample_rate'] != 24000 or
            digest(music) != metadata['audio_sha256'] or
            abs(seconds(music) - metadata['total_samples'] / metadata['sample_rate']) > .1):
        raise ValueError('Nautico audio and track metadata do not match')
    rate = metadata['sample_rate']
    windows = metadata['tracks']
    previous_end = 0
    eligible = []
    for name, window in sorted(windows.items(), key=lambda item: item[1]['start_sample']):
        start, end = window['start_sample'], window['end_sample']
        if not (previous_end <= start < end <= metadata['total_samples']):
            raise ValueError(f'Invalid Nautico track window: {name}')
        previous_end = end
        if (end - start) / rate >= duration + .1:
            eligible.append((name, start / rate, end / rate))
    if not eligible:
        raise ValueError('No Nautico track is long enough for this reel')
    chooser = random.SystemRandom()
    name, start, end = chooser.choice(eligible)
    room_ms = math.floor((end - start - duration) * 1000)
    offset = start + chooser.randrange(room_ms + 1) / 1000
    return music, {'track': name, 'offset_seconds': round(offset, 3),
                   'source_sha256': metadata['audio_sha256'],
                   'metadata_sha256': digest(metadata_path)}


def hashtags_for(story: dict) -> str:
    """Local search tags first, then up to three topic tags, six in total."""
    topics = [tag.strip().lower().lstrip('#') for tag in story.get('hashtags', []) if tag.strip()]
    tags = list(LOCAL_TAGS)
    for tag in topics:
        if tag not in tags and len(tags) < MAX_TAGS:
            tags.append(tag)
    bad = [tag for tag in tags if not re.fullmatch(r'[a-z0-9]+', tag)]
    if bad:
        raise ValueError(f'Hashtags must be single lowercase words: {bad}')
    if len(tags) < 4:
        raise ValueError('Add at least one topic hashtag to the pilot')
    return ' '.join('#' + tag for tag in tags)


def build_caption(story: dict, track: str) -> str:
    caption = story['caption'] + '\n\n' + story['source_url']
    for line in story['credits']:
        caption += '\n' + line
    caption += '\nMusica: Nautico — ' + track
    caption += '\n' + hashtags_for(story)
    return caption


def make_reel(reel_id: str):
    if not all(shutil.which(tool) for tool in ('ffmpeg', 'ffprobe')):
        raise RuntimeError('ffmpeg and ffprobe are required')
    spec = ROOT / f'pilots/{reel_id}-reel.json'
    story = json.loads(spec.read_text(encoding='utf-8'))
    if story['id'] != reel_id:
        raise ValueError(f'Pilot id does not match its file name: {story["id"]}')
    if story.get('roundup') and not any(scene['type'] == 'recap' for scene in story['scenes']):
        raise ValueError('A roundup reel needs a recap table slide')
    if story['voice'] != 'it-IT-IsabellaNeural':
        raise ValueError('The reviewed Italian female voice is pinned to Isabella')
    out = ROOT / f'output/{reel_id}/v4'
    out.mkdir(parents=True, exist_ok=True)
    audio_paths, video_paths, media_sources = [], [], []
    seen_headlines = set()
    for index, scene in enumerate(story['scenes'], start=1):
        if scene['type'] == 'recap':
            card = out / f'recap_{index:02}.jpg'
            recap_card(story, scene, card)
            duration = float(scene.get('duration', 4.5))
            video = out / f'scene_{index:02}.mp4'
            run(['ffmpeg', '-v', 'error', '-y', '-loop', '1', '-framerate', str(FPS),
                 '-i', str(card), '-t', f'{duration:.3f}', '-an', '-c:v', 'libx264',
                 '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', str(video)])
            silence = out / f'silence_{index:02}.m4a'
            run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'anullsrc=r=24000:cl=mono',
                 '-t', f'{duration:.3f}', '-c:a', 'aac', '-b:a', '96k', str(silence)])
            video_paths.append(video)
            audio_paths.append(silence)
            continue
        signature = ' '.join(item['text'] for item in scene['headline']).strip().upper()
        if signature in seen_headlines:
            raise ValueError(f'Scene {index} repeats an earlier headline: {signature}')
        seen_headlines.add(signature)
        visual = ROOT / scene['visual']
        if not visual.is_file() or not scene['visual_source'].startswith('https://commons.wikimedia.org/'):
            raise ValueError(f'Missing verified Commons footage for scene {index}')
        overlay = out / f'overlay_{index:02}.png'
        scene_overlay(story, scene, overlay)
        audio = out / f'speech_{index:02}.mp3'
        audio_key = hashlib.sha256((story['voice'] + '\n' + scene['speech']).encode()).hexdigest()
        key_file = out / f'speech_{index:02}.sha256'
        if not (audio.is_file() and key_file.is_file() and key_file.read_text() == audio_key):
            earlier = ROOT / f'output/{reel_id}/v3' / audio.name
            earlier_key = earlier.with_suffix('.sha256')
            if earlier.is_file() and earlier_key.is_file() and earlier_key.read_text() == audio_key:
                shutil.copyfile(earlier, audio)
            else:
                asyncio.run(edge_speech(scene['speech'], story['voice'], audio))
            key_file.write_text(audio_key)
        if not any(stream['codec_type'] == 'audio' for stream in probe(audio)['streams']):
            raise ValueError(f'No narration for scene {index}')
        video = out / f'scene_{index:02}.mp4'
        encode_scene(visual, overlay, video, scene.get('start', 0), seconds(audio) + .15)
        audio_paths.append(audio)
        video_paths.append(video)
        media_sources.append({'url': scene['visual_source'], 'sha256': digest(visual)})
    closing = out / 'end.jpg'
    end_card(story, closing)
    end_video = out / 'scene_end.mp4'
    run(['ffmpeg', '-v', 'error', '-y', '-loop', '1', '-framerate', str(FPS), '-i', str(closing),
         '-t', '3.5', '-an', '-c:v', 'libx264', '-preset', 'medium', '-crf', '18',
         '-pix_fmt', 'yuv420p', str(end_video)])
    video_paths.append(end_video)
    silent = out / 'silent.mp4'
    narration = out / 'narration.m4a'
    concat_video(video_paths, silent)
    concat_audio(audio_paths, narration)
    reel = out / 'reel.mp4'
    reel_duration = seconds(silent)
    music, music_pick = choose_music(reel_duration)
    voice_level = mean_audio_level(narration, seconds(narration))
    bed_level = mean_audio_level(music, reel_duration, offset=music_pick['offset_seconds'])
    if not math.isfinite(voice_level) or not math.isfinite(bed_level):
        raise ValueError('Nautico mix has silent input')
    bed_gain = voice_level - bed_level - 18
    fade_start = max(0, reel_duration - .6)
    mix = (f'[1:a]apad=whole_dur={reel_duration:.3f},atrim=duration={reel_duration:.3f}[voice];'
           f'[2:a]atrim=duration={reel_duration:.3f},asetpts=PTS-STARTPTS,'
           f'volume={bed_gain:.2f}dB,afade=t=in:st=0:d=0.2,'
           f'afade=t=out:st={fade_start:.3f}:d=0.6[bed];'
           '[voice][bed]amix=inputs=2:duration=first:normalize=0,'
           'alimiter=limit=0.89:attack=5:release=50:level=false[a]')
    run(['ffmpeg', '-v', 'error', '-y', '-i', str(silent), '-i', str(narration),
         '-ss', str(music_pick['offset_seconds']), '-i', str(music),
         '-filter_complex', mix, '-map', '0:v', '-map', '[a]',
         '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-t', f'{seconds(silent):.3f}',
         '-movflags', '+faststart', str(reel)])
    cover = out / 'cover.jpg'
    run(['ffmpeg', '-v', 'error', '-y', '-ss', '0.5', '-i', str(reel), '-frames:v', '1', str(cover)])
    info = probe(reel)
    video = next(stream for stream in info['streams'] if stream['codec_type'] == 'video')
    if ((video['width'], video['height']) != SIZE or
            not any(stream['codec_type'] == 'audio' for stream in info['streams']) or seconds(reel) > 60):
        raise ValueError('Reel failed dimension, audio or duration gate')
    caption = build_caption(story, music_pick['track'])
    (out / 'caption.txt').write_text(caption + '\n', encoding='utf-8')
    receipt = {'id': reel_id, 'version': 'v4', 'status': 'PRIVATE_REVIEW', 'voice': story['voice'],
               'dimensions': list(SIZE), 'duration_seconds': round(seconds(reel), 2),
               'reel_sha256': digest(reel), 'source_sha256': digest(spec),
               'source_url': story['source_url'], 'footage': media_sources,
               'music': {**music_pick, 'gain_db': round(bed_gain, 2)}}
    (out / 'manifest.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps({'reel': str(reel), 'cover': str(cover), **receipt}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    pilots = tuple(sorted(path.name[:-len('-reel.json')]
                           for path in (ROOT / 'pilots').glob('*-reel.json')))
    parser.add_argument('id', choices=pilots)
    args = parser.parse_args()
    make_reel(args.id)
