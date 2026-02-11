"""HTTP Node - External HTTP API interaction."""

from typing import Dict, Any, List, Optional
from datetime import datetime
import json
import asyncio

from .base import BaseNode, NodeContext, NodeResult, NodeStatus


class HTTPNode(BaseNode):
    """HTTP请求节点 - 支持通过HTTP协议与外部服务交互"""
    
    node_type = "http"
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """执行HTTP请求"""
        try:
            import aiohttp
            
            # 获取请求配置
            method = self.config.get("method", "GET").upper()
            url = self.config.get("url", "")
            headers = self.config.get("headers", {})
            body = self.config.get("body", {})
            timeout = self.config.get("timeout", 30)
            
            # 变量替换
            variables = context.state.get("variables", {})
            url = self.format_template(url, variables)
            headers = self._replace_variables_in_dict(headers, variables)
            body = self._replace_variables_in_dict(body, variables)
            
            # 认证配置
            auth = self._build_auth(context)
            
            # 如果配置要求渲染 JS（例如目标站点通过 JS 加载内容），优先使用 Playwright 渲染页面
            if self.config.get("render_js"):
                try:
                    from playwright.async_api import async_playwright

                    start_time = datetime.now()
                    async with async_playwright() as p:
                        browser = await p.chromium.launch(headless=True)
                        page = await browser.new_page()
                        # 设置 headers 中的 user-agent（若存在）
                        ua = headers.get("User-Agent")
                        if ua:
                            await page.set_extra_http_headers({"User-Agent": ua})
                        await page.goto(url, timeout= (timeout or 30) * 1000)
                        # 等待短时以让 JS 执行（可配置）
                        wait_ms = int(self.config.get("render_wait_ms", 2000))
                        await page.wait_for_timeout(wait_ms)
                        rendered_html = await page.content()
                        end_time = datetime.now()
                        extracted_data = rendered_html

                        context.add_debug_info({
                            "type": "http_request_playwright",
                            "url": url,
                            "duration_ms": (end_time - start_time).total_seconds() * 1000
                        })

                        return NodeResult(
                            success=True,
                            output={
                                f"http_response_{self.node_id}": extracted_data,
                                f"http_response_{self.node_id}_raw": rendered_html,
                                "status_code": 200,
                            },
                            status=NodeStatus.COMPLETED,
                            metadata={"response_time_ms": (end_time - start_time).total_seconds() * 1000}
                        )
                except Exception as e:
                    # 若 Playwright 不可用或渲染失败，记录调试信息并回退到普通 HTTP 请求
                    context.add_debug_info({"type": "playwright_error", "error": str(e)})

            # 发起请求
            start_time = datetime.now()
            
            async with aiohttp.ClientSession() as session:
                request_kwargs = {
                    "method": method,
                    "url": url,
                    "headers": headers,
                    "timeout": aiohttp.ClientTimeout(total=timeout)
                }
                
                if auth:
                    request_kwargs["auth"] = auth
                
                if method in ["POST", "PUT", "PATCH"]:
                    content_type = headers.get("Content-Type", "application/json")
                    if "application/json" in content_type:
                        request_kwargs["json"] = body
                    elif "application/x-www-form-urlencoded" in content_type:
                        request_kwargs["data"] = body
                    else:
                        request_kwargs["data"] = json.dumps(body) if isinstance(body, dict) else body
                
                async with session.request(**request_kwargs) as response:
                    end_time = datetime.now()
                    
                    # 解析响应
                    response_data = await self._parse_response(response)
                    
                    # 检查是否成功
                    success_codes = self.config.get("success_codes", [200, 201, 202, 204])
                    is_success = response.status in success_codes
                    
                    # 提取数据
                    output_var = self.config.get("output_variable", f"http_response_{self.node_id}")
                    extracted_data = self._extract_data(response_data)
                    
                    context.add_debug_info({
                        "type": "http_request",
                        "method": method,
                        "url": url,
                        "status": response.status,
                        "duration_ms": (end_time - start_time).total_seconds() * 1000
                    })
                    
                    if not is_success:
                        return NodeResult(
                            success=False,
                            output={
                                output_var: response_data,
                                "status_code": response.status
                            },
                            error=f"HTTP request failed with status {response.status}",
                            status=NodeStatus.FAILED
                        )
                    
                    return NodeResult(
                        success=True,
                        output={
                            output_var: extracted_data,
                            f"{output_var}_raw": response_data,
                            "status_code": response.status,
                            "headers": dict(response.headers)
                        },
                        status=NodeStatus.COMPLETED,
                        metadata={
                            "status_code": response.status,
                            "response_time_ms": (end_time - start_time).total_seconds() * 1000
                        }
                    )
                    
        except asyncio.TimeoutError:
            return NodeResult(
                success=False,
                error=f"HTTP request timeout ({self.config.get('timeout', 30)}s)",
                status=NodeStatus.FAILED
            )
        except Exception as e:
            context.add_debug_info({"type": "error", "error": str(e)})
            return NodeResult(success=False, error=str(e), status=NodeStatus.FAILED)
    
    def _replace_variables_in_dict(self, data: Dict, variables: Dict) -> Dict:
        """递归替换字典中的变量"""
        result = {}
        for key, value in data.items():
            if isinstance(value, str):
                result[key] = self.format_template(value, variables)
            elif isinstance(value, dict):
                result[key] = self._replace_variables_in_dict(value, variables)
            elif isinstance(value, list):
                result[key] = [
                    self.format_template(item, variables) if isinstance(item, str) else item
                    for item in value
                ]
            else:
                result[key] = value
        return result
    
    def _build_auth(self, context: NodeContext) -> Optional[Any]:
        """构建认证对象"""
        import aiohttp
        
        auth_type = self.config.get("auth_type", "none")
        auth_config = self.config.get("auth_config", {})
        
        if auth_type == "basic":
            username = auth_config.get("username", "")
            password = auth_config.get("password", "")
            return aiohttp.BasicAuth(username, password)
        
        elif auth_type == "bearer":
            # Bearer token通常在headers中设置
            token = auth_config.get("token", "")
            if token:
                self.config.setdefault("headers", {})["Authorization"] = f"Bearer {token}"
        
        elif auth_type == "api_key":
            key_name = auth_config.get("key_name", "X-API-Key")
            key_value = auth_config.get("key_value", "")
            key_location = auth_config.get("location", "header")  # header, query
            
            if key_location == "header":
                self.config.setdefault("headers", {})[key_name] = key_value
            elif key_location == "query":
                url = self.config.get("url", "")
                separator = "&" if "?" in url else "?"
                self.config["url"] = f"{url}{separator}{key_name}={key_value}"
        
        return None
    
    async def _parse_response(self, response) -> Any:
        """解析响应"""
        content_type = response.headers.get("Content-Type", "")
        
        if "application/json" in content_type:
            try:
                return await response.json()
            except:
                return await response.text()
        elif "text" in content_type:
            return await response.text()
        else:
            # 尝试JSON解析
            text = await response.text()
            try:
                return json.loads(text)
            except:
                return text
    
    def _extract_data(self, response_data: Any) -> Any:
        """根据配置提取数据"""
        extract_path = self.config.get("extract_path")
        
        if not extract_path:
            return response_data
        
        # 支持简单的JSONPath风格路径
        # 例如: $.data.items 或 data.items
        if extract_path.startswith("$."):
            extract_path = extract_path[2:]
        
        parts = extract_path.split(".")
        result = response_data
        
        for part in parts:
            if isinstance(result, dict):
                result = result.get(part)
            elif isinstance(result, list):
                try:
                    index = int(part)
                    result = result[index]
                except (ValueError, IndexError):
                    result = None
            else:
                result = None
            
            if result is None:
                break
        
        return result
    
    def validate_config(self) -> List[str]:
        """验证配置"""
        errors = []
        
        if not self.config.get("url"):
            errors.append("HTTP节点需要配置url")
        
        method = self.config.get("method", "GET").upper()
        if method not in ["GET", "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"]:
            errors.append(f"不支持的HTTP方法: {method}")
        
        return errors


