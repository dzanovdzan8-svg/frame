"""Фикстуры, нужные только тестам приложения trips."""
from io import BytesIO

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image


@pytest.fixture
def png_file():
    """Небольшая настоящая PNG-картинка для загрузки в форму."""
    buffer = BytesIO()
    Image.new("RGB", (40, 30), (30, 120, 160)).save(buffer, "PNG")
    return SimpleUploadedFile("photo.png", buffer.getvalue(), "image/png")
