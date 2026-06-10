"""Shared test fixtures: isolated in-memory database, fake LLM, API client.

Each test gets a fresh in-memory SQLite database and a deterministic
FakeProvider via dependency overrides — tests never touch the real app.db,
Ollama, or any cloud API.
"""

import hashlib
from collections.abc import AsyncIterator, Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_llm_provider
from app.config import get_settings
from app.database import Base, get_db
from app.main import app
from app.services.llm.base import LLMProvider


class FakeProvider(LLMProvider):
    """Deterministic in-process stand-in for Ollama/Gemini.

    Embeddings are stable bag-of-words hash vectors, so texts sharing words
    really are closer in cosine space — retrieval ranking is testable without
    a model. Generation streams a fixed answer.
    """

    DIM = 32
    ANSWER = ["This is ", "a fake ", "answer."]

    def __init__(self, model_name: str = "embed") -> None:
        self.model_name = model_name
        self.embed_calls: list[list[str]] = []

    @property
    def embed_model_id(self) -> str:
        return f"fake/{self.model_name}"

    async def embed(self, texts: list[str]) -> list[list[float]]:
        self.embed_calls.append(texts)
        vectors = []
        for text in texts:
            vector = [0.0] * self.DIM
            for token in text.lower().split():
                digest = hashlib.md5(token.encode()).digest()
                vector[digest[0] % self.DIM] += 1.0
            vectors.append(vector)
        return vectors

    async def generate_stream(self, system: str, user: str) -> AsyncIterator[str]:
        for delta in self.ANSWER:
            yield delta


@pytest.fixture(autouse=True)
def isolated_settings(tmp_path, monkeypatch: pytest.MonkeyPatch) -> Generator[None, None, None]:
    """Point uploads at a per-test temp dir and reset the settings cache."""
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "uploads"))
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()

# StaticPool keeps the single in-memory DB alive across connections within a test.
test_engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestSessionLocal = sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False)


@pytest.fixture()
def db() -> Generator[Session, None, None]:
    """Create all tables, yield a session, then drop everything."""
    Base.metadata.create_all(test_engine)
    session = TestSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(test_engine)


@pytest.fixture()
def fake_llm() -> FakeProvider:
    """The deterministic LLM double injected into the app under test."""
    return FakeProvider()


@pytest.fixture()
def client(db: Session, fake_llm: FakeProvider) -> Generator[TestClient, None, None]:
    """TestClient wired to the test database and the fake LLM provider."""

    def override_get_db() -> Generator[Session, None, None]:
        yield db

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_llm_provider] = lambda: fake_llm
    # raise_server_exceptions=False lets us assert on the 500 envelope too.
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def register_and_login(client: TestClient, email: str = "ada@example.com") -> str:
    """Helper: create an account and return a valid Bearer token."""
    response = client.post(
        "/api/auth/register", json={"email": email, "password": "s3cret-pass"}
    )
    assert response.status_code == 201, response.text
    response = client.post(
        "/api/auth/login", data={"username": email, "password": "s3cret-pass"}
    )
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


@pytest.fixture()
def auth_headers(client: TestClient) -> dict[str, str]:
    """Headers for a freshly registered, logged-in user."""
    token = register_and_login(client)
    return {"Authorization": f"Bearer {token}"}
