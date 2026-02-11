"""Loop and Iterator Nodes - Iteration and looping constructs."""

from typing import Dict, Any, List
from datetime import datetime

from .base import BaseNode, NodeContext, NodeResult, NodeStatus


class LoopNode(BaseNode):
    """循环节点 - 实现复杂业务逻辑的循环处理"""
    
    node_type = "loop"
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """执行循环"""
        try:
            loop_type = self.config.get("loop_type", "count")  # count, while, for_each
            max_iterations = self.config.get("max_iterations", 100)
            
            if loop_type == "count":
                return await self._execute_count_loop(context, max_iterations)
            elif loop_type == "while":
                return await self._execute_while_loop(context, max_iterations)
            elif loop_type == "for_each":
                return await self._execute_for_each_loop(context, max_iterations)
            else:
                return NodeResult(
                    success=False,
                    error=f"Unknown loop type: {loop_type}",
                    status=NodeStatus.FAILED
                )
                
        except Exception as e:
            return NodeResult(success=False, error=str(e), status=NodeStatus.FAILED)
    
    async def _execute_count_loop(self, context: NodeContext, max_iterations: int) -> NodeResult:
        """执行计数循环"""
        count = self.config.get("count", 1)
        body_node = self.config.get("body_node")
        
        # 初始化迭代数据
        context.state["iteration_data"] = {
            "loop_node": self.node_id,
            "current_index": 0,
            "total": min(count, max_iterations),
            "results": []
        }
        
        # 标记需要执行的循环体
        return NodeResult(
            success=True,
            output={
                "loop_started": True,
                "total_iterations": min(count, max_iterations)
            },
            next_node=body_node,
            metadata={"loop_type": "count"}
        )
    
    async def _execute_while_loop(self, context: NodeContext, max_iterations: int) -> NodeResult:
        """执行条件循环"""
        condition = self.config.get("condition", "False")
        body_node = self.config.get("body_node")
        
        # 检查条件
        variables = context.state.get("variables", {})
        should_continue = self._evaluate_condition(condition, variables)
        
        iteration_data = context.state.get("iteration_data", {})
        current_index = iteration_data.get("current_index", 0)
        
        if should_continue and current_index < max_iterations:
            context.state["iteration_data"] = {
                "loop_node": self.node_id,
                "current_index": current_index,
                "condition": condition,
                "results": iteration_data.get("results", [])
            }
            
            return NodeResult(
                success=True,
                output={"continue": True, "iteration": current_index},
                next_node=body_node
            )
        else:
            # 循环结束
            return NodeResult(
                success=True,
                output={
                    "loop_completed": True,
                    "total_iterations": current_index,
                    "results": iteration_data.get("results", [])
                },
                next_node=self.config.get("exit_node")
            )
    
    async def _execute_for_each_loop(self, context: NodeContext, max_iterations: int) -> NodeResult:
        """执行遍历循环"""
        collection_var = self.config.get("collection_variable")
        item_var = self.config.get("item_variable", "item")
        index_var = self.config.get("index_variable", "index")
        body_node = self.config.get("body_node")
        
        collection = context.get_variable(collection_var, [])
        if not isinstance(collection, (list, tuple)):
            collection = list(collection) if collection else []
        
        iteration_data = context.state.get("iteration_data", {})
        current_index = iteration_data.get("current_index", 0)
        
        if current_index < len(collection) and current_index < max_iterations:
            # 设置当前项
            context.set_variable(item_var, collection[current_index])
            context.set_variable(index_var, current_index)
            
            context.state["iteration_data"] = {
                "loop_node": self.node_id,
                "current_index": current_index,
                "total": len(collection),
                "collection_var": collection_var,
                "item_var": item_var,
                "results": iteration_data.get("results", [])
            }
            
            return NodeResult(
                success=True,
                output={
                    "item": collection[current_index],
                    "index": current_index
                },
                next_node=body_node
            )
        else:
            # 循环结束
            return NodeResult(
                success=True,
                output={
                    "loop_completed": True,
                    "total_iterations": current_index,
                    "results": iteration_data.get("results", [])
                },
                next_node=self.config.get("exit_node")
            )
    
    def _evaluate_condition(self, expression: str, variables: Dict[str, Any]) -> bool:
        """评估条件"""
        import re
        
        try:
            def replace_var(match):
                var_name = match.group(1) or match.group(2)
                value = variables.get(var_name)
                if value is None:
                    return "None"
                elif isinstance(value, str):
                    return f"'{value}'"
                return str(value)
            
            processed = re.sub(r'\$\{(\w+)\}', replace_var, expression)
            processed = re.sub(r'\$(\w+)', replace_var, processed)
            
            return bool(eval(processed, {"__builtins__": {}}, variables))
        except:
            return False