class WebhookNode(HTTPNode):
    """Webhook节点 - 发送webhook通知"""
    
    node_type = "webhook"
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """发送webhook"""
        # 设置默认的POST方法
        if "method" not in self.config:
            self.config["method"] = "POST"
        
        # 构建payload
        payload_template = self.config.get("payload", {})
        variables = context.state.get("variables", {})
        
        payload = self._replace_variables_in_dict(payload_template, variables)
        self.config["body"] = payload
        
        # 添加默认headers
        headers = self.config.get("headers", {})
        if "Content-Type" not in headers:
            headers["Content-Type"] = "application/json"
        self.config["headers"] = headers
        
        # 执行请求
        result = await super().execute(context)
        
        # 重命名输出变量
        output_var = self.config.get("output_variable", f"webhook_response_{self.node_id}")
        if result.success:
            result.output["webhook_sent"] = True
        
        return result


class GraphQLNode(HTTPNode):
    """GraphQL节点 - GraphQL API调用"""
    
    node_type = "graphql"
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """执行GraphQL查询"""
        # 设置POST方法
        self.config["method"] = "POST"
        
        # 构建GraphQL请求体
        query = self.config.get("query", "")
        operation_name = self.config.get("operation_name")
        graphql_variables = self.config.get("graphql_variables", {})
        
        # 变量替换
        variables = context.state.get("variables", {})
        query = self.format_template(query, variables)
        graphql_variables = self._replace_variables_in_dict(graphql_variables, variables)
        
        body = {
            "query": query,
            "variables": graphql_variables
        }
        if operation_name:
            body["operationName"] = operation_name
        
        self.config["body"] = body
        
        # 设置headers
        headers = self.config.get("headers", {})
        headers["Content-Type"] = "application/json"
        self.config["headers"] = headers
        
        # 执行请求
        result = await super().execute(context)
        
        # 检查GraphQL错误
        if result.success:
            output_var = self.config.get("output_variable", f"graphql_response_{self.node_id}")
            response_data = result.output.get(f"{output_var}_raw", {})
            
            if "errors" in response_data:
                result.output["graphql_errors"] = response_data["errors"]
            
            if "data" in response_data:
                result.output[output_var] = response_data["data"]
        
        return result
