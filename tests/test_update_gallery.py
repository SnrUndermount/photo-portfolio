import json
import os
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from tools.update_gallery import EXPORT_VERSION, PREFIX, build, sha256


def rows(index):
    return json.loads(index.read_text(encoding='utf-8').strip()[len(PREFIX):-1])


def photo_id(path):
    return f'{EXPORT_VERSION}-{sha256(path)[:24]}'


def jpeg(path, color, date):
    exif = Image.Exif()
    exif[36867] = date
    Image.new('RGB', (160, 90), color).save(path, exif=exif)


class GalleryExportTest(unittest.TestCase):
    def test_duplicates_orientation_metadata_and_removal(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / 'source'
            destination = root / 'site'
            source.mkdir()
            destination.mkdir()
            original = source / '01.jpg'
            second = source / '02.png'
            exif = Image.Exif()
            exif[274] = 6
            exif[315] = 'Private author field'
            Image.new('RGB', (160, 90), 'blue').save(original, exif=exif)
            (source / 'exact copy.jpg').write_bytes(original.read_bytes())
            Image.new('RGB', (140, 80), 'red').save(second)
            index = destination / 'gallery-data.js'
            build(source, destination, dry_run=True)
            self.assertFalse(index.exists())
            build(source, destination)
            entries = rows(index)
            photos = destination / 'assets' / 'photos'
            self.assertEqual(len(entries), 2)
            self.assertEqual(len(list(photos.glob('*.webp'))), 4)
            with Image.open(photos / (photo_id(original) + '-large.webp')) as image:
                self.assertEqual(image.size, (90, 160))
                self.assertFalse(image.getexif())
            with Image.open(original) as image:
                self.assertEqual(image.getexif()[315], 'Private author field')
            before = index.stat().st_mtime_ns
            build(source, destination)
            self.assertEqual(index.stat().st_mtime_ns, before)
            second.unlink()
            build(source, destination)
            self.assertEqual(len(list(photos.glob('*.webp'))), 2)

    def test_existing_by_capture_new_batches_first_without_bumping_duplicates(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / 'source'
            destination = root / 'site'
            source.mkdir()
            destination.mkdir()
            index = destination / 'gallery-data.js'
            older = source / '01.jpg'
            newer = source / '99.jpg'
            jpeg(older, 'blue', '2022:01:01 00:00:00')
            jpeg(newer, 'red', '2024:01:01 00:00:00')
            os.utime(older, (1700000000, 1700000000))
            os.utime(newer, (1600000000, 1600000000))
            build(source, destination)
            self.assertEqual([r['id'] for r in rows(index)], [photo_id(newer), photo_id(older)])
            added_1 = source / 'vacation.jpg'
            added_2 = source / 'family.jpg'
            jpeg(added_1, 'yellow', '2018:01:01 00:00:00')
            jpeg(added_2, 'purple', '2020:01:01 00:00:00')
            (source / 'exact copy.jpg').write_bytes(newer.read_bytes())
            build(source, destination)
            expected = [photo_id(added_2), photo_id(added_1), photo_id(newer), photo_id(older)]
            self.assertEqual([r['id'] for r in rows(index)], expected)
            added_1.rename(source / 'new name.jpg')
            build(source, destination)
            self.assertEqual([r['id'] for r in rows(index)], expected)
            build(source, destination, sort_all_by_capture=True)
            self.assertEqual([r['id'] for r in rows(index)], [expected[i] for i in (2, 3, 0, 1)])

    def test_empty_source_is_not_published(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / 'source'
            destination = root / 'site'
            source.mkdir()
            destination.mkdir()
            index = destination / 'gallery-data.js'
            index.write_text('existing manifest')
            with self.assertRaises(ValueError):
                build(source, destination)
            self.assertEqual(index.read_text(), 'existing manifest')


if __name__ == '__main__':
    unittest.main()