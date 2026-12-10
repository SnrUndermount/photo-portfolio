#!/usr/bin/env python3
"""Export only public WebP derivatives and the static gallery index."""

import argparse
import hashlib
import io
import json
import os
import re
import sys
import tempfile
from datetime import datetime
from pathlib import Path

try:
    from PIL import Image, ImageCms, ImageOps
except ImportError:
    sys.exit('Требуется Pillow. Команда установки: python3 -m pip install --user Pillow')

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = Path.home() / 'Pictures' / 'портфолио'
SIZES = {'grid': (1120, 83), 'large': (2560, 87)}
EXPORT_VERSION = 'v1'
FORMATS = {'.jpg', '.jpeg', '.png', '.webp'}
PHOTO_FILE = re.compile(r'v\d+-[a-f0-9]{24}-(?:grid|large)\.webp\Z')
DESCRIPTIONS = [
    ('_DSC0703', 'Туман над зелёными склонами'),
    ('_DSC0805', 'Чайка в окне над морем'),
    ('_DSC0813', 'Портрет чайки на синем фоне'),
    ('_DSC0245', 'Каменная арка у моря'),
    ('_DSC1229', 'Тёмный лес'),
    ('DSC09714', 'Ступени среди деревьев'),
    ('_DSC1479', 'Оранжевая листва на тёмном фоне'),
    ('_DSC0495 (1)', 'Силуэты человека и собаки у моря'),
    ('_DSC0480', 'Оранжевый горизонт в сумерках'),
    ('_DSC0760', 'Скалистый берег и море'),
]
ALT = {stem.casefold(): description for stem, description in DESCRIPTIONS}
PREFIX = 'window.portfolioPhotos = '


def sha256(path):
    result = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            result.update(chunk)
    return result.hexdigest()


def replace(path, data):
    if path.exists() and path.read_bytes() == data:
        return
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
            temp = Path(f.name)
            f.write(data)
        os.chmod(temp, 0o644)
        temp.replace(path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def public_pixels(image):
    pixels = ImageOps.exif_transpose(image)
    profile = image.info.get('icc_profile')
    if pixels.mode in ('RGBA', 'LA') or 'transparency' in pixels.info:
        rgba = pixels.convert('RGBA')
        pixels = Image.new('RGB', rgba.size, 'white')
        pixels.paste(rgba, mask=rgba.getchannel('A'))
    if profile:
        try:
            pixels = ImageCms.profileToProfile(pixels, io.BytesIO(profile), ImageCms.createProfile('sRGB'), outputMode='RGB')
        except (ImageCms.PyCMSError, OSError):
            pixels = pixels.convert('RGB')
    else:
        pixels = pixels.convert('RGB')
    pixels.info.clear()
    return pixels


def photo_sort(path):
    # Prefer the original filename over an explicit copy of the same bytes.
    name = path.stem.casefold()
    duplicate_hint = int(bool(re.search(r'\b(?:копия|copy)\b', name)))
    return duplicate_hint, path.name.casefold(), path.name


def capture_time(path):
    try:
        with Image.open(path) as image:
            exif = image.getexif()
            date = exif.get_ifd(0x8769).get(36867) or exif.get(36867)
            if date:
                return datetime.strptime(date.strip('\x00 '), '%Y:%m:%d %H:%M:%S')
    except (OSError, ValueError, TypeError, AttributeError, SyntaxError):
        pass
    return datetime.fromtimestamp(path.stat().st_mtime)


def build(source, destination, dry_run=False, sort_all_by_capture=False):
    photos = destination / 'assets' / 'photos'
    listing = destination / 'gallery-data.js'
    if not source.is_dir():
        raise ValueError(f'Папка не найдена: {source}')
    if source.resolve() == destination.resolve() or destination.resolve() in source.resolve().parents:
        raise ValueError('Папка с исходниками должна быть вне папки публикации')
    candidates = sorted((p for p in source.iterdir() if p.is_file() and not p.is_symlink()
                         and not p.name.startswith('.') and p.suffix.lower() in FORMATS), key=photo_sort)
    if not candidates:
        raise ValueError('Нет подходящих изображений (JPG, PNG, WebP); галерея не изменена')
    try:
        previous = json.loads(listing.read_text(encoding='utf-8').strip()[len(PREFIX):].removesuffix(';'))
        cache = {item['id']: item for item in previous}
    except (OSError, ValueError, TypeError, KeyError):
        cache = {}
    seen = set()
    batch = []
    existing = {}
    previous_rank = {key: i for i, key in enumerate(cache)}
    needed = set()
    created = []
    new = duplicates = 0
    try:
        for source_file in candidates:
            fingerprint = sha256(source_file)
            if fingerprint in seen:
                duplicates += 1
                continue
            seen.add(fingerprint)
            key = f'{EXPORT_VERSION}-{fingerprint[:24]}'
            files = {kind: photos / f'{key}-{kind}.webp' for kind in SIZES}
            needed.update(path.name for path in files.values())
            info = cache.get(key)
            if info is not None and all(path.is_file() for path in files.values()):
                info = info.copy()
            else:
                new += 1
                try:
                    with Image.open(source_file) as image:
                        if getattr(image, 'is_animated', False):
                            raise ValueError('Анимированные файлы не поддерживаются')
                        pixels = public_pixels(image)
                        info = {'id': key, 'width': pixels.width, 'height': pixels.height}
                        for kind, (edge, quality) in SIZES.items():
                            version = pixels.copy()
                            version.thumbnail((edge, edge), Image.Resampling.LANCZOS)
                            info[f'{kind}Width'] = version.width
                            if not dry_run:
                                photos.mkdir(parents=True, exist_ok=True)
                                data = io.BytesIO()
                                version.save(data, format='WEBP', quality=quality, method=5)
                                if not files[kind].exists():
                                    created.append(files[kind])
                                replace(files[kind], data.getvalue())
                except (OSError, ValueError) as error:
                    raise ValueError(f'{source_file.name}: {error}') from error
            info['alt'] = ALT.get(source_file.stem.casefold(), '')
            if sort_all_by_capture or key not in cache:
                batch.append((capture_time(source_file), info))
            else:
                existing[key] = info
        entries = [info for _, info in sorted(batch, key=lambda item: item[0], reverse=True)]
        entries.extend(existing[key] for key in sorted(existing, key=previous_rank.__getitem__))
        if not dry_run:
            manifest = PREFIX + json.dumps(entries, indent=2, ensure_ascii=False) + ';\n'
            replace(listing, manifest.encode('utf-8'))
    except Exception:
        for path in created:
            path.unlink(missing_ok=True)
        raise
    stale = [p for p in photos.iterdir() if p.is_file() and PHOTO_FILE.fullmatch(p.name) and p.name not in needed] if photos.is_dir() else []
    if not dry_run:
        for path in stale:
            path.unlink()
    print(f'Фотографий: {len(entries)} · Полных дублей: {duplicates} · Новых/изменённых: {new} · Устаревших веб-файлов: {len(stale)}')
    if dry_run:
        print('Режим проверки: файлы не изменены.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=DEFAULT_SOURCE)
    parser.add_argument('--destination', type=Path, default=ROOT / 'docs')
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--sort-all-by-capture', action='store_true',
                        help='Заново отсортировать всю галерею по дате съёмки')
    args = parser.parse_args()
    try:
        build(args.source.expanduser(), args.destination.expanduser(), args.dry_run, args.sort_all_by_capture)
    except (ValueError, OSError, Image.DecompressionBombError) as error:
        parser.exit(1, f'Не удалось обновить галерею: {error}\n')


if __name__ == '__main__':
    main()