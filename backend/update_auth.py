from sqlalchemy import create_engine, text

engine = create_engine('postgresql://postgres:123456@127.0.0.1:5432/vector_db')

with engine.connect() as conn:
    # 更新服务器 3 的认证类型为 api_key
    conn.execute(text("""
        UPDATE mcp_servers 
        SET auth_type = 'api_key',
            auth_credentials = '00bd9c9d-0324-46fd-92ae-227f419ac8b3'
        WHERE id = 3
    """))
    conn.commit()
    
    # 验证更新
    result = conn.execute(text("SELECT id, name, auth_type, auth_credentials FROM mcp_servers WHERE id = 3"))
    row = result.fetchone()
    
    if row:
        print(f"✓ 已更新服务器")
        print(f"  ID: {row[0]}")
        print(f"  名称: {row[1]}")
        print(f"  认证类型: {row[2]}")
        print(f"  凭证: {row[3][:20]}..." if row[3] else "  凭证: None")
    else:
        print("✗ 服务器不存在")
