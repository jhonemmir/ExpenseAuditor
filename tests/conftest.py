import os
import tempfile

# Los tests no deben depender de PostgreSQL: SQLite en memoria.
# Debe definirse antes de importar cualquier módulo de la app (se fuerza,
# para no tocar una base real por accidente).
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["SECRET_KEY"] = "test-secret-key"
os.environ["BCRYPT_ROUNDS"] = "4"  # hashes rápidos en tests
os.environ["QUEUE_ENABLED"] = "false"  # sin Redis en tests
# Evita dejar imágenes/logs de prueba dentro del repositorio
os.environ["UPLOAD_DIR"] = tempfile.mkdtemp(prefix="expense-auditor-uploads-")
os.environ["LOG_DIR"] = tempfile.mkdtemp(prefix="expense-auditor-logs-")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import models
from app.database import get_db
from app.main import app


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    models.Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture()
def client(db_session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
