"""
简单的 NewsAPI MCP 服务器
需要的 API key: https://newsapi.org (免费注册)
"""

from fastapi import FastAPI
import httpx
import json

app = FastAPI()

NEWSAPI_KEY = "YOUR_NEWSAPI_KEY_HERE"  # 从 newsapi.org 获取免费 key
NEWSAPI_BASE_URL = "https://newsapi.org/v2"

@app.post("/mcp")
async def mcp_handler(request: dict):
    """处理 MCP JSON-RPC 请求"""
    method = request.get("method")
    params = request.get("params", {})
    
    if method == "tools/list":
        return {
            "result": [
                {
                    "name": "search_news",
                    "description": "搜索新闻，返回相关新闻文章"
                },
                {
                    "name": "get_top_headlines",
                    "description": "获取最新头条新闻"
                }
            ]
        }
    
    elif method == "tools/call":
        tool_name = params.get("name")
        arguments = params.get("arguments", {})
        
        try:
            if tool_name == "search_news":
                return await search_news(arguments.get("query", ""))
            elif tool_name == "get_top_headlines":
                return await get_top_headlines(arguments.get("country", "us"))
        except Exception as e:
            return {"error": str(e)}
    
    return {"error": f"Unknown method: {method}"}

async def search_news(query: str):
    """搜索新闻"""
    if not query:
        return {"error": "query 参数必需"}
    
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{NEWSAPI_BASE_URL}/everything",
                params={
                    "q": query,
                    "apiKey": NEWSAPI_KEY,
                    "pageSize": 5,
                    "sortBy": "publishedAt"
                }
            )
            data = response.json()
            
            if data.get("status") != "ok":
                return {"error": data.get("message", "API 错误")}
            
            articles = []
            for article in data.get("articles", [])[:5]:
                articles.append({
                    "title": article.get("title"),
                    "description": article.get("description"),
                    "url": article.get("url"),
                    "source": article.get("source", {}).get("name"),
                    "publishedAt": article.get("publishedAt")
                })
            
            return {"result": articles}
    except Exception as e:
        return {"error": str(e)}

async def get_top_headlines(country: str = "us"):
    """获取顶级头条"""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{NEWSAPI_BASE_URL}/top-headlines",
                params={
                    "country": country,
                    "apiKey": NEWSAPI_KEY,
                    "pageSize": 5
                }
            )
            data = response.json()
            
            if data.get("status") != "ok":
                return {"error": data.get("message", "API 错误")}
            
            articles = []
            for article in data.get("articles", [])[:5]:
                articles.append({
                    "title": article.get("title"),
                    "description": article.get("description"),
                    "url": article.get("url"),
                    "source": article.get("source", {}).get("name"),
                    "publishedAt": article.get("publishedAt")
                })
            
            return {"result": articles}
    except Exception as e:
        return {"error": str(e)}

@app.post("/execute")
async def execute_tool(request: dict):
    """REST 风格的执行端点（备用）"""
    tool_name = request.get("tool_name")
    parameters = request.get("parameters", {})
    
    if tool_name == "search_news":
        return await search_news(parameters.get("query", ""))
    elif tool_name == "get_top_headlines":
        return await get_top_headlines(parameters.get("country", "us"))
    
    return {"error": f"Unknown tool: {tool_name}"}

if __name__ == "__main__":
    import uvicorn
    print("=" * 60)
    print("📰 NewsAPI MCP 服务器启动")
    print("=" * 60)
    print("\n1. 访问 https://newsapi.org 获取免费 API key")
    print("2. 编辑此文件，替换 NEWSAPI_KEY")
    print("3. 运行: python newsapi_mcp.py")
    print("\n服务器运行在: http://localhost:8001")
    print("=" * 60 + "\n")
    
    uvicorn.run(app, host="0.0.0.0", port=8001)
