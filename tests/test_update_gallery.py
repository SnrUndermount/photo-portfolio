import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from tools.update_gallery import PREFIX, build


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
            contents = index.read_text(encoding='utf-8')
            entries = json.loads(contents.strip()[len(PREFIX):-1])
            photos = destination / 'assets' / 'photos'
            self.assertEqual(len(entries), 2)
            self.assertEqual(len(list(photos.glob('*.webp'))), 4)
            with Image.open(photos / (entries[0]['id'] + '-large.webp')) as image:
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