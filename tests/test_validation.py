import io
import unittest

from PIL import Image
from werkzeug.datastructures import FileStorage

from app.services.image_validator import ImageValidationError, validate_uploaded_image


def make_image_bytes(image_format: str = "PNG") -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", (64, 64), color=(13, 110, 253))
    img.save(buf, format=image_format)
    return buf.getvalue()


class ImageValidatorTests(unittest.TestCase):
    def test_accepts_valid_png_and_webp_and_jpeg(self):
        for ext, fmt in [("png", "PNG"), ("jpg", "JPEG"), ("jpeg", "JPEG"), ("webp", "WEBP")]:
            data = make_image_bytes(fmt)
            fs = FileStorage(stream=io.BytesIO(data), filename=f"product.{ext}")
            result = validate_uploaded_image(fs, max_bytes=1024 * 1024)
            self.assertEqual(result.image_format, fmt)
            self.assertEqual((result.width, result.height), (64, 64))

    def test_rejects_disallowed_extension(self):
        fs = FileStorage(stream=io.BytesIO(b"hello"), filename="malware.exe")
        with self.assertRaises(ImageValidationError):
            validate_uploaded_image(fs)

    def test_rejects_spoofed_extension_with_non_image_bytes(self):
        fs = FileStorage(stream=io.BytesIO(b"not-really-a-png"), filename="fake.png")
        with self.assertRaises(ImageValidationError):
            validate_uploaded_image(fs)

    def test_rejects_oversized_image(self):
        data = make_image_bytes("PNG")
        fs = FileStorage(stream=io.BytesIO(data), filename="big.png")
        with self.assertRaises(ImageValidationError):
            validate_uploaded_image(fs, max_bytes=10)


if __name__ == "__main__":
    unittest.main()
