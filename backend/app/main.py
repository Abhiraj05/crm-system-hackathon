from contextlib import asynccontextmanager
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pwdlib import PasswordHash
from sqlalchemy import select
from starlette.concurrency import run_in_threadpool

from app.api.routes import router
from app.core.config import settings
from app.database.session import SessionLocal, engine
from app.models import User


def migrate_database() -> None:
    """Apply pending Alembic revisions using paths anchored to the backend package."""
    backend_dir = Path(__file__).resolve().parents[1]
    alembic_config = Config(str(backend_dir / "alembic.ini"))
    alembic_config.set_main_option("script_location", str(backend_dir / "alembic"))
    command.upgrade(alembic_config, "head")


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Migrate the database and create the initial admin before serving requests."""
    await run_in_threadpool(migrate_database)
    try:
        async with SessionLocal() as db:
            if await db.scalar(select(User).limit(1)) is None:
                db.add(
                    User(
                        email=settings.admin_email,
                        password_hash=PasswordHash.recommended().hash(settings.admin_password),
                    )
                )
                await db.commit()
        yield
    finally:
        await engine.dispose()


app = FastAPI(title="WooCommerce CRM API", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["Authorization", "Content-Type"],
)
app.include_router(router, prefix="/api")


@app.get("/health")
def health():
    """Expose a lightweight liveness check for the API process."""
    return {"status": "ok"}

