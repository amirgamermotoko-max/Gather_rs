from __future__ import annotations

import io
import unittest

from PIL import Image, ImageDraw

from core.fingerprint import HASH_ALGORITHM, HASH_VERSION, dhash64


class MediaFingerprintTests(unittest.TestCase):
    @staticmethod
    def _sample_image(format_name: str) -> bytes:
        image = Image.new("RGB", (512, 384), "white")
        draw = ImageDraw.Draw(image)
        draw.rectangle((24, 22, 235, 350), fill=(20, 80, 170))
        draw.ellipse((245, 45, 470, 270), fill=(220, 45, 65))
        draw.line((15, 370, 490, 15), fill=(10, 10, 10), width=12)
        buffer = io.BytesIO()
        image.save(buffer, format=format_name, quality=84)
        return buffer.getvalue()

    def test_hash_is_compact_versioned_hex(self):
        value = dhash64(self._sample_image("PNG"))
        self.assertEqual(len(value), 16)
        self.assertEqual(int(value, 16) >= 0, True)
        self.assertEqual(HASH_ALGORITHM, "dhash64-v1")
        self.assertEqual(HASH_VERSION, 1)

    def test_hash_survives_normal_image_reencoding(self):
        original = dhash64(self._sample_image("PNG"))
        reencoded = dhash64(self._sample_image("JPEG"))
        distance = (int(original, 16) ^ int(reencoded, 16)).bit_count()
        self.assertLessEqual(distance, 6)

    def test_hash_matches_generated_webp_thumbnail(self):
        source = Image.new("RGB", (512, 384), "white")
        draw = ImageDraw.Draw(source)
        draw.rectangle((24, 22, 235, 350), fill=(20, 80, 170))
        draw.ellipse((245, 45, 470, 270), fill=(220, 45, 65))
        draw.line((15, 370, 490, 15), fill=(10, 10, 10), width=12)
        original = io.BytesIO()
        thumbnail = io.BytesIO()
        source.save(original, format="PNG")
        source.save(thumbnail, format="WEBP", quality=82)
        first = dhash64(original.getvalue())
        second = dhash64(thumbnail.getvalue())
        self.assertLessEqual((int(first, 16) ^ int(second, 16)).bit_count(), 6)

    def test_empty_media_is_rejected(self):
        with self.assertRaises(ValueError):
            dhash64(b"")


if __name__ == "__main__":
    unittest.main()
