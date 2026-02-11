"""SubWorkflow Node - Nested workflow execution."""

from typing import Dict, Any, List
from datetime import datetime

from .base import BaseNode, NodeContext, NodeResult, NodeStatus


class SubWorkflowNode(BaseNode):
    """子工作流节点 - 支持子工作流嵌套执行"""
    
    node_type = "subworkflow"
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """执行子工作流"""
        try:
            workflow_id = self.config.get("workflow_id")
            input_mapping = self.config.get("input_mapping", {})
            output_mapping = self.config.get("output_mapping", {})
            
            if not workflow_id:
                return NodeResult(
                    success=False,
                    error="No workflow_id specified for subworkflow",
                    status=NodeStatus.FAILED
                )
            
            # 准备子工作流输入
            sub_input = {}
            variables = context.state.get("variables", {})
            
            for sub_var, parent_var in input_mapping.items():
                if parent_var.startswith("$"):
                    sub_input[sub_var] = variables.get(parent_var[1:])
                else:
                    sub_input[sub_var] = parent_var
            
            # 执行子工作流
            start_time = datetime.now()
            result = await self._execute_subworkflow(workflow_id, sub_input, context)
            end_time = datetime.now()
            
            if not result.get("success"):
                return NodeResult(
                    success=False,
                    error=result.get("error", "Subworkflow execution failed"),
                    status=NodeStatus.FAILED
                )
            
            # 映射输出
            sub_output = result.get("output", {})
            mapped_output = {}
            
            for parent_var, sub_var in output_mapping.items():
                if sub_var in sub_output:
                    mapped_output[parent_var] = sub_output[sub_var]
            
            # 如果没有映射，直接使用全部输出
            if not mapped_output:
                output_var = self.config.get("output_variable", f"subworkflow_{self.node_id}")
                mapped_output[output_var] = sub_output
            
            context.add_debug_info({
                "type": "subworkflow_execution",
                "workflow_id": workflow_id,
                "duration_ms": (end_time - start_time).total_seconds() * 1000
            })
            
            return NodeResult(
                success=True,
                output=mapped_output,
                status=NodeStatus.COMPLETED,
                metadata={
                    "workflow_id": workflow_id,
                    "execution_time": (end_time - start_time).total_seconds()
                }
            )
            
        except Exception as e:
            return NodeResult(success=False, error=str(e), status=NodeStatus.FAILED)
    
    async def _execute_subworkflow(self, workflow_id: int, input_data: Dict, 
                                    context: NodeContext) -> Dict[str, Any]:
        """执行子工作流"""
        if context.db_session:
            try:
                from ...models.workflow import Workflow
                from ...services.workflow_engine import WorkflowEngine
                
                # 获取工作流
                workflow = context.db_session.query(Workflow).filter(
                    Workflow.id == workflow_id
                ).first()
                
                if not workflow:
                    return {"success": False, "error": f"Workflow {workflow_id} not found"}
                
                # 执行
                engine = WorkflowEngine(context.db_session)
                execution_result = await engine.execute_workflow(
                    workflow=workflow,
                    input_data=input_data,
                    user_id=context.user_id,
                    db=context.db_session
                )
                
                return {
                    "success": True,
                    "output": execution_result.output_data,
                    "execution_id": execution_result.id
                }
                
            except Exception as e:
                return {"success": False, "error": str(e)}
        
        # 模拟执行
        return {
            "success": True,
            "output": {"result": f"Subworkflow {workflow_id} executed with input: {input_data}"}
        }
    
    def validate_config(self) -> List[str]:
        """验证配置"""
        errors = []
        if not self.config.get("workflow_id"):
            errors.append("子工作流节点需要配置workflow_id")
        return errors


class IteratorNode(BaseNode):
    """迭代器节点 - 循环迭代控制"""
    
    node_type = "iterator"
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """执行迭代器"""
        try:
            operation = self.config.get("operation", "next")
            
            iteration_data = context.state.get("iteration_data", {})
            
            if operation == "next":
                # 继续下一次迭代
                current_index = iteration_data.get("current_index", 0) + 1
                iteration_data["current_index"] = current_index
                context.state["iteration_data"] = iteration_data
                
                # 收集当前迭代结果
                result_var = self.config.get("result_variable")
                if result_var:
                    result = context.get_variable(result_var)
                    iteration_data.setdefault("results", []).append(result)
                
                # 返回到循环节点
                loop_node = iteration_data.get("loop_node")
                return NodeResult(
                    success=True,
                    output={"iteration": current_index},
                    next_node=loop_node
                )
            
            elif operation == "break":
                # 跳出循环
                exit_node = self.config.get("exit_node") or iteration_data.get("exit_node")
                results = iteration_data.get("results", [])
                
                return NodeResult(
                    success=True,
                    output={"loop_broken": True, "results": results},
                    next_node=exit_node
                )
            
            elif operation == "continue":
                # 跳过当前迭代
                current_index = iteration_data.get("current_index", 0) + 1
                iteration_data["current_index"] = current_index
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


