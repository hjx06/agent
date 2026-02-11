"""Plugin Node - HTTP API integration.

Features:
- Multiple HTTP methods
- Authentication support
- Variable resolution in requests
- Response transformation
"""

from typing import Dict, Any, List, Optional
import httpx
import json
import logging

from .base import BaseNode, NodeResult, NodeContext, NodeStatus

logger = logging.getLogger(__name__)


class PluginNode(BaseNode):
    """Plugin/HTTP API node for workflow.
    
    Config options:
        url: API endpoint URL
        method: HTTP method (GET, POST, PUT, DELETE, PATCH)
        headers: Request headers
        params: URL query parameters
        body: Request body
        auth_type: Authentication type (none, api_key, bearer, basic)
        auth_config: Authentication configuration
        timeout_seconds: Request timeout
        output_variable: Variable name for response
        response_path: JSONPath for extracting response data
    """
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """Execute HTTP request."""
        config = {**self.config, **context.config}
        
        url = config.get("url", "")
        if not url:
            return NodeResult(
                success=False,
                status=NodeStatus.FAILED,
                error="URL is required"
            )
        
        # Resolve variables in URL
        url = context.resolve_template(url)
        
        method = config.get("method", "GET").upper()
        timeout = config.get("timeout_seconds", 30)
        
        # Resolve variables in headers
        headers = context.resolve_dict(config.get("headers", {}))
        
        # Add authentication
        auth_type = config.get("auth_type", "none")
        auth_config = config.get("auth_config", {})
        headers = self._apply_auth(headers, auth_type, auth_config)
        
        # Resolve variables in params and body
        params = context.resolve_dict(config.get("params", {}))
        body = context.resolve_dict(config.get("body", {}))
        
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                if method == "GET":
                    response = await client.get(url, params=params, headers=headers)
                elif method == "POST":
                    response = await client.post(url, json=body, params=params, headers=headers)
                elif method == "PUT":
                    response = await client.put(url, json=body, params=params, headers=headers)
                elif method == "DELETE":
                    response = await client.delete(url, params=params, headers=headers)
                elif method == "PATCH":
                    response = await client.patch(url, json=body, params=params, headers=headers)
                else:
                    return NodeResult(
                        success=False,
                        status=NodeStatus.FAILED,
                        error=f"Unsupported HTTP method: {method}"
                    )
                
                # Parse response
                try:
                    response_data = response.json()
                except json.JSONDecodeError:
                    response_data = response.text
                
                # Extract data using response path if specified
                response_path = config.get("response_path")
                if response_path and isinstance(response_data, dict):
                    response_data = self._extract_path(response_data, response_path)
                
                output_var = config.get("output_variable", f"api_response_{context.node_id}")
                
                # Check if request was successful
                is_success = 200 <= response.status_code < 300
                
                return NodeResult(
                    success=is_success,
                    status=NodeStatus.COMPLETED if is_success else NodeStatus.FAILED,
                    variables={
                        output_var: response_data,
                        f"{output_var}_status_code": response.status_code,
                        f"{output_var}_headers": dict(response.headers)
                    },
                    error=None if is_success else f"HTTP {response.status_code}",
                    metadata={
                        "url": url,
                        "method": method,
                        "status_code": response.status_code,
                        "response_size": len(response.content)
                    }
                )
                
        except httpx.TimeoutException:
            return NodeResult(
                success=False,
                status=NodeStatus.FAILED,
                error=f"Request timed out after {timeout} seconds"
            )
        except httpx.RequestError as e:
            logger.error(f"HTTP request error: {str(e)}")
            return NodeResult(
                success=False,
                status=NodeStatus.FAILED,
                error=str(e)
            )
        except Exception as e:
            logger.error(f"Plugin node error: {str(e)}")
            return NodeResult(
                success=False,
                status=NodeStatus.FAILED,
                error=str(e)
            )
    
    def _apply_auth(
        self, 
        headers: Dict[str, str], 
        auth_type: str, 
        auth_config: Dict[str, Any]
    ) -> Dict[str, str]:
        """Apply authentication to headers.
        
        Args:
            headers: Existing headers
            auth_type: Type of authentication
            auth_config: Authentication configuration
            
        Returns:
            Headers with authentication applied
        """
        if auth_type == "none":
            return headers
        
        if auth_type == "api_key":
            key_name = auth_config.get("key_name", "X-API-Key")
            key_value = auth_config.get("key_value", "")
            key_location = auth_config.get("key_location", "header")
            
            if key_location == "header":
                headers[key_name] = key_value
            # query param location handled in params
        
        elif auth_type == "bearer":
            token = auth_config.get("token", "")
            headers["Authorization"] = f"Bearer {token}"
        
        elif auth_type == "basic":
            import base64
            username = auth_config.get("username", "")
            password = auth_config.get("password", "")
            credentials = base64.b64encode(f"{username}:{password}".encode()).decode()
            headers["Authorization"] = f"Basic {credentials}"
        
        elif auth_type == "custom":
            custom_headers = auth_config.get("headers", {})
            headers.update(custom_headers)
        
        return headers
    
    def _extract_path(self, data: Dict, path: str) -> Any:
        """Extract value from nested dict using dot notation path.
        
        Args:
            data: Source dictionary
            path: Dot-separated path (e.g., "data.items.0.name")
            
        Returns:
            Extracted value or None
        """
        current = data
        parts = path.split(".")
        
        for part in parts:
            if current is None:
                return None
            
            if isinstance(current, dict):
                current = current.get(part)
            elif isinstance(current, list):
                try:
                    idx = int(part)
                    current = current[idx] if 0 <= idx < len(current) else None
                except ValueError:
                    return None
            else:
                return None
        
        return current
    
    def validate_config(self) -> List[str]:
        errors = []
        if not self.config.get("url"):
            errors.append("URL is required")
        
        method = self.config.get("method", "GET").upper()
        if method not in ["GET", "POST", "PUT", "DELETE", "PATCH"]:
            errors.append(f"Unsupported HTTP method: {method}")
        
        return errors
