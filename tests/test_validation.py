from io import BytesIO

import pytest
from fastapi import HTTPException
from PIL import Image

from app.main import _validate_image


def _image_bytes(fmt="PNG"):
    buffer = BytesIO()
    Image.new("RGB", (20, 20), "white").save(buffer, format=fmt)
    return buffer.getvalue()


def test_valid_png_is_accepted():
    assert _validate_image(_image_bytes(), "image/png", "recibo.png") == ".png"


def test_valid_jpeg_by_extension_when_content_type_is_generic():
    assert _validate_image(_image_bytes("JPEG"), "application/octet-stream", "recibo.jpg") == ".jpg"


def test_empty_file_is_rejected():
    with pytest.raises(HTTPException) as exc:
        _validate_image(b"", "image/png", "recibo.png")
    assert exc.value.status_code == 400


def test_unsupported_type_is_rejected():
    with pytest.raises(HTTPException) as exc:
        _validate_image(b"hola", "application/pdf", "recibo.pdf")
    assert exc.value.status_code == 415


def test_fake_image_content_is_rejected():
    with pytest.raises(HTTPException) as exc:
        _validate_image(b"no soy una imagen", "image/png", "recibo.png")
    assert exc.value.status_code == 400


def test_oversized_file_is_rejected(monkeypatch):
    import app.main as main_module

    monkeypatch.setattr(main_module, "MAX_UPLOAD_BYTES", 10)
    with pytest.raises(HTTPException) as exc:
        _validate_image(_image_bytes(), "image/png", "recibo.png")
    assert exc.value.status_code == 413
