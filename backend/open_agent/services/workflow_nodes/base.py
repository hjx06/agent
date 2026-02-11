"""Base node class for workflow nodes.

Following LangGraph skill best practices:
- TypedDict state management
- Reducer-based state updates
- Async execution
- Error handling and recovery
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional, TypedDict, Annotated
from datetime import datetime
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class NodeStatus(str, Enum):
    """Node execution status."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    WAITING = "waiting_for_input"
    SKIPPED = "skipped"


@dataclass
class NodeResult:
    """Result of node execution."""
    success: bool
    variables: Dict[str, Any] = field(default_factory=dict)
    messages: List[Any] = field(default_factory=list)
    status: NodeStatus = NodeStatus.COMPLETED
    error: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "variables": self.variables,
            "messages": self.messages,
            "status": self.status.value,
            "error": self.error,
            "metadata": self.metadata
        }


@dataclass
class NodeContext:
    """Context for node execution."""
    node_id: str
    node_type: str
    workflow_id: int
    user_id: Optional[int] = None
    session_id: Optional[str] = None
    variables: Dict[str, Any] = field(default_factory=dict)
    history: List[Dict[str, Any]] = field(default_factory=list)
    config: Dict[str, Any] = field(default_factory=dict)
    db_session: Any = None
    
    def get_variable(self, name: str, default: Any = None) -> Any:
        """Get a variable from context."""
        return self.variables.get(name, default)
    
    def resolve_template(self, template: str) -> str:
        """Resolve variable references in template string.
        
        Example: "Hello {name}" with variables {"name": "John"} -> "Hello John"
        """
        if not template:
            return template
            
        result = template
        for key, value in self.variables.items():
            placeholder = "{" + key + "}"
            if placeholder in result:
                result = result.replace(placeholder, str(value))
        return result
    
    def resolve_dict(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Resolve variable references in dictionary values."""
        resolved = {}
        for key, value in data.items():
            if isinstance(value, str):
                resolved[key] = self.resolve_template(value)
            elif isinstance(value, dict):
                resolved[key] = self.resolve_dict(value)
            elif isinstance(value, list):
                resolved[key] = [
                    self.resolve_template(v) if isinstance(v, str) else v 
                    for v in value
                ]
            else:
                resolved[key] = value
        return resolved


class BaseNode(ABC):
    """Base class for all workflow nodes.
    
    Following LangGraph patterns:
    - Each node receives state and returns partial updates
    - Nodes should be focused on single responsibility
    - Error handling should be graceful
    """
    
    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or {}
        self.node_type = self.__class__.__name__
    
    @abstractmethod
    async def execute(self, context: NodeContext) -> NodeResult:
        """Execute the node logic.
        
        Args:
            context: NodeContext containing variables, history, config
            
        Returns:
            NodeResult with execution result and state updates
        """
        pass
    
    async def pre_execute(self, context: NodeContext) -> Optional[NodeResult]:
        """Pre-execution hook for validation/setup.
        
        Returns None to continue, or NodeResult to skip execution.
        """
        return None
    
    async def post_execute(self, context: NodeContext, result: NodeResult) -> NodeResult:
        """Post-execution hook for cleanup/transformation."""
        return result
    
    async def run(self, context: NodeContext) -> NodeResult:
        """Full execution lifecycle.
        
        1. Pre-execute validation
        2. Execute main logic
        3. Post-execute cleanup
        4. Error handling
        """
        start_time = datetime.now()
        
        try:
            # Pre-execution hook
            pre_result = await self.pre_execute(context)
            if pre_result is not None:
                return pre_result
            
            # Main execution
            result = await self.execute(context)
            
            # Post-execution hook
            result = await self.post_execute(context, result)
            
            # Add execution metadata
            result.metadata.update({
                "node_id": context.node_id,
                "node_type": context.node_type,
                "execution_time_ms": (datetime.now() - start_time).total_seconds() * 1000,
                "timestamp": datetime.now().isoformat()
            })
            
            return result
            
        except Exception as e:
            logger.error(f"Node {context.node_id} execution error: {str(e)}", exc_info=True)
            return NodeResult(
                success=False,
                status=NodeStatus.FAILED,
                error=str(e),
                metadata={
                    "node_id": context.node_id,
                    "node_type": context.node_type,
                    "execution_time_ms": (datetime.now() - start_time).total_seconds() * 1000,
                    "timestamp": datetime.now().isoformat(),
                    "exception_type": type(e).__name__
                }
            )
    
    def validate_config(self) -> List[str]:
        """Validate node configuration.
        
        Returns list of validation errors, empty if valid.
        """
        return []
    
    def get_required_inputs(self) -> List[str]:
        """Get list of required input variable names."""
        return []
    
    def get_output_schema(self) -> Dict[str, Any]:
        """Get schema of output variables."""
        return {}
