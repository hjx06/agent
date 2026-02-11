"""MCP (Model Context Protocol) service."""

import logging
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from .mcp.mcp_dynamic_tools import load_mcp_tools
from ..utils.logger import get_logger

logger = get_logger("mcp_service")

from ..models.plugin import Plugin

class MCPService:
    """Service for managing MCP servers and tools."""
    
    def __init__(self, db: Session):
        self.db = db

    def list_plugins(self, plugin_type: Optional[str] = None) -> List[Plugin]:
        """List registered plugins/MCP servers."""
        query = self.db.query(Plugin)
        if plugin_type:
            query = query.filter(Plugin.plugin_type == plugin_type)
        return query.all()

    def register_mcp_server(self, name: str, url: str, description: str = "") -> Plugin:
        """Register a new MCP server as a plugin."""
        # In a real scenario, we might fetch tool definitions from the URL first
        plugin = Plugin(
            name=name,
            display_name=name,
            description=description,
            plugin_type="mcp",
            config={"url": url},
            is_active=True
        )
        self.db.add(plugin)
        self.db.commit()
        self.db.refresh(plugin)
        return plugin

    def get_mcp_tools(self, plugin_id: int) -> List[Any]:
        """Get tools provided by a specific MCP plugin."""
        plugin = self.db.query(Plugin).filter(Plugin.id == plugin_id).first()
        if not plugin:
            return []
        
        # If tools are cached in DB
        if plugin.tools:
            return plugin.tools

        # Otherwise load dynamically (mocking dynamic load from URL)
        tools = load_mcp_tools() # This is the existing dynamic loader
        return tools

    async def execute_mcp_tool(self, server_id: str, tool_name: str, arguments: Dict[str, Any]) -> Any:
        """Call an MCP tool."""
        # Simplified implementation - would need actual MCP client integration
        try:
            # Load available tools
            tools = load_mcp_tools()
            
            # Find the matching tool
            matching_tool = None
            for tool in tools:
                if tool.name == tool_name:
                    matching_tool = tool
                    break
            
            if matching_tool:
                # Execute the tool
                result = await matching_tool.ainvoke(arguments)
                return {"success": True, "result": result}
            else:
                return {"success": False, "error": f"Tool {tool_name} not found"}
                
        except Exception as e:
            logger.error(f"Error executing MCP tool {tool_name}: {e}")
            return {"success": False, "error": str(e)}

