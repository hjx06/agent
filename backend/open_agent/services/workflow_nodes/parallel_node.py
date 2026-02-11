"""Parallel Node - Parallel execution of multiple branches.

Features:
- Concurrent branch execution
- Result collection
- Timeout handling
- Error isolation
"""

from typing import Dict, Any, List, Optional
import asyncio
import logging
from datetime import datetime

from .base import BaseNode, NodeResult, NodeContext, NodeStatus

logger = logging.getLogger(__name__)


class ParallelNode(BaseNode):
    """Parallel execution node for concurrent branch processing.
    
    Config options:
        branches: List of branch configurations
            - name: Branch name
            - nodes: List of nodes to execute
        timeout_seconds: Timeout for all branches
        fail_fast: Stop all branches on first failure
        output_variable: Variable name for results
    """
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """Execute branches in parallel."""
        config = {**self.config, **context.config}
        
        branches = config.get("branches", [])
        if not branches:
            return NodeResult(
                success=False,
                status=NodeStatus.FAILED,
                error="No branches defined"
            )
        
        timeout = config.get("timeout_seconds", 60)
        fail_fast = config.get("fail_fast", False)
        
        # Create tasks for each branch
        tasks = []
        for branch in branches:
            branch_name = branch.get("name", f"branch_{len(tasks)}")
            branch_nodes = branch.get("nodes", [])
            
            task = self._execute_branch(
                branch_name=branch_name,
                nodes=branch_nodes,
                context=context
            )
            tasks.append((branch_name, task))
        
        # Execute all branches concurrently
        start_time = datetime.now()
        results = {}
        errors = {}
        
        try:
            if fail_fast:
                # Use gather with return_exceptions to collect all results
                completed = await asyncio.wait_for(
                    asyncio.gather(*[t[1] for t in tasks], return_exceptions=True),
                    timeout=timeout
                )
                
                for (branch_name, _), result in zip(tasks, completed):
                    if isinstance(result, Exception):
                        errors[branch_name] = str(result)
                    else:
                        results[branch_name] = result
            else:
                # Execute all and collect results
                for branch_name, task in tasks:
                    try:
                        result = await asyncio.wait_for(task, timeout=timeout)
                        results[branch_name] = result
                    except asyncio.TimeoutError:
                        errors[branch_name] = f"Branch timed out after {timeout}s"
                    except Exception as e:
                        errors[branch_name] = str(e)
                        
        except asyncio.TimeoutError:
            return NodeResult(
                success=False,
                status=NodeStatus.FAILED,
                error=f"Parallel execution timed out after {timeout} seconds"
            )
        
        execution_time = (datetime.now() - start_time).total_seconds()
        
        # Determine overall success
        all_success = len(errors) == 0
        output_var = config.get("output_variable", f"parallel_results_{context.node_id}")
        
        return NodeResult(
            success=all_success,
            status=NodeStatus.COMPLETED if all_success else NodeStatus.FAILED,
            variables={
                output_var: results,
                f"{output_var}_errors": errors if errors else None,
                f"{output_var}_success_count": len(results),
                f"{output_var}_error_count": len(errors)
            },
            error=f"{len(errors)} branch(es) failed" if errors else None,
            metadata={
                "total_branches": len(branches),
                "successful_branches": len(results),
                "failed_branches": len(errors),
                "execution_time_seconds": execution_time
            }
        )
    
    async def _execute_branch(
        self,
        branch_name: str,
        nodes: List[Dict[str, Any]],
        context: NodeContext
    ) -> Dict[str, Any]:
        """Execute a single branch.
        
        Args:
            branch_name: Name of the branch
            nodes: List of node configurations
            context: Execution context
            
        Returns:
            Branch execution results
        """
        from . import (
            LLMNode, IntentClassificationNode, KnowledgeRetrievalNode,
            CodeExecutionNode, PluginNode, MCPNode
        )
        
        NODE_TYPES = {
            'llm': LLMNode,
            'intent': IntentClassificationNode,
            'knowledge': KnowledgeRetrievalNode,
            'code': CodeExecutionNode,
            'plugin': PluginNode,
            'mcp': MCPNode,
        }
        
        branch_variables = context.variables.copy()
        branch_results = []
        
        for node_config in nodes:
            node_type = node_config.get("type", "llm")
            node_id = node_config.get("id", f"{branch_name}_{len(branch_results)}")
            config = node_config.get("config", {})
            
            # Get node class
            node_class = NODE_TYPES.get(node_type)
            if not node_class:
                logger.warning(f"Unknown node type in branch: {node_type}")
                continue
            
            # Create and execute node
            node = node_class(config)
            node_context = NodeContext(
                node_id=node_id,
                node_type=node_type,
                workflow_id=context.workflow_id,
                user_id=context.user_id,
                variables=branch_variables,
                config=config,
                db_session=context.db_session
            )
            
            result = await node.run(node_context)
            
            if not result.success:
                raise Exception(f"Node {node_id} failed: {result.error}")
            
            # Update branch variables
            branch_variables.update(result.variables)
            branch_results.append({
                "node_id": node_id,
                "success": result.success,
                "output": result.variables
            })
        
        return {
            "branch_name": branch_name,
            "results": branch_results,
            "final_variables": branch_variables
        }
    
    def validate_config(self) -> List[str]:
        errors = []
        branches = self.config.get("branches", [])
        if not branches:
            errors.append("At least one branch is required")
        return errors
