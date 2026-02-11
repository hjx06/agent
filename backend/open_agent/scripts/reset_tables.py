import sys
from pathlib import Path
from dotenv import load_dotenv

# Add backend to path
backend_dir = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(backend_dir))

# Load .env
env_path = backend_dir / ".env"
if env_path.exists():
    load_dotenv(env_path)

from sqlalchemy import text
from open_agent.db.database import engine, create_database_engine

def reset_db():
    from open_agent.db import database
    database.create_database_engine()
    with database.engine.connect() as conn:
        print("Dropping problematic tables...")
        # Drop tables in reverse order of dependencies or just drop all
        conn.execute(text("DROP TABLE IF EXISTS agent_configs CASCADE;"))
        conn.execute(text("DROP TABLE IF EXISTS llm_configs CASCADE;"))
        conn.execute(text("DROP TABLE IF EXISTS plugins CASCADE;"))
        conn.commit()
        print("Tables dropped successfully.")

if __name__ == "__main__":
    reset_db()
