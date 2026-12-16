import os
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.db import Base, get_db
from app.database import crud
from app.main import app


@pytest.fixture()
def test_db_session(tmp_path: Path):
    db_path = tmp_path / "test_opencrewbot.db"
    engine = create_engine(f"sqlite:///{db_path.as_posix()}", connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    crud.seed_default_agents(db)
    try:
        yield db, TestingSessionLocal
    finally:
        db.close()
        engine.dispose()


@pytest.fixture()
def client(test_db_session):
    _db, TestingSessionLocal = test_db_session

    def override_get_db():
        session = TestingSessionLocal()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
