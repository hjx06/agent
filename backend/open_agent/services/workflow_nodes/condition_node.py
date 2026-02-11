"""Condition Node - Branching logic for workflows.

Features:
- Multiple condition types
- Complex boolean expressions
- Default fallback route
"""

from typing import Dict, Any, List, Optional
import logging
import re

from .base import BaseNode, NodeResult, NodeContext, NodeStatus

logger = logging.getLogger(__name__)


class ConditionNode(BaseNode):
    """Condition node for branching logic.
    
    Config options:
        conditions: List of condition-route pairs
            - condition: Boolean expression
            - route: Target node ID
        default_route: Default route if no condition matches
        evaluation_mode: 'first_match' or 'all_match'
    """
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """Evaluate conditions and determine route."""
        config = {**self.config, **context.config}
        
        conditions = config.get("conditions", [])
        if not conditions:
            return NodeResult(
                success=False,
                status=NodeStatus.FAILED,
                error="No conditions defined"
            )
        
        default_route = config.get("default_route", "end")
        evaluation_mode = config.get("evaluation_mode", "first_match")
        
        matched_routes = []
        evaluation_results = []
        
        for cond in conditions:
            condition_expr = cond.get("condition", "")
            route = cond.get("route", "")
            label = cond.get("label", condition_expr)
            
            if not condition_expr or not route:
                continue
            
            try:
                result = self._evaluate_condition(condition_expr, context.variables)
                evaluation_results.append({
                    "condition": label,
                    "result": result,
                    "route": route if result else None
                })
                
                if result:
                    matched_routes.append(route)
                    if evaluation_mode == "first_match":
                        break
                        
            except Exception as e:
                logger.warning(f"Condition evaluation failed: {e}")
                evaluation_results.append({
                    "condition": label,
                    "result": False,
                    "error": str(e)
                })
        
        # Determine final route
        if matched_routes:
            selected_route = matched_routes[0]  # First match
        else:
            selected_route = default_route
        
        return NodeResult(
            success=True,
            variables={
                "_condition_route": selected_route,
                "_condition_matched": len(matched_routes) > 0,
                "_condition_results": evaluation_results
            },
            metadata={
                "selected_route": selected_route,
                "matched_count": len(matched_routes),
                "evaluation_results": evaluation_results
            }
        )
    
    def _evaluate_condition(self, expr: str, variables: Dict[str, Any]) -> bool:
        """Safely evaluate a condition expression.
        
        Args:
            expr: Condition expression
            variables: Available variables
            
        Returns:
            Boolean result
        """
        # Create safe evaluation context
        safe_context = {
            "variables": variables,
            "True": True,
            "False": False,
            "None": None,
            "len": len,
            "str": str,
            "int": int,
            "float": float,
            "bool": bool,
            "abs": abs,
            "min": min,
            "max": max,
            "sum": sum,
            "any": any,
            "all": all,
        }
        
        # Add variables directly for convenience
        for key, value in variables.items():
            if key.isidentifier() and not key.startswith('_'):
                safe_context[key] = value
        
        # Evaluate expression
        try:
            result = eval(expr, {"__builtins__": {}}, safe_context)
            return bool(result)
        except Exception as e:
            logger.error(f"Condition evaluation error: {e}")
            raise
    
    def validate_config(self) -> List[str]:
        errors = []
        conditions = self.config.get("conditions", [])
        if not conditions:
            errors.append("At least one condition is required")
        
        for i, cond in enumerate(conditions):
            if not cond.get("condition"):
                errors.append(f"Condition {i+1} is missing expression")
            if not cond.get("route"):
                errors.append(f"Condition {i+1} is missing route")
        
        return errors


class ConditionBuilder:
    """Helper class for building condition expressions."""
    
    @staticmethod
    def equals(variable: str, value: Any) -> str:
        """Build equality condition."""
        if isinstance(value, str):
            return f"variables.get('{variable}') == '{value}'"
        return f"variables.get('{variable}') == {value}"
    
    @staticmethod
    def not_equals(variable: str, value: Any) -> str:
        """Build inequality condition."""
        if isinstance(value, str):
            return f"variables.get('{variable}') != '{value}'"
        return f"variables.get('{variable}') != {value}"
    
    @staticmethod
    def contains(variable: str, substring: str) -> str:
        """Build contains condition."""
        return f"'{substring}' in str(variables.get('{variable}', ''))"
    
    @staticmethod
    def greater_than(variable: str, value: float) -> str:
        """Build greater than condition."""
        return f"float(variables.get('{variable}', 0)) > {value}"
    
    @staticmethod
    def less_than(variable: str, value: float) -> str:
        """Build less than condition."""
        return f"float(variables.get('{variable}', 0)) < {value}"
    
    @staticmethod
    def is_empty(variable: str) -> str:
        """Build is empty condition."""
        return f"not variables.get('{variable}')"
    
    @staticmethod
    def is_not_empty(variable: str) -> str:
        """Build is not empty condition."""
        return f"bool(variables.get('{variable}'))"
    
    @staticmethod
    def matches(variable: str, pattern: str) -> str:
        """Build regex match condition."""
        return f"bool(re.search(r'{pattern}', str(variables.get('{variable}', ''))))"
    
    @staticmethod
    def combine_and(*conditions: str) -> str:
        """Combine conditions with AND."""
        return " and ".join(f"({c})" for c in conditions)
    
    @staticmethod
    def combine_or(*conditions: str) -> str:
        """Combine conditions with OR."""
        return " or ".join(f"({c})" for c in conditions)
