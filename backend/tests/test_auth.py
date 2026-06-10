"""Tests for registration, login, and token-protected access."""

from fastapi.testclient import TestClient

from tests.conftest import register_and_login


class TestRegister:
    def test_register_creates_user(self, client: TestClient) -> None:
        response = client.post(
            "/api/auth/register",
            json={"email": "ada@example.com", "password": "s3cret-pass"},
        )
        assert response.status_code == 201
        body = response.json()
        assert body["email"] == "ada@example.com"
        assert "id" in body and "created_at" in body
        # The password (or its hash) must never appear in the response.
        assert "password" not in response.text
        assert "hashed_password" not in response.text

    def test_duplicate_email_conflicts(self, client: TestClient) -> None:
        payload = {"email": "ada@example.com", "password": "s3cret-pass"}
        assert client.post("/api/auth/register", json=payload).status_code == 201
        response = client.post("/api/auth/register", json=payload)
        assert response.status_code == 409
        assert response.json()["code"] == "EMAIL_TAKEN"

    def test_email_uniqueness_is_case_insensitive(self, client: TestClient) -> None:
        first = client.post(
            "/api/auth/register",
            json={"email": "Ada@Example.com", "password": "s3cret-pass"},
        )
        assert first.status_code == 201
        response = client.post(
            "/api/auth/register",
            json={"email": "ada@example.com", "password": "s3cret-pass"},
        )
        assert response.status_code == 409

    def test_short_password_rejected(self, client: TestClient) -> None:
        response = client.post(
            "/api/auth/register",
            json={"email": "ada@example.com", "password": "short"},
        )
        assert response.status_code == 422
        assert response.json()["code"] == "VALIDATION_ERROR"


class TestLogin:
    def test_login_returns_usable_token(self, client: TestClient) -> None:
        token = register_and_login(client)
        response = client.get(
            "/api/auth/me", headers={"Authorization": f"Bearer {token}"}
        )
        assert response.status_code == 200
        assert response.json()["email"] == "ada@example.com"

    def test_wrong_password_unauthorized(self, client: TestClient) -> None:
        client.post(
            "/api/auth/register",
            json={"email": "ada@example.com", "password": "s3cret-pass"},
        )
        response = client.post(
            "/api/auth/login",
            data={"username": "ada@example.com", "password": "wrong-pass"},
        )
        assert response.status_code == 401
        assert response.json()["code"] == "BAD_CREDENTIALS"

    def test_unknown_email_same_error_as_wrong_password(
        self, client: TestClient
    ) -> None:
        response = client.post(
            "/api/auth/login",
            data={"username": "nobody@example.com", "password": "whatever-pass"},
        )
        assert response.status_code == 401
        # Identical envelope for both failure modes -> no account enumeration.
        assert response.json()["code"] == "BAD_CREDENTIALS"


class TestProtectedRoutes:
    def test_me_without_token_unauthorized(self, client: TestClient) -> None:
        response = client.get("/api/auth/me")
        assert response.status_code == 401
        assert response.json()["code"] == "UNAUTHORIZED"

    def test_me_with_garbage_token_unauthorized(self, client: TestClient) -> None:
        response = client.get(
            "/api/auth/me", headers={"Authorization": "Bearer not.a.jwt"}
        )
        assert response.status_code == 401