class IteratorNode(BaseNode):
    """迭代器节点 - 高级迭代控制"""
    
    node_type = "iterator"
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """执行迭代器"""
        try:
            operation = self.config.get("operation", "next")  # next, reset, continue, break
            
            iteration_data = context.state.get("iteration_data", {})
            
            if operation == "next":
                # 前进到下一个迭代
                iteration_data["current_index"] = iteration_data.get("current_index", 0) + 1
                context.state["iteration_data"] = iteration_data
                
                # 保存当前结果
                result_var = self.config.get("result_variable")
                if result_var:
                    result = context.get_variable(result_var)
                    iteration_data.setdefault("results", []).append(result)
                
                # 返回循环节点继续执行
                loop_node = iteration_data.get("loop_node")
                return NodeResult(
                    success=True,
                    output={"iteration": iteration_data["current_index"]},
                    next_node=loop_node
                )
            
            elif operation == "reset":
                # 重置迭代器
                iteration_data["current_index"] = 0
                iteration_data["results"] = []
                context.state["iteration_data"] = iteration_data
                
                return NodeResult(
                    success=True,
                    output={"reset": True}
                )
            
            elif operation == "break":
                # 跳出循环
                exit_node = self.config.get("exit_node") or iteration_data.get("exit_node")
                
                return NodeResult(
                    success=True,
                    output={
                        "loop_broken": True,
                        "results": iteration_data.get("results", [])
                    },
                    next_node=exit_node
                )
            
            elif operation == "continue":
                # 跳过当前迭代，继续下一个
                iteration_data["current_index"] = iteration_data.get("current_index", 0) + 1
                context.state["iteration_data"] = iteration_data
                
                loop_node = iteration_data.get("loop_node")
                return NodeResult(
                    success=True,
                    output={"skipped": True},
                    next_node=loop_node
                )
            
            return NodeResult(
                success=False,
                error=f"Unknown iterator operation: {operation}",
                status=NodeStatus.FAILED
            )
            
        except Exception as e:
            return NodeResult(success=False, error=str(e), status=NodeStatus.FAILED)


class BatchProcessorNode(BaseNode):
    """批处理节点 - 批量处理数据"""
    
    node_type = "batch_processor"
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """执行批处理"""
        try:
            input_var = self.config.get("input_variable")
            batch_size = self.config.get("batch_size", 10)
            processor_node = self.config.get("processor_node")
            
            # 获取输入数据
            data = context.get_variable(input_var, [])
            if not isinstance(data, list):
                data = [data]
            
            # 分批
            batches = [data[i:i+batch_size] for i in range(0, len(data), batch_size)]
            
            iteration_data = context.state.get("iteration_data", {})
            current_batch_index = iteration_data.get("current_batch_index", 0)
            
            if current_batch_index < len(batches):
                current_batch = batches[current_batch_index]
                
                context.set_variable("current_batch", current_batch)
                context.set_variable("batch_index", current_batch_index)
                context.set_variable("total_batches", len(batches))
                
                context.state["iteration_data"] = {
                    **iteration_data,
                    "batch_processor_node": self.node_id,
                    "current_batch_index": current_batch_index,
                    "total_batches": len(batches),
                    "batch_results": iteration_data.get("batch_results", [])
                }
                
                return NodeResult(
                    success=True,
                    output={
                        "batch": current_batch,
                        "batch_index": current_batch_index,
                        "total_batches": len(batches)
                    },
                    next_node=processor_node
                )
            else:
                # 所有批次处理完成
                all_results = iteration_data.get("batch_results", [])
                output_var = self.config.get("output_variable", "batch_results")
                
                return NodeResult(
                    success=True,
                    output={
                        output_var: all_results,
                        "total_processed": len(data),
                        "batch_count": len(batches)
                    },
                    next_node=self.config.get("exit_node")
                )
                
        except Exception as e:
            return NodeResult(success=False, error=str(e), status=NodeStatus.FAILED)
