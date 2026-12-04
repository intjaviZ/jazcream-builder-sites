from __future__ import annotations

import re
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

# Minimal valid binary headers for image formats
VALID_PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n"
    b"\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
    b"\x00\x00\x00\x00IEND\xaeB`\x82"
)
VALID_JPEG_BYTES = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9"
VALID_WEBP_BYTES = b"RIFF\x18\x00\x00\x00WEBPVP8 \x0c\x00\x00\x00\x30\x01\x00\x9d\x01\x2a\x01\x00\x01\x00\x00\x00"
VALID_SVG_BYTES = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><circle cx="5" cy="5" r="4"/></svg>'


@pytest.mark.parametrize(
    ("upload_name", "content_type", "payload", "expected_ext"),
    [
        ("Mi Logo Docker!!.png", "image/png", VALID_PNG_BYTES, ".png"),
        ("Foto Charla.JPEG", "image/jpeg", VALID_JPEG_BYTES, ".jpg"),
        ("icono_python.webp", "image/webp", VALID_WEBP_BYTES, ".webp"),
        ("vector-clean.svg", "image/svg+xml", VALID_SVG_BYTES, ".svg"),
    ],
)
def test_upload_get_and_delete_valid_landing_assets(
    client: TestClient,
    settings: Settings,
    upload_name: str,
    content_type: str,
    payload: bytes,
    expected_ext: str,
) -> None:
    upload = client.post(
        "/api/v1/landing/assets",
        files={"file": (upload_name, payload, content_type)},
    )
    assert upload.status_code == 201
    body = upload.json()
    filename = body["filename"]
    assert re.fullmatch(
        rf"[a-z0-9-]+-[a-f0-9]{{8}}{re.escape(expected_ext)}", filename
    )
    assert body["relative_url"] == f"assets/{filename}"
    assert body["public_url"] == f"https://misitio.com/landing/assets/{filename}"
    assert body["content_type"] == content_type
    assert body["size_bytes"] == len(payload)

    asset_file = settings.output_dir / "landing" / "assets" / filename
    assert asset_file.is_file()
    assert asset_file.read_bytes() == payload
    # No leftover temporary files
    assert not list((settings.output_dir / "landing" / "assets").glob(".tmp-*"))

    # GET returns exact bytes and matching Content-Type
    fetched = client.get(f"/api/v1/landing/assets/{filename}")
    assert fetched.status_code == 200
    assert fetched.content == payload
    assert fetched.headers["content-type"].startswith(content_type)
    assert fetched.headers.get("x-content-type-options") == "nosniff"

    # DELETE removes the file and is idempotent
    deleted1 = client.delete(f"/api/v1/landing/assets/{filename}")
    assert deleted1.status_code == 204
    assert deleted1.text == ""
    assert not asset_file.exists()

    deleted2 = client.delete(f"/api/v1/landing/assets/{filename}")
    assert deleted2.status_code == 204

    # GET after delete returns 404
    after_delete = client.get(f"/api/v1/landing/assets/{filename}")
    assert after_delete.status_code == 404
    assert after_delete.json()["error"]["code"] == "NOT_FOUND"


def test_upload_rejects_oversized_file(settings: Settings) -> None:
    small_limit_settings = replace(settings, landing_max_asset_bytes=64)
    limited_client = TestClient(create_app(settings=small_limit_settings))

    oversized_png = VALID_PNG_BYTES + (b"\x00" * 100)
    resp = limited_client.post(
        "/api/v1/landing/assets",
        files={"file": ("big.png", oversized_png, "image/png")},
    )
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "VALIDATION_ERROR"
    assert not (small_limit_settings.output_dir / "landing" / "assets").exists()


def test_upload_rejects_over_default_5mb_limit(client: TestClient) -> None:
    oversized = VALID_PNG_BYTES + (b"\x00" * (5 * 1024 * 1024))
    resp = client.post(
        "/api/v1/landing/assets",
        files={"file": ("huge.png", oversized, "image/png")},
    )
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize(
    ("filename", "content_type", "payload"),
    [
        ("anim.gif", "image/gif", b"GIF89a\x01\x00\x01\x00"),
        ("page.html", "text/html", b"<html><body>hi</body></html>"),
        ("mismatch.html", "image/png", VALID_PNG_BYTES),
        ("empty.png", "image/png", b""),
        ("fake.png", "image/png", b"not-a-real-png"),
        ("fake.jpg", "image/jpeg", b"not-a-real-jpeg"),
        ("fake.webp", "image/webp", b"RIFF0000NOTWEBP"),
        ("fake.svg", "image/svg+xml", b"<html>not svg</html>"),
    ],
)
def test_upload_rejects_disallowed_mime_extension_or_magic_bytes(
    client: TestClient,
    settings: Settings,
    filename: str,
    content_type: str,
    payload: bytes,
) -> None:
    resp = client.post(
        "/api/v1/landing/assets",
        files={"file": (filename, payload, content_type)},
    )
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "VALIDATION_ERROR"
    assert not (settings.output_dir / "landing" / "assets").exists()


@pytest.mark.parametrize(
    "malicious_svg",
    [
        b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
        b'<svg xmlns="http://www.w3.org/2000/svg"><SCRIPT>alert(1)</SCRIPT></svg>',
        b'<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"></svg>',
        b'<svg xmlns="http://www.w3.org/2000/svg"><image href="x" onerror = "alert(1)"/></svg>',
        b'<svg xmlns="http://www.w3.org/2000/svg"><a href="javascript:alert(1)">x</a></svg>',
    ],
)
def test_upload_rejects_dangerous_svg(
    client: TestClient,
    settings: Settings,
    malicious_svg: bytes,
) -> None:
    resp = client.post(
        "/api/v1/landing/assets",
        files={"file": ("icon.svg", malicious_svg, "image/svg+xml")},
    )
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "VALIDATION_ERROR"
    assert not (settings.output_dir / "landing" / "assets").exists()


def test_get_and_delete_asset_reject_path_traversal_and_invalid_names(
    client: TestClient,
) -> None:
    # Missing valid filename -> 404
    missing = client.get("/api/v1/landing/assets/no-existe-12345678.png")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "NOT_FOUND"

    # Encoded traversal and nested paths -> 400 VALIDATION_ERROR
    bad_paths = [
        "..%2Fsecret.png",
        "..%2F..%2Fetc%2Fpasswd",
        "sub/file.png",
        "secret.txt",
        ".hidden.png",
    ]
    for bad_path in bad_paths:
        get_resp = client.get(f"/api/v1/landing/assets/{bad_path}")
        assert get_resp.status_code == 400, f"GET {bad_path} -> {get_resp.status_code}"
        assert get_resp.json()["error"]["code"] == "VALIDATION_ERROR"

        del_resp = client.delete(f"/api/v1/landing/assets/{bad_path}")
        assert del_resp.status_code == 400, f"DELETE {bad_path} -> {del_resp.status_code}"
        assert del_resp.json()["error"]["code"] == "VALIDATION_ERROR"
