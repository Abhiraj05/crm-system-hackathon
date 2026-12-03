import os
import subprocess
import sys
from pathlib import Path


def test_startup_from_app_directory_migrates_an_empty_sqlite_database(tmp_path):
    backend_dir = Path(__file__).resolve().parents[1]
    database_name = f"startup-{tmp_path.name}.db"
    database_path = backend_dir / database_name
    app_directory_database = backend_dir / "app" / database_name
    environment = os.environ.copy()
    environment.update(
        {
            "DATABASE_URL": f"sqlite:///./{database_name}",
            "ADMIN_EMAIL": "startup@example.com",
            "ADMIN_PASSWORD": "startup-test-password",
            "PYTHONPATH": str(backend_dir),
        }
    )
    script = """
from fastapi.testclient import TestClient
from app.core.config import settings
from app.main import app

with TestClient(app) as client:
    assert client.get("/health").status_code == 200
    response = client.post(
        "/api/auth/login",
        json={"email": settings.admin_email, "password": settings.admin_password},
    )
    assert response.status_code == 200
"""

    try:
        result = subprocess.run(
            [sys.executable, "-c", script],
            cwd=backend_dir / "app",
            env=environment,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )

        assert result.returncode == 0, result.stdout + result.stderr
        assert database_path.exists()
        assert not app_directory_database.exists()
    finally:
        if database_path.exists():
            database_path.unlink()
        if app_directory_database.exists():
            app_directory_database.unlink()
