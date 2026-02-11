"""MCP Node - Model Context Protocol service integration.

Features:
- MCP server connection
- Tool discovery and invocation
- Response handling
"""

from typing import Dict, Any, List, Optional
import logging

from .base import BaseNode, NodeResult, NodeContext, NodeStatus

logger = logging.getLogger(__name__)


class MCPNode(BaseNode):
    """MCP service node for workflow.
    
    Config options:
        server_id: MCP server ID
        tool_name: Name of tool to invoke
        arguments: Tool arguments
        output_variable: Variable name for result
    """
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """Execute MCP tool call."""
        config = {**self.config, **context.config}
        
        server_id = config.get("server_id")
        if not server_id:
            return NodeResult(
                success=False,
                status=NodeStatus.FAILED,
                error="MCP server ID is required"
            )
        
        tool_name = config.get("tool_name")
        if not tool_name:
            return NodeResult(
                success=False,
                status=NodeStatus.FAILED,
                error="Tool name is required"
            )
        
        # Resolve variables in arguments
        arguments = config.get("arguments", {})
        resolved_args = context.resolve_dict(arguments)
        
        try:
            # Import MCP service
            from ..mcp_service import MCPService
            
            mcp_service = MCPService(context.db_session)
            
            # Execute MCP tool
            result = await mcp_service.execute_mcp_tool(
                server_id=server_id,
                tool_name=tool_name,
                arguments=resolved_args
            )
            
            output_var = config.get("output_variable", f"mcp_result_{context.node_id}")
            
            return NodeResult(
                success=True,
                variables={output_var: result},
                metadata={
                    "server_id": server_id,
                    "tool_name": tool_name,
                    "arguments": resolved_args
                }
            )
            
        except Exception as e:
            logger.error(f"MCP node error: {str(e)}")
            return NodeResult(
                success=False,
                status=NodeStatus.FAILED,
                error=str(e)
            )
    
    def validate_config(self) -> List[str]:
        errors = []
        if not self.config.get("server_id"):
            errors.append("MCP server ID is required")
        if not self.config.get("tool_name"):
            errors.append("Tool name is required")
        return errors
