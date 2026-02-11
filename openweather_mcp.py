"""
OpenWeatherMap MCP 服务器
免费 API: https://openweathermap.org/api
免费额度: 1000 calls/day
"""

from fastapi import FastAPI, Query, Header
import httpx
import json
from typing import Optional

app = FastAPI()

OPENWEATHERMAP_BASE_URL = "https://api.openweathermap.org/data/2.5"

@app.post("/mcp")
async def mcp_handler(request: dict, x_api_key: Optional[str] = Header(None)):
    """处理 MCP JSON-RPC 请求"""
    api_key = x_api_key or request.get("api_key")
    
    if not api_key and request.get("method") != "tools/list":
        return {"error": "API key 未提供，请通过 X-API-Key header 或 api_key 参数传递"}
    
    method = request.get("method")
    params = request.get("params", {})
    
    if method == "tools/list":
        return {
            "result": [
                {
                    "name": "get_current_weather",
                    "description": "获取城市的当前天气"
                },
                {
                    "name": "get_weather_forecast",
                    "description": "获取城市的天气预报（5天）"
                }
            ]
        }
    
    elif method == "tools/call":
        tool_name = params.get("name")
        arguments = params.get("arguments", {})
        
        try:
            if tool_name == "get_current_weather":
                return await get_current_weather(api_key, arguments.get("city", ""))
            elif tool_name == "get_weather_forecast":
                return await get_weather_forecast(api_key, arguments.get("city", ""))
        except Exception as e:
            return {"error": str(e)}
    
    return {"error": f"Unknown method: {method}"}


async def get_current_weather(api_key: str, city: str):
    """获取当前天气"""
    if not city:
        return {"error": "city 参数必需"}
    
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{OPENWEATHERMAP_BASE_URL}/weather",
                params={
                    "q": city,
                    "appid": api_key,
                    "units": "metric",  # 使用摄氏度
                    "lang": "zh_cn"     # 中文响应
                }
            )
            data = response.json()
            
            if response.status_code != 200:
                return {"error": data.get("message", "获取天气失败")}
            
            return {
                "result": {
                    "city": data.get("name"),
                    "country": data.get("sys", {}).get("country"),
                    "temperature": data.get("main", {}).get("temp"),
                    "feels_like": data.get("main", {}).get("feels_like"),
                    "humidity": data.get("main", {}).get("humidity"),
                    "pressure": data.get("main", {}).get("pressure"),
                    "description": data.get("weather", [{}])[0].get("description"),
                    "wind_speed": data.get("wind", {}).get("speed"),
                    "clouds": data.get("clouds", {}).get("all")
                }
            }
    except Exception as e:
        return {"error": str(e)}


async def get_weather_forecast(api_key: str, city: str):
    """获取天气预报"""
    if not city:
        return {"error": "city 参数必需"}
    
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{OPENWEATHERMAP_BASE_URL}/forecast",
                params={
                    "q": city,
                    "appid": api_key,
                    "units": "metric",
                    "lang": "zh_cn"
                }
            )
            data = response.json()
            
            if response.status_code != 200:
                return {"error": data.get("message", "获取预报失败")}
            
            forecasts = []
            for item in data.get("list", [])[:8]:  # 取前 8 个时段（40 小时）
                forecasts.append({
                    "datetime": item.get("dt_txt"),
                    "temperature": item.get("main", {}).get("temp"),
                    "description": item.get("weather", [{}])[0].get("description"),
                    "humidity": item.get("main", {}).get("humidity"),
                    "wind_speed": item.get("wind", {}).get("speed"),
                    "rain_probability": item.get("pop", 0) * 100  # 降雨概率
                })
            
            return {
                "result": {
                    "city": data.get("city", {}).get("name"),
                    "forecasts": forecasts
                }
            }
    except Exception as e:
        return {"error": str(e)}


@app.post("/execute")
async def execute_tool(request: dict, x_api_key: Optional[str] = Header(None)):
    """REST 风格的执行端点（备用）"""
    api_key = x_api_key or request.get("api_key")
    tool_name = request.get("tool_name")
    parameters = request.get("parameters", {})
    
    if not api_key:
        return {"error": "API key 未提供"}
    
    if tool_name == "get_current_weather":
        return await get_current_weather(api_key, parameters.get("city", ""))
    elif tool_name == "get_weather_forecast":
        return await get_weather_forecast(api_key, parameters.get("city", ""))
    
    return {"error": f"Unknown tool: {tool_name}"}


if __name__ == "__main__":
    import uvicorn
    print("=" * 70)
    print("🌤️  OpenWeatherMap MCP 服务器启动")
    print("=" * 70)
    print("\n📝 配置步骤:")
    print("1. 访问 https://openweathermap.org/api 获取免费 API key")
    print("2. 注册账户（无需信用卡）")
    print("3. 复制你的 API key")
    print("4. 在前端 MCPToolMarket 中添加服务器:")
    print("   - 名称: OpenWeatherMap")
    print("   - URL: http://localhost:8002")
    print("   - 认证方式: API Key")
    print("   - 凭证: 粘贴你的 OpenWeatherMap API key")
    print("   - 工具列表: get_current_weather, get_weather_forecast")
    print("\n✅ 服务器运行在: http://localhost:8002")
    print("=" * 70 + "\n")
    
    uvicorn.run(app, host="0.0.0.0", port=8002)
