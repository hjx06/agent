import sys
import os
from pathlib import Path
from sqlalchemy import text, create_engine

# Change to backend directory and add to path
script_dir = Path(__file__).resolve().parent
backend_dir = script_dir / "backend"
os.chdir(backend_dir)
sys.path.insert(0, str(backend_dir))

# Direct database connection - adjust credentials as needed
DATABASE_URL = "postgresql://postgres:123456@127.0.0.1:5432/vector_db"
engine = create_engine(DATABASE_URL)

def fix_schema():
    with engine.connect() as conn:
        print("Checking and fixing schema...")
        
        # ===== prompt_templates_extended =====
        print("\n--- prompt_templates_extended ---")
        try:
            conn.execute(text("ALTER TABLE prompt_templates_extended ADD COLUMN IF NOT EXISTS agent_id INTEGER;"))
            print("Added agent_id column.")
        except Exception as e:
            print(f"agent_id: {e}")
            
        try:
            conn.execute(text("ALTER TABLE prompt_templates_extended ADD COLUMN IF NOT EXISTS avg_rating FLOAT DEFAULT 0.0;"))
            print("Added avg_rating column.")
        except Exception as e:
            print(f"avg_rating: {e}")
            
        try:
            conn.execute(text("ALTER TABLE prompt_templates_extended ADD COLUMN IF NOT EXISTS created_by INTEGER;"))
            print("Added created_by column.")
        except Exception as e:
            print(f"created_by: {e}")
            
        try:
            conn.execute(text("ALTER TABLE prompt_templates_extended ADD COLUMN IF NOT EXISTS owner_id INTEGER;"))
            print("Added owner_id column.")
        except Exception as e:
            print(f"owner_id: {e}")

        # ===== industry_templates =====
        print("\n--- industry_templates ---")
        try:
            conn.execute(text("ALTER TABLE industry_templates ADD COLUMN IF NOT EXISTS industry VARCHAR(50);"))
            print("Added industry column.")
        except Exception as e:
            print(f"industry: {e}")
            
        try:
            conn.execute(text("ALTER TABLE industry_templates ADD COLUMN IF NOT EXISTS status VARCHAR(20) DEFAULT 'published';"))
            print("Added status column.")
        except Exception as e:
            print(f"status: {e}")

        try:
            conn.execute(text("ALTER TABLE industry_templates ADD COLUMN IF NOT EXISTS avg_rating FLOAT DEFAULT 0.0;"))
            print("Added avg_rating column.")
        except Exception as e:
            print(f"avg_rating: {e}")

        # ===== agent_configs =====
        print("\n--- agent_configs ---")
        try:
            conn.execute(text("ALTER TABLE agent_configs ADD COLUMN IF NOT EXISTS knowledge_base_ids JSON;"))
            print("Added knowledge_base_ids column.")
        except Exception as e:
            print(f"knowledge_base_ids: {e}")

        # ===== workflows =====
        print("\n--- workflows ---")
        try:
            conn.execute(text("ALTER TABLE workflows ADD COLUMN IF NOT EXISTS api_key VARCHAR(128);"))
            print("Added api_key column.")
        except Exception as e:
            print(f"api_key: {e}")

        try:
            conn.execute(text("ALTER TABLE workflows ADD COLUMN IF NOT EXISTS api_enabled BOOLEAN DEFAULT FALSE;"))
            print("Added api_enabled column.")
        except Exception as e:
            print(f"api_enabled: {e}")

        conn.commit()
        print("\nSchema fix completed.")

if __name__ == "__main__":
    fix_schema()
