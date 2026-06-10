"""Tests for document upload, listing, deletion, and ownership scoping."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.config import get_settings
from tests.conftest import register_and_login


def make_pdf(text: str) -> bytes:
    """Build a minimal but fully valid one-page PDF containing `text`."""
    content = f"BT /F1 24 Tf 72 720 Td ({text}) Tj ET".encode("ascii")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n%s\nendstream" % (len(content), content),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = []
    for number, obj in enumerate(objects, start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (number, obj)
    xref_at = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    for offset in offsets:
        out += b"%010d 00000 n \n" % offset
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
        len(objects) + 1,
        xref_at,
    )
    return bytes(out)


def upload(client: TestClient, headers: dict[str, str], filename: str, data: bytes):
    return client.post(
        "/api/documents", headers=headers, files={"file": (filename, data)}
    )


class TestUpload:
    def test_upload_txt(self, client: TestClient, auth_headers: dict) -> None:
        response = upload(client, auth_headers, "notes.txt", b"FastAPI is a framework.")
        assert response.status_code == 201, response.text
        body = response.json()
        assert body["filename"] == "notes.txt"
        assert body["content_type"] == "text/plain"
        assert body["size_bytes"] == len(b"FastAPI is a framework.")

    def test_upload_pdf(self, client: TestClient, auth_headers: dict) -> None:
        response = upload(client, auth_headers, "paper.pdf", make_pdf("Hello PDF"))
        assert response.status_code == 201, response.text
        assert response.json()["content_type"] == "application/pdf"

    def test_unsupported_extension_rejected(
        self, client: TestClient, auth_headers: dict
    ) -> None:
        response = upload(client, auth_headers, "virus.exe", b"MZ...")
        assert response.status_code == 415
        assert response.json()["code"] == "UNSUPPORTED_FILE_TYPE"

    def test_oversized_file_rejected(
        self, client: TestClient, auth_headers: dict, monkeypatch
    ) -> None:
        monkeypatch.setenv("MAX_UPLOAD_BYTES", "10")
        get_settings.cache_clear()
        response = upload(client, auth_headers, "big.txt", b"x" * 11)
        assert response.status_code == 413
        assert response.json()["code"] == "FILE_TOO_LARGE"

    def test_empty_file_rejected(self, client: TestClient, auth_headers: dict) -> None:
        response = upload(client, auth_headers, "empty.txt", b"   \n  ")
        assert response.status_code == 422
        assert response.json()["code"] == "NO_TEXT_CONTENT"

    def test_corrupt_pdf_rejected(self, client: TestClient, auth_headers: dict) -> None:
        response = upload(client, auth_headers, "broken.pdf", b"not a real pdf")
        assert response.status_code == 422

    def test_upload_requires_auth(self, client: TestClient) -> None:
        response = client.post("/api/documents", files={"file": ("a.txt", b"hi")})
        assert response.status_code == 401


class TestListAndDelete:
    def test_list_is_owner_scoped(self, client: TestClient) -> None:
        token_a = register_and_login(client, "a@example.com")
        token_b = register_and_login(client, "b@example.com")
        headers_a = {"Authorization": f"Bearer {token_a}"}
        headers_b = {"Authorization": f"Bearer {token_b}"}

        upload(client, headers_a, "mine.txt", b"alpha document")
        response = client.get("/api/documents", headers=headers_b)
        assert response.status_code == 200
        assert response.json() == []

        response = client.get("/api/documents", headers=headers_a)
        assert [d["filename"] for d in response.json()] == ["mine.txt"]

    def test_delete_removes_row_and_file(
        self, client: TestClient, auth_headers: dict
    ) -> None:
        created = upload(client, auth_headers, "gone.txt", b"to be deleted").json()
        upload_root = Path(get_settings().upload_dir)
        stored_files = list(upload_root.rglob("*.txt"))
        assert len(stored_files) == 1

        response = client.delete(f"/api/documents/{created['id']}", headers=auth_headers)
        assert response.status_code == 204
        assert client.get("/api/documents", headers=auth_headers).json() == []
        assert list(upload_root.rglob("*.txt")) == []

    def test_cannot_delete_someone_elses_document(self, client: TestClient) -> None:
        token_a = register_and_login(client, "a@example.com")
        token_b = register_and_login(client, "b@example.com")
        created = upload(
            client, {"Authorization": f"Bearer {token_a}"}, "mine.txt", b"alpha"
        ).json()

        response = client.delete(
            f"/api/documents/{created['id']}",
            headers={"Authorization": f"Bearer {token_b}"},
        )
        # 404, not 403: the API must not reveal that the id exists at all.
        assert response.status_code == 404
        assert response.json()["code"] == "DOCUMENT_NOT_FOUND"

    def test_delete_missing_document_404(
        self, client: TestClient, auth_headers: dict
    ) -> None:
        response = client.delete("/api/documents/9999", headers=auth_headers)
        assert response.status_code == 404
