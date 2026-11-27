import asyncio
from io import BytesIO

import pytest
from PIL import Image

from app import models, task_queue, tasks

PASSWORD = "clave-segura-123"


class FakePool:
    def __init__(self):
        self.calls = []

    async def enqueue_job(self, *args, **kwargs):
        self.calls.append((args, kwargs))
        return object()


def test_enqueue_uses_idempotent_job_id():
    pool = FakePool()
    asyncio.run(task_queue.enqueue_receipt(pool, 42, "/tmp/x.jpg"))

    args, kwargs = pool.calls[0]
    assert args == ("process_receipt_job", 42, "/tmp/x.jpg")
    assert kwargs["_job_id"] == "receipt-42"


def test_enqueue_without_pool_raises():
    with pytest.raises(RuntimeError):
        asyncio.run(task_queue.enqueue_receipt(None, 1, "x"))


def test_job_processes_successfully(monkeypatch):
    processed = []
    monkeypatch.setattr(tasks.ocr_service, "process_receipt", lambda *args: processed.append(args))

    asyncio.run(tasks.process_receipt_job({"job_try": 1}, 5, "/tmp/x.jpg"))

    assert processed == [(5, "/tmp/x.jpg")]


def test_job_retries_before_last_attempt(monkeypatch):
    def boom(*args):
        raise RuntimeError("OCR no disponible")

    monkeypatch.setattr(tasks.ocr_service, "process_receipt", boom)

    with pytest.raises(RuntimeError):
        asyncio.run(tasks.process_receipt_job({"job_try": 2}, 5, "/tmp/x.jpg"))


def test_job_marks_failed_on_last_attempt(monkeypatch):
    def boom(*args):
        raise RuntimeError("OCR no disponible")

    failed = []
    monkeypatch.setattr(tasks.ocr_service, "process_receipt", boom)
    monkeypatch.setattr(
        tasks.ocr_service,
        "mark_receipt_failed",
        lambda expense_id, reason: failed.append((expense_id, reason)),
    )

    asyncio.run(tasks.process_receipt_job({"job_try": tasks.MAX_TRIES}, 5, "/tmp/x.jpg"))

    assert failed and failed[0][0] == 5
    assert f"{tasks.MAX_TRIES} intentos" in failed[0][1]


def _png_bytes():
    buffer = BytesIO()
    Image.new("RGB", (10, 10), "white").save(buffer, format="PNG")
    return buffer.getvalue()


def test_upload_returns_503_and_cleans_up_when_queue_unavailable(client, db_session, monkeypatch):
    from app import main as main_module

    monkeypatch.setattr(main_module.task_queue, "QUEUE_ENABLED", True)
    app = main_module.app
    monkeypatch.setattr(app.state, "arq_pool", None, raising=False)

    client.post("/auth/register", json={"email": "admin@example.com", "password": PASSWORD})
    client.post("/auth/register", json={"email": "emp@example.com", "password": PASSWORD})
    token = client.post(
        "/auth/login",
        data={"username": "emp@example.com", "password": PASSWORD},
    ).json()["access_token"]

    response = client.post(
        "/expenses/",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("recibo.png", _png_bytes(), "image/png")},
        data={"currency": "COP"},
    )

    assert response.status_code == 503
    assert db_session.query(models.Expense).count() == 0


def test_upload_falls_back_to_inline_when_queue_disabled(client, monkeypatch):
    from app import main as main_module
    from app import ocr_service

    inline_calls = []
    monkeypatch.setattr(main_module.task_queue, "QUEUE_ENABLED", False)
    monkeypatch.setattr(
        ocr_service,
        "process_receipt_inline",
        lambda *args: inline_calls.append(args),
    )

    assert (
        client.post(
            "/auth/register",
            json={"email": "admin@example.com", "password": PASSWORD},
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/auth/register",
            json={"email": "emp@example.com", "password": PASSWORD},
        ).status_code
        == 201
    )
    token = client.post(
        "/auth/login",
        data={"username": "emp@example.com", "password": PASSWORD},
    ).json()["access_token"]

    response = client.post(
        "/expenses/",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("recibo.png", _png_bytes(), "image/png")},
        data={"currency": "COP"},
    )

    assert response.status_code == 201, response.text
    assert response.json()["user_id"] == 2
    assert len(inline_calls) == 1
    assert inline_calls[0][0] == response.json()["id"]
