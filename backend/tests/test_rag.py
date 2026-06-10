"""Tests for chunking, retrieval ranking, and the streaming query endpoint."""

import json

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Document
from app.services.rag import chunk_text


def parse_sse(body: str) -> list[tuple[str, object]]:
    """Parse an SSE body into (event, data) pairs."""
    events = []
    for block in body.strip().split("\n\n"):
        event_name, data = None, None
        for line in block.splitlines():
            if line.startswith("event:"):
                event_name = line[len("event:") :].strip()
            elif line.startswith("data:"):
                data = json.loads(line[len("data:") :].strip())
        if event_name is not None:
            events.append((event_name, data))
    return events


CATS = (
    "Cats are small carnivorous mammals. Domestic cats are valued for "
    "companionship and their ability to hunt rodents."
)
QUANTUM = (
    "Quantum computing uses qubits and superposition to perform certain "
    "computations exponentially faster than classical machines."
)


class TestChunking:
    def test_short_text_is_one_chunk(self) -> None:
        assert chunk_text("Hello world.") == ["Hello world."]

    def test_paragraphs_pack_up_to_chunk_size(self) -> None:
        text = f"{CATS}\n\n{QUANTUM}"
        assert chunk_text(text, chunk_size=800) == [text]
        # With a small budget the same paragraphs split apart cleanly.
        assert chunk_text(text, chunk_size=200, overlap=50) == [CATS, QUANTUM]

    def test_oversized_paragraph_windows_with_overlap(self) -> None:
        long_paragraph = " ".join(f"word{i}" for i in range(400))
        chunks = chunk_text(long_paragraph, chunk_size=200, overlap=50)
        assert len(chunks) > 1
        assert all(len(chunk) <= 200 for chunk in chunks)
        # Consecutive windows share their overlap region.
        assert chunks[1][:25] in chunks[0]

    def test_blank_text_yields_no_chunks(self) -> None:
        assert chunk_text("  \n\n   ") == []


class TestUploadIndexing:
    def test_upload_chunks_and_embeds(
        self, client: TestClient, auth_headers: dict, fake_llm
    ) -> None:
        response = client.post(
            "/api/documents",
            headers=auth_headers,
            files={"file": ("pets.txt", f"{CATS}\n\n{QUANTUM}".encode())},
        )
        assert response.status_code == 201, response.text
        body = response.json()
        assert body["chunk_count"] >= 1
        assert body["embedding_model"] == "fake/embed"
        assert fake_llm.embed_calls, "provider.embed was never called"


class TestQuery:
    def upload(self, client: TestClient, headers: dict) -> int:
        # Force one chunk per topic so retrieval ranking is observable.
        # ~700 chars per paragraph: too big to pack together, small enough
        # not to be windowed — exactly one chunk per topic.
        padding = "filler words " * 45
        content = f"{CATS} {padding}\n\n{QUANTUM} {padding}"
        response = client.post(
            "/api/documents",
            headers=headers,
            files={"file": ("mixed.txt", content.encode())},
        )
        assert response.status_code == 201, response.text
        assert response.json()["chunk_count"] == 2
        return response.json()["id"]

    def test_query_streams_sources_tokens_done(
        self, client: TestClient, auth_headers: dict
    ) -> None:
        document_id = self.upload(client, auth_headers)
        response = client.post(
            "/api/query",
            headers=auth_headers,
            json={"document_id": document_id, "question": "Tell me about cats and mammals"},
        )
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")

        events = parse_sse(response.text)
        names = [name for name, _ in events]
        assert names[0] == "sources"
        assert names[-1] == "done"
        assert names.count("token") == 3  # FakeProvider streams 3 deltas

        sources = events[0][1]
        assert sources[0]["text"].startswith("Cats are"), "cat chunk should rank first"
        tokens = "".join(data["text"] for name, data in events if name == "token")
        assert tokens == "This is a fake answer."

    def test_query_unknown_document_404(
        self, client: TestClient, auth_headers: dict
    ) -> None:
        response = client.post(
            "/api/query",
            headers=auth_headers,
            json={"document_id": 999, "question": "anything?"},
        )
        assert response.status_code == 404

    def test_query_other_users_document_404(self, client: TestClient) -> None:
        from tests.conftest import register_and_login

        token_a = register_and_login(client, "a@example.com")
        document_id = self.upload(client, {"Authorization": f"Bearer {token_a}"})
        token_b = register_and_login(client, "b@example.com")
        response = client.post(
            "/api/query",
            headers={"Authorization": f"Bearer {token_b}"},
            json={"document_id": document_id, "question": "anything?"},
        )
        assert response.status_code == 404

    def test_embedding_model_mismatch_conflicts(
        self, client: TestClient, auth_headers: dict, db: Session
    ) -> None:
        document_id = self.upload(client, auth_headers)
        # Simulate a document indexed under a different provider.
        document = db.get(Document, document_id)
        document.embedding_model = "ollama/nomic-embed-text"
        db.commit()

        response = client.post(
            "/api/query",
            headers=auth_headers,
            json={"document_id": document_id, "question": "anything?"},
        )
        assert response.status_code == 409
        assert response.json()["code"] == "EMBEDDING_MODEL_MISMATCH"

    def test_query_requires_auth(self, client: TestClient) -> None:
        response = client.post(
            "/api/query", json={"document_id": 1, "question": "hi"}
        )
        assert response.status_code == 401
