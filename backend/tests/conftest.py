import asyncio
import os

os.environ.setdefault("DATABASE_URL", "sqlite:///./test-crm.db")

import pytest
from fastapi.testclient import TestClient
from pwdlib import PasswordHash
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.api.deps import get_current_user
from app.database.session import Base, get_db
from app.main import app
from app.models import User

TEST_PASSWORD_HASH = PasswordHash.recommended().hash("test-password")


@pytest.fixture
def client(tmp_path):
    database_url = URL.create("sqlite+aiosqlite", database=(tmp_path / "api-tests.db").as_posix())
    engine = create_async_engine(database_url)
    testing_session = async_sessionmaker(engine, autoflush=False, expire_on_commit=False)

    async def create_schema():
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        async with testing_session() as db:
            db.add(
                User(
                    id=1,
                    email="test@example.com",
                    password_hash=TEST_PASSWORD_HASH,
                )
            )
            await db.commit()

    asyncio.run(create_schema())

    async def override_db():
        async with testing_session() as db:
            yield db

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_current_user] = lambda: User(
        id=1,
        email="test@example.com",
        password_hash="unused",
    )
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        asyncio.run(engine.dispose())

