import os
import sys
import socket
from typing import Optional
from urllib.parse import urlparse

def is_postgres_port_open(db_url: str) -> bool:
    try:
        if not db_url.startswith("postgresql"):
            return False
        # Normalize protocol to parse host and port
        clean_url = db_url.replace("postgresql+asyncpg://", "http://").replace("postgresql://", "http://")
        parsed = urlparse(clean_url)
        host = parsed.hostname or "localhost"
        port = parsed.port or 5432
        
        with socket.create_connection((host, port), timeout=0.2):
            return True
    except Exception:
        return False

class Settings:
    PROJECT_NAME: str = "Document Access Grant Service"
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        "postgresql+asyncpg://postgres:postgres_password@localhost:5432/grants_db"
    )
    # The required database schema name
    DB_SCHEMA: Optional[str] = "grants_svc"

settings = Settings()

# Check if we should dynamically fallback to SQLite
if not is_postgres_port_open(settings.DATABASE_URL):
    is_testing = "pytest" in sys.modules or any("pytest" in arg for arg in sys.argv)
    if is_testing:
        settings.DATABASE_URL = "sqlite+aiosqlite:///test_grants.db"
    else:
        settings.DATABASE_URL = "sqlite+aiosqlite:///local_grants.db"
    settings.DB_SCHEMA = None



