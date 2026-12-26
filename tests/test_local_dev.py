"""Herramientas de desarrollo local: seed, correos por Mailpit e imágenes en disco."""
from io import BytesIO
from unittest import mock

import pytest
from werkzeug.datastructures import FileStorage

from app.seed import ensure_local_database
from app.utils import email as email_module
from app.utils import images as images_module


@pytest.mark.parametrize("uri", [
    "mongodb+srv://user:pass@cluster0.abc.mongodb.net/marketplace",
    "mongodb://db.example.com:27017/marketplace",
])
def test_la_seed_no_corre_contra_bases_remotas(uri):
    with pytest.raises(SystemExit):
        ensure_local_database(uri)


def test_la_seed_acepta_mongo_local():
    ensure_local_database("mongodb://localhost:27017/marketplace?replicaSet=rs0")


def test_correo_por_mailpit(monkeypatch):
    monkeypatch.setattr(email_module.get_config(), "EMAIL_BACKEND", "mailpit")
    with mock.patch("smtplib.SMTP") as smtp:
        status = email_module.send_email(
            "ana@test.com", "Código", {"name": "Ana", "code": "1234"}, email_module.EmailType.VERIFICATION_CODE
        )

    assert status == 202
    sent = smtp.return_value.__enter__.return_value.send_message.call_args[0][0]
    assert sent["To"] == "ana@test.com"
    assert "1234" in sent.get_body(("plain",)).get_content()


def test_imagen_se_guarda_en_disco(monkeypatch, tmp_path):
    monkeypatch.setattr(images_module.get_config(), "STORAGE_BACKEND", "local")
    monkeypatch.setattr(images_module, "LOCAL_UPLOADS_DIR", tmp_path)
    image = FileStorage(stream=BytesIO(b"\x89PNG demo"), filename="foto.png", content_type="image/png")

    url = images_module.upload_image_to_s3(image)

    saved = list(tmp_path.iterdir())
    assert len(saved) == 1 and saved[0].read_bytes() == b"\x89PNG demo"
    assert url.endswith(f"/static/uploads/{saved[0].name}")