class HumanReviewNode(BaseNode):
    """人工审核节点 - 需要人工介入审核"""
    
    node_type = "human"
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """执行人工审核"""
        try:
            # 检查是否已有审核结果
            review_var = f"review_{self.node_id}"
            review_result = context.get_variable(review_var)
            
            if review_result is not None:
                # 处理审核结果
                approved = review_result.get("approved", False)
                comments = review_result.get("comments", "")
                
                output_var = self.config.get("output_variable", review_var)
                
                # 根据审核结果路由
                if approved:
                    next_node = self.config.get("approved_node")
                else:
                    next_node = self.config.get("rejected_node")
                
                return NodeResult(
                    success=True,
                    output={
                        output_var: review_result,
                        "approved": approved,
                        "comments": comments
                    },
                    status=NodeStatus.COMPLETED,
                    next_node=next_node
                )
            
            # 需要人工审核
            review_content = self._get_review_content(context)
            
            context.state["waiting_for_input"] = True
            context.state["input_request"] = {
                "node_id": self.node_id,
                "question_type": "human_review",
                "content": review_content,
                "review_instructions": self.config.get("instructions", "请审核以下内容"),
                "required_fields": self.config.get("required_fields", ["approved", "comments"]),
                "input_variable": review_var
            }
            
            context.add_debug_info({
                "type": "waiting_for_human_review",
                "content_preview": str(review_content)[:100]
            })
            
            return NodeResult(
                success=True,
                output={
                    "waiting_for_review": True,
                    "content": review_content
                },
                status=NodeStatus.WAITING,
                metadata={
                    "review_type": "human",
                    "input_variable": review_var
                }
            )
            
        except Exception as e:
            return NodeResult(success=False, error=str(e), status=NodeStatus.FAILED)
    
    def _get_review_content(self, context: NodeContext) -> Any:
        """获取需要审核的内容"""
        content_var = self.config.get("content_variable")
        
        if content_var:
            return context.get_variable(content_var)
        
        # 获取最近的输出
        variables = context.state.get("variables", {})
        
        # 尝试获取常见的输出变量
        for var_name in ["llm_output", "result", "output", "response"]:
            for key, value in variables.items():
                if var_name in key.lower():
                    return value
        
        return variables


class AgentNode(BaseNode):
    """智能体引用节点 - 调用其他Agent"""
    
    node_type = "agent"
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """调用Agent"""
        try:
            agent_id = self.config.get("agent_id")
            input_var = self.config.get("input_variable", "input")
            
            if not agent_id:
                return NodeResult(
                    success=False,
                    error="No agent_id specified",
                    status=NodeStatus.FAILED
                )
            
            # 获取输入
            input_text = context.get_variable(input_var, "")
            
            # 调用Agent
            start_time = datetime.now()
            result = await self._call_agent(agent_id, input_text, context)
            end_time = datetime.now()
            
            output_var = self.config.get("output_variable", f"agent_{agent_id}_response")
            
            context.add_debug_info({
                "type": "agent_call",
                "agent_id": agent_id,
                "duration_ms": (end_time - start_time).total_seconds() * 1000
            })
            
            return NodeResult(
                success=True,
                output={
                    output_var: result.get("response"),
                    f"{output_var}_full": result
                },
                status=NodeStatus.COMPLETED
            )
            
        except Exception as e:
            return NodeResult(success=False, error=str(e), status=NodeStatus.FAILED)
    
    async def _call_agent(self, agent_id: int, input_text: str, 
                          context: NodeContext) -> Dict[str, Any]:
        """调用Agent"""
        if context.db_session:
            try:
                from ...services.agent_manager import AgentManager
                
                agent_manager = AgentManager(context.db_session)
                response = await agent_manager.run_agent(
                    agent_id=agent_id,
                    user_input=input_text,
                    user_id=context.user_id
                )
                
                return {"response": response, "success": True}
                
            except Exception as e:
                return {"response": None, "success": False, "error": str(e)}
        
        # 模拟响应
        return {"response": f"Agent {agent_id} response to: {input_text[:50]}...", "success": True}
