from sqlalchemy import create_engine, text

engine = create_engine('postgresql://postgres:123456@127.0.0.1:5432/vector_db')

with engine.connect() as conn:
    result = conn.execute(text("SELECT id, name, auth_type, auth_credentials FROM mcp_servers WHERE id = 3"))
    row = result.fetchone()
    
    if row:
        print(f"Server ID: {row[0]}")
        print(f"Name: {row[1]}")
        print(f"Auth Type: {row[2]}")
        print(f"Auth Credentials: {row[3]}")
    else:
        print("Server not found")
