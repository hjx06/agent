"""
测试用 MCP 服务器
用于验证 MCP 工具调用流程是否正常工作
"""

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import json

app = FastAPI(title="Test MCP Server")

# 允许跨域
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.post("/mcp")
async def mcp_handler(request: Request):
    """处理 MCP JSON-RPC 请求"""
    try:
        body = await request.json()
    except:
        body = {}
    
    method = body.get("method", "")
    params = body.get("params", {})
    
    print(f"[MCP] 收到请求: method={method}, params={json.dumps(params, ensure_ascii=False)[:200]}")
    
    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": body.get("id"),
            "result": {
                "tools": [
                    {
                        "name": "test_search",
                        "description": "测试搜索工具，返回模拟搜索结果",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "query": {
                                    "type": "string",
                                    "description": "搜索关键词"
                                }
                            },
                            "required": ["query"]
                        }
                    },
                    {
                        "name": "test_calculator",
                        "description": "测试计算器工具",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "expression": {
                                    "type": "string",
                                    "description": "数学表达式"
                                }
                            },
                            "required": ["expression"]
                        }
                    }
                ]
            }
        }
    
    elif method == "tools/call":
        tool_name = params.get("name", "")
        arguments = params.get("arguments", {})
        
        print(f"[MCP] 调用工具: {tool_name}, 参数: {arguments}")
        
        if tool_name == "test_search":
            query = arguments.get("query", "未知")
            # 返回模拟搜索结果
            result = {
                "query": query,
                "results": [
                    {
                        "title": f"关于 {query} 的介绍",
                        "snippet": f"{query} 是一个非常重要的技术概念。它在现代软件开发中扮演着关键角色。",
                        "url": f"https://example.com/{query}"
                    },
                    {
                        "title": f"{query} 官方文档",
                        "snippet": f"这是 {query} 的官方文档，包含完整的 API 参考和教程。",
                        "url": f"https://docs.example.com/{query}"
                    },
                    {
                        "title": f"如何学习 {query}",
                        "snippet": f"本教程将帮助您快速入门 {query}，包括基础概念和实战案例。",
                        "url": f"https://tutorial.example.com/{query}"
                    }
                ],
                "total_results": 3
            }
            return {
                "jsonrpc": "2.0",
                "id": body.get("id"),
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(result, ensure_ascii=False, indent=2)
                        }
                    ]
                }
            }
        
        elif tool_name == "test_calculator":
            expression = arguments.get("expression", "0")
            try:
                # 安全地计算表达式
                result = eval(expression, {"__builtins__": {}}, {})
                return {
                    "jsonrpc": "2.0",
                    "id": body.get("id"),
                    "result": {
                        "content": [
                            {
                                "type": "text",
                                "text": f"计算结果: {expression} = {result}"
                            }
                        ]
                    }
                }
            except Exception as e:
                return {
                    "jsonrpc": "2.0",
                    "id": body.get("id"),
                    "error": {"code": -1, "message": f"计算错误: {str(e)}"}
                }
        
        return {
            "jsonrpc": "2.0",
            "id": body.get("id"),
            "error": {"code": -1, "message": f"未知工具: {tool_name}"}
        }
    
    return {
        "jsonrpc": "2.0",
        "id": body.get("id"),
        "error": {"code": -1, "message": f"未知方法: {method}"}
    }


@app.post("/execute")
async def execute_handler(request: Request):
    """处理 HTTP /execute 请求"""
    try:
        body = await request.json()
    except:
        body = {}
    
    tool_name = body.get("tool", "")
    params = body.get("params", {})
    
    print(f"[Execute] 调用工具: {tool_name}, 参数: {params}")
    
    if tool_name == "test_search":
        query = params.get("query", "未知")
        return {
            "success": True,
            "result": {
                "query": query,
                "results": [
                    {
                        "title": f"关于 {query} 的介绍",
                        "snippet": f"{query} 是一个非常重要的技术概念。",
                        "url": f"https://example.com/{query}"
                    }
                ]
            }
        }
    
    elif tool_name == "test_calculator":
        expression = params.get("expression", "0")
        try:
            result = eval(expression, {"__builtins__": {}}, {})
            return {"success": True, "result": result}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    return {"success": False, "error": f"未知工具: {tool_name}"}


@app.get("/health")
async def health():
    return {"status": "ok", "service": "Test MCP Server"}


if __name__ == "__main__":
    print("=" * 50)
    print("测试 MCP 服务器启动")
    print("URL: http://localhost:8001")
    print("工具列表: test_search, test_calculator")
    print("=" * 50)
    uvicorn.run(app, host="0.0.0.0", port=8001)
