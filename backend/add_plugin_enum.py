"""添加 plugin 枚举值到 PostgreSQL nodetype 类型"""

import psycopg2
from psycopg2 import sql

# 数据库配置
DB_CONFIG = {
    'host': '127.0.0.1',
    'port': 5432,
    'database': 'vector_db',
    'user': 'postgres',
    'password': '123456'
}

def add_plugin_enum():
    """添加 plugin 枚举值"""
    conn = None
    try:
        # 连接数据库
        conn = psycopg2.connect(**DB_CONFIG)
        conn.autocommit = True
        cur = conn.cursor()
        
        print("检查 nodetype 枚举类型...")
        
        # 检查 plugin 是否已存在
        cur.execute("""
            SELECT EXISTS (
                SELECT 1 FROM pg_enum 
                WHERE enumtypid = 'nodetype'::regtype 
                AND enumlabel = 'plugin'
            );
        """)
        exists = cur.fetchone()[0]
        
        if exists:
            print("✓ plugin 枚举值已存在")
        else:
            print("添加 plugin 枚举值...")
            # 在 knowledge 之后添加 plugin
            cur.execute("""
                ALTER TYPE nodetype ADD VALUE IF NOT EXISTS 'plugin' AFTER 'knowledge';
            """)
            print("✓ plugin 枚举值添加成功")
        
        # 验证所有枚举值
        cur.execute("""
            SELECT enumlabel FROM pg_enum 
            WHERE enumtypid = 'nodetype'::regtype 
            ORDER BY enumsortorder;
        """)
        values = [row[0] for row in cur.fetchall()]
        print(f"\n当前 nodetype 枚举值: {', '.join(values)}")
        
        cur.close()
        print("\n✅ 数据库更新完成！")
        
    except Exception as e:
        print(f"❌ 错误: {e}")
        import traceback
        traceback.print_exc()
    finally:
        if conn:
            conn.close()

if __name__ == "__main__":
    add_plugin_enum()
