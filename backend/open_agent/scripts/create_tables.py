"""Script to create DB tables directly using SQLAlchemy metadata.

Usage:
  From repo root:
    $env:PYTHONPATH='.'; python backend\open_agent\scripts\create_tables.py
Or set `DATABASE_URL` env var to point to your DB (e.g. postgresql+psycopg2://user:pass@host:port/dbname).
"""
import os
import sys

# Ensure a DATABASE_URL exists before importing project modules that load settings.
# This avoids pydantic validation errors when backend modules read settings on import.
os.environ.setdefault("DATABASE_URL", "sqlite:///./data/dev.sqlite")
from sqlalchemy import create_engine

# Ensure package imports work when run from repo root
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from backend.open_agent.db.base import Base

# Import models to ensure they're registered on metadata
import backend.open_agent.models  # noqa: F401

def main():
    database_url = os.getenv('DATABASE_URL', 'sqlite:///./data/dev.sqlite')
    print(f"Creating tables using DATABASE_URL={database_url}")
    # If using a local SQLite file, ensure parent directory exists to avoid "unable to open database file".
    if database_url.startswith("sqlite:///") and not database_url.startswith("sqlite:///:memory:"):
        file_path = database_url.replace("sqlite:///", "", 1)
        parent = os.path.dirname(os.path.abspath(file_path))
        if parent and not os.path.exists(parent):
            os.makedirs(parent, exist_ok=True)

    engine = create_engine(database_url, echo=False)
    Base.metadata.create_all(bind=engine)
    print("Tables created (if not existing).")

if __name__ == '__main__':
    main()
