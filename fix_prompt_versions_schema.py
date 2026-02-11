import sys
import os
from pathlib import Path
from sqlalchemy import text, create_engine

# Direct database connection
DATABASE_URL = "postgresql://postgres:123456@127.0.0.1:5432/vector_db"
engine = create_engine(DATABASE_URL)

def fix_schema():
    with engine.connect() as conn:
        print("Checking and fixing prompt_versions schema...")
        
        try:
            conn.execute(text("ALTER TABLE prompt_versions ADD COLUMN IF NOT EXISTS variables JSON;"))
            print("Added variables column to prompt_versions.")
        except Exception as e:
            print(f"variables: {e}")

        conn.commit()
        print("\nSchema fix completed.")

if __name__ == "__main__":
    fix_schema()
