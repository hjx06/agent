"""Loop Node - Iteration control for workflows.

Features:
- Collection iteration
- Count-based loops
- While-like conditional loops
- Break/continue support
"""

from typing import Dict, Any, List, Optional
import logging

from .base import BaseNode, NodeResult, NodeContext, NodeStatus

logger = logging.getLogger(__name__)


class LoopNode(BaseNode):
    """Loop node for iteration control.
    
    Config options:
        loop_type: 'collection', 'count', 'condition'
        items_variable: Variable containing items to iterate (collection)
        count: Number of iterations (count)
        condition: Continue condition (condition)
        max_iterations: Maximum iterations (safety limit)
        item_variable: Variable name for current item
        index_variable: Variable name for current index
        body_nodes: Nodes to execute in loop body
    """
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """Execute loop iteration logic."""
        config = {**self.config, **context.config}
        
        loop_type = config.get("loop_type", "collection")
        max_iterations = config.get("max_iterations", 100)
        item_variable = config.get("item_variable", "item")
        index_variable = config.get("index_variable", "index")
        
        # Get current iteration state
        loop_state_key = f"_loop_state_{context.node_id}"
        loop_state = context.get_variable(loop_state_key, {
            "iteration": 0,
            "items": [],
            "completed": False,
            "break_requested": False
        })
        
        # Initialize on first iteration
        if loop_state["iteration"] == 0:
            if loop_type == "collection":
                items_var = config.get("items_variable", "items")
                items = context.get_variable(items_var, [])
                if not isinstance(items, (list, tuple)):
                    items = list(items) if hasattr(items, '__iter__') else [items]
                loop_state["items"] = items
                loop_state["total"] = len(items)
            elif loop_type == "count":
                count = config.get("count", 10)
                loop_state["total"] = count
                loop_state["items"] = list(range(count))
        
        # Check for break/continue
        if loop_state.get("break_requested"):
            return NodeResult(
                success=True,
                variables={
                    loop_state_key: {**loop_state, "completed": True},
                    "_loop_completed": True,
                    "_loop_iterations": loop_state["iteration"]
                },
                status=NodeStatus.COMPLETED
            )
        
        current_index = loop_state["iteration"]
        items = loop_state["items"]
        
        # Check termination conditions
        should_continue = True
        
        if loop_type in ["collection", "count"]:
            should_continue = current_index < len(items)
        elif loop_type == "condition":
            condition = config.get("condition", "False")
            try:
                should_continue = self._evaluate_condition(condition, context.variables)
            except:
                should_continue = False
        
        # Check max iterations safety
        if current_index >= max_iterations:
            logger.warning(f"Loop {context.node_id} reached max iterations ({max_iterations})")
            should_continue = False
        
        if not should_continue:
            # Loop completed
            return NodeResult(
                success=True,
                variables={
                    loop_state_key: {**loop_state, "completed": True},
                    "_loop_completed": True,
                    "_loop_iterations": current_index
                },
                status=NodeStatus.COMPLETED,
                metadata={
                    "loop_completed": True,
                    "total_iterations": current_index
                }
            )
        
        # Get current item
        current_item = items[current_index] if current_index < len(items) else None
        
        # Update loop state for next iteration
        new_loop_state = {
            **loop_state,
            "iteration": current_index + 1,
            "current_item": current_item,
            "current_index": current_index
        }
        
        return NodeResult(
            success=True,
            variables={
                loop_state_key: new_loop_state,
                item_variable: current_item,
                index_variable: current_index,
                "_loop_completed": False,
                "_loop_iteration": current_index,
                "_loop_total": loop_state.get("total", 0),
                "_loop_progress": (current_index + 1) / loop_state.get("total", 1) if loop_state.get("total") else 0
            },
            status=NodeStatus.RUNNING,
            metadata={
                "iteration": current_index,
                "total": loop_state.get("total", 0),
                "current_item": current_item
            }
        )
    
    def _evaluate_condition(self, expr: str, variables: Dict[str, Any]) -> bool:
        """Safely evaluate loop condition."""
        safe_context = {
            "variables": variables,
            "True": True,
            "False": False,
            "None": None,
        }
        for key, value in variables.items():
            if key.isidentifier():
                safe_context[key] = value
        
        return bool(eval(expr, {"__builtins__": {}}, safe_context))
    
    def validate_config(self) -> List[str]:
        errors = []
        loop_type = self.config.get("loop_type", "collection")
        
        if loop_type == "collection" and not self.config.get("items_variable"):
            errors.append("Items variable is required for collection loop")
        elif loop_type == "condition" and not self.config.get("condition"):
            errors.append("Condition is required for condition loop")
        
        return errors


class LoopController:
    """Helper for controlling loop execution."""
    
    @staticmethod
    def break_loop(context: NodeContext) -> Dict[str, Any]:
        """Generate variables to break out of current loop."""
        # Find loop state key
        for key in context.variables:
            if key.startswith("_loop_state_"):
                loop_state = context.variables[key]
                return {key: {**loop_state, "break_requested": True}}
        return {}
    
    @staticmethod
    def get_current_item(context: NodeContext, item_var: str = "item") -> Any:
        """Get current loop item."""
        return context.get_variable(item_var)
    
    @staticmethod
    def get_current_index(context: NodeContext, index_var: str = "index") -> int:
        """Get current loop index."""
        return context.get_variable(index_var, 0)
    
    @staticmethod
    def get_loop_progress(context: NodeContext) -> Dict[str, Any]:
        """Get current loop progress."""
        return {
            "iteration": context.get_variable("_loop_iteration", 0),
            "total": context.get_variable("_loop_total", 0),
            "progress": context.get_variable("_loop_progress", 0),
            "completed": context.get_variable("_loop_completed", False)
        }
