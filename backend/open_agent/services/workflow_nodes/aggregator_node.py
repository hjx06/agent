"""Aggregator Node - Variable aggregation.

Features:
- Multi-variable aggregation
- Custom aggregation functions
- Data transformation
"""

from typing import Dict, Any, List, Optional, Callable
import logging
import json

from .base import BaseNode, NodeResult, NodeContext, NodeStatus

logger = logging.getLogger(__name__)


class AggregatorNode(BaseNode):
    """Aggregator node for variable aggregation.
    
    Config options:
        input_variables: List of variables to aggregate
        aggregation_type: 'merge', 'list', 'sum', 'concat', 'custom'
        custom_function: Custom aggregation code (for 'custom' type)
        output_variable: Variable name for result
        include_nulls: Include null/empty values
    """
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """Execute variable aggregation."""
        config = {**self.config, **context.config}
        
        input_vars = config.get("input_variables", [])
        if not input_vars:
            return NodeResult(
                success=False,
                status=NodeStatus.FAILED,
                error="No input variables specified"
            )
        
        aggregation_type = config.get("aggregation_type", "merge")
        include_nulls = config.get("include_nulls", False)
        
        # Collect values
        values = []
        value_map = {}
        
        for var_name in input_vars:
            value = context.get_variable(var_name)
            if value is not None or include_nulls:
                values.append(value)
                value_map[var_name] = value
        
        # Apply aggregation
        try:
            if aggregation_type == "merge":
                # Merge dictionaries
                result = {}
                for v in values:
                    if isinstance(v, dict):
                        result.update(v)
                    elif v is not None:
                        result[f"value_{len(result)}"] = v
                        
            elif aggregation_type == "list":
                # Collect into list
                result = values
                
            elif aggregation_type == "sum":
                # Sum numeric values
                numeric_values = [v for v in values if isinstance(v, (int, float))]
                result = sum(numeric_values)
                
            elif aggregation_type == "concat":
                # Concatenate strings
                string_values = [str(v) for v in values if v is not None]
                separator = config.get("separator", " ")
                result = separator.join(string_values)
                
            elif aggregation_type == "first":
                # Take first non-null value
                result = values[0] if values else None
                
            elif aggregation_type == "last":
                # Take last non-null value
                result = values[-1] if values else None
                
            elif aggregation_type == "count":
                # Count non-null values
                result = len(values)
                
            elif aggregation_type == "custom":
                # Execute custom aggregation function
                custom_code = config.get("custom_function", "result = values")
                exec_globals = {
                    "values": values,
                    "value_map": value_map,
                    "result": None,
                    "json": json
                }
                exec(custom_code, {}, exec_globals)
                result = exec_globals.get("result")
                
            else:
                result = value_map
            
            output_var = config.get("output_variable", f"aggregated_{context.node_id}")
            
            return NodeResult(
                success=True,
                variables={output_var: result},
                metadata={
                    "input_count": len(input_vars),
                    "aggregation_type": aggregation_type,
                    "result_type": type(result).__name__
                }
            )
            
        except Exception as e:
            logger.error(f"Aggregation error: {str(e)}")
            return NodeResult(
                success=False,
                status=NodeStatus.FAILED,
                error=str(e)
            )
    
    def validate_config(self) -> List[str]:
        errors = []
        if not self.config.get("input_variables"):
            errors.append("At least one input variable is required")
        return errors
