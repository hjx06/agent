"""SubWorkflow Node - Nested workflow execution.

Features:
- Workflow nesting
- Variable mapping
- Recursive execution
- Isolation
"""

from typing import Dict, Any, List, Optional
import logging

from .base import BaseNode, NodeResult, NodeContext, NodeStatus

logger = logging.getLogger(__name__)


class SubWorkflowNode(BaseNode):
    """SubWorkflow node for nested workflow execution.
    
    Config options:
        workflow_id: ID of workflow to execute
        input_mapping: Map context variables to sub-workflow inputs
        output_mapping: Map sub-workflow outputs to context variables
        timeout_seconds: Execution timeout
        max_depth: Maximum nesting depth (prevents infinite recursion)
    """
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """Execute nested workflow."""
        config = {**self.config, **context.config}
        
        workflow_id = config.get("workflow_id")
        if not workflow_id:
            return NodeResult(
                success=False,
                status=NodeStatus.FAILED,
                error="Workflow ID is required"
            )
        
        # Check nesting depth
        current_depth = context.get_variable("_workflow_depth", 0)
        max_depth = config.get("max_depth", 5)
        
        if current_depth >= max_depth:
            return NodeResult(
                success=False,
                status=NodeStatus.FAILED,
                error=f"Maximum workflow nesting depth ({max_depth}) exceeded"
            )
        
        # Prepare input variables
        input_mapping = config.get("input_mapping", {})
        sub_inputs = {}
        
        for sub_var, source_var in input_mapping.items():
            if isinstance(source_var, str) and source_var.startswith("{") and source_var.endswith("}"):
                # Variable reference
                var_name = source_var[1:-1]
                sub_inputs[sub_var] = context.get_variable(var_name)
            else:
                sub_inputs[sub_var] = source_var
        
        # If no mapping, pass all variables
        if not input_mapping:
            sub_inputs = {k: v for k, v in context.variables.items() if not k.startswith("_")}
        
        # Add depth tracking
        sub_inputs["_workflow_depth"] = current_depth + 1
        sub_inputs["_parent_workflow_id"] = context.workflow_id
        
        try:
            # Import workflow service
            from ..langgraph_workflow_service import LangGraphWorkflowService
            
            workflow_service = LangGraphWorkflowService(context.db_session)
            
            # Execute sub-workflow
            timeout = config.get("timeout_seconds", 300)
            result = await workflow_service.run(
                workflow_id=workflow_id,
                input_data=sub_inputs,
                user_id=context.user_id,
                config={"max_iterations": config.get("max_iterations", 50)}
            )
            
            # Map outputs
            output_mapping = config.get("output_mapping", {})
            output_vars = {}
            
            sub_variables = result.get("variables", {})
            
            for context_var, sub_var in output_mapping.items():
                if sub_var in sub_variables:
                    output_vars[context_var] = sub_variables[sub_var]
            
            # If no mapping, use default output variable
            if not output_mapping:
                output_var = config.get("output_variable", f"subworkflow_{context.node_id}")
                output_vars[output_var] = sub_variables
            
            return NodeResult(
                success=True,
                variables=output_vars,
                metadata={
                    "sub_workflow_id": workflow_id,
                    "nesting_depth": current_depth + 1,
                    "sub_status": result.get("status", "unknown"),
                    "sub_iterations": result.get("iteration_count", 0)
                }
            )
            
        except Exception as e:
            logger.error(f"SubWorkflow execution error: {str(e)}")
            return NodeResult(
                success=False,
                status=NodeStatus.FAILED,
                error=str(e)
            )
    
    def validate_config(self) -> List[str]:
        errors = []
        if not self.config.get("workflow_id"):
            errors.append("Workflow ID is required")
        return errors
