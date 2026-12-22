"""A document goes out to be signed, and the agent keeps it whatever happens."""

import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from api.deps.auth import get_current_active_user
from api.routers import esignatures
from api.routers.webhooks import esignatures as webhook
from db.database import get_db
from db.models import DocumentDB, SignatureRequestDB, SignedDocumentDB, User
from services.document_storage import get_document_storage
from services.esignature_service import get_esignature_service
from services.template_service import get_template_service

pytestmark = pytest.mark.asyncio
SIGNERS = [
    {"email": "tenant@example.com", "name": "T", "role": "tenant", "order": 1},
    {"email": "owner@example.com", "name": "O", "role": "landlord", "order": 2},
]


@pytest.fixture
def provider():
    provider = MagicMock()
    provider.get_provider_name.return_value = "hellosign"
    provider.create_envelope = AsyncMock(return_value={"envelope_id": "envelope-1"})
    provider.download_signed_document = AsyncMock(return_value=b"%PDF signed")
    return provider


@pytest.fixture
async def contract(db_session, tmp_path) -> Path:
    file: Path = tmp_path / "contract.pdf"
    file.write_bytes(b"%PDF the only copy")
    db_session.add(User(id="anna", email="anna@example.com", is_active=True))
    await db_session.flush()
    db_session.add(
        DocumentDB(
            id="contract",
            user_id="anna",
            filename=file.name,
            original_filename="contract.pdf",
            file_type="application/pdf",
            file_size=1,
            storage_path=str(file),
        )
    )
    await db_session.flush()
    return file


@pytest.fixture
async def client(db_session, provider, contract, tmp_path, monkeypatch):
    storage = MagicMock()
    storage._get_user_dir.return_value = tmp_path
    monkeypatch.setattr("services.document_storage.get_document_storage", lambda: storage)
    monkeypatch.setattr(webhook, "get_esignature_service", lambda: provider)
    monkeypatch.setattr(webhook.settings, "hellosign_webhook_secret", None)
    anna = await db_session.get(User, "anna")

    app = FastAPI()
    app.include_router(esignatures.router)
    app.include_router(webhook.router)
    app.dependency_overrides |= {
        get_db: lambda: db_session,
        get_current_active_user: lambda: anna,
        get_esignature_service: lambda: provider,
        get_template_service: lambda: None,
        get_document_storage: lambda: storage,
    }
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client


async def _send(client):
    body = {"title": "Lease", "document_id": "contract", "signers": SIGNERS}
    return await client.post("/signatures/request", json=body)


async def _callback(client, event: str, *signed: str):
    payload = {
        "event": {"event_type": event},
        "signature_request": {
            "signature_request_id": "envelope-1",
            "signatures": [{"signer_email_address": email} for email in signed],
        },
    }
    response = await client.post("/webhooks/esignatures/hellosign", content=json.dumps(payload))
    assert response.status_code == 200, response.text


async def test_a_document_that_was_sent_is_recorded_and_kept(client, contract):
    response = await _send(client)

    assert response.status_code == 201, response.text
    assert response.json()["status"] == "sent"
    assert contract.exists()


async def test_a_document_that_could_not_be_sent_is_kept(client, contract, provider):
    provider.create_envelope.side_effect = RuntimeError("the provider is down")

    assert (await _send(client)).status_code == 500
    assert contract.read_bytes() == b"%PDF the only copy"


async def test_the_answers_of_the_signers_are_stored(client, db_session):
    await _send(client)

    await _callback(client, "signature_request_signed", "tenant@example.com")

    db_session.expunge_all()
    request = (await db_session.execute(select(SignatureRequestDB))).scalar_one()
    assert request.status == "partially_signed"
    assert [signer["status"] for signer in request.signers] == ["signed", "pending"]


async def test_the_signed_document_arrives(client, db_session, tmp_path):
    await _send(client)

    await _callback(client, "signature_request_signed", *(s["email"] for s in SIGNERS))

    signed = (await db_session.execute(select(SignedDocumentDB))).scalar_one()
    assert Path(signed.storage_path).read_bytes() == b"%PDF signed"
    assert Path(signed.storage_path).is_relative_to(tmp_path)
