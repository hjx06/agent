"""Condition Node - Conditional branching and routing."""

from typing import Dict, Any, List
from datetime import datetime

from .base import BaseNode, NodeContext, NodeResult, NodeStatus


class ConditionNode(BaseNode):
    """判断节点 - 支持用户定义条件判断与分支控制"""
    
    node_type = "condition"
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """执行条件判断"""
        try:
            # 获取条件配置
            conditions = self.config.get("conditions", [])
            default_branch = self.config.get("default_branch", None)
            
            if not conditions:
                return NodeResult(
                    success=False,
                    error="No conditions defined",
                    status=NodeStatus.FAILED
                )
            
            variables = context.state.get("variables", {})
            
            # 评估每个条件
            matched_branch = None
            matched_condition = None
            
            for condition in conditions:
                expression = condition.get("expression", "")
                branch = condition.get("branch", condition.get("next_node"))
                
                if self._evaluate_condition(expression, variables):
                    matched_branch = branch
                    matched_condition = expression
                    break
            
            # 使用默认分支
            if matched_branch is None:
                matched_branch = default_branch
            
            # 记录调试信息
            context.add_debug_info({
                "type": "condition_evaluation",
                "conditions_count": len(conditions),
                "matched": matched_condition,
                "branch": matched_branch
            })
            
            return NodeResult(
                success=True,
                output={
                    "matched_branch": matched_branch,
                    "matched_condition": matched_condition
                },
                status=NodeStatus.COMPLETED,
                next_node=matched_branch,
                metadata={
                    "evaluated_conditions": len(conditions),
                    "matched": matched_condition is not None
                }
            )
            
        except Exception as e:
            context.add_debug_info({"type": "error", "error": str(e)})
            return NodeResult(success=False, error=str(e), status=NodeStatus.FAILED)
    
    def _evaluate_condition(self, expression: str, variables: Dict[str, Any]) -> bool:
        """安全地评估条件表达式"""
        try:
            # 替换变量引用
            # 支持 $var 或 ${var} 格式
            import re
            
            def replace_var(match):
                var_name = match.group(1) or match.group(2)
                value = variables.get(var_name)
                if value is None:
                    return "None"
                elif isinstance(value, str):
                    return f"'{value}'"
                else:
                    return str(value)
            
            # 替换 ${var} 格式
            processed = re.sub(r'\$\{(\w+)\}', replace_var, expression)
            # 替换 $var 格式
            processed = re.sub(r'\$(\w+)', replace_var, processed)
            
            # 安全评估
            safe_globals = {
                "__builtins__": {
                    "len": len,
                    "str": str,
                    "int": int,
                    "float": float,
                    "bool": bool,
                    "list": list,
                    "dict": dict,
                    "True": True,
                    "False": False,
                    "None": None,
                    "and": None,  # 使用Python的and/or
                    "or": None,
                    "not": None,
                    "in": None,
                },
                "variables": variables
            }
            
            result = eval(processed, safe_globals, {"v": variables})
            return bool(result)
            
        except Exception as e:
            # 条件评估失败，返回False
            return False
    
    def validate_config(self) -> List[str]:
        """验证配置"""
        errors = []
        conditions = self.config.get("conditions", [])
        
        if not conditions:
            errors.append("判断节点需要配置conditions")
        else:
            for i, cond in enumerate(conditions):
                if not cond.get("expression"):
                    errors.append(f"条件 {i+1} 缺少expression")
                if not cond.get("branch") and not cond.get("next_node"):
                    errors.append(f"条件 {i+1} 缺少目标分支")
        
        return errors


class SwitchNode(BaseNode):
    """Switch节点 - 多分支选择"""
    
    node_type = "switch"
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """执行Switch选择"""
        try:
            # 获取要匹配的变量
            variable_name = self.config.get("variable")
            if not variable_name:
                return NodeResult(
                    success=False,
                    error="No variable specified for switch",
                    status=NodeStatus.FAILED
                )
            
            value = context.get_variable(variable_name)
            
            # 获取分支映射
            cases = self.config.get("cases", {})
            default_branch = self.config.get("default")
            
            # 查找匹配的分支
            matched_branch = cases.get(str(value), default_branch)
            
            context.add_debug_info({
                "type": "switch_evaluation",
                "variable": variable_name,
                "value": value,
                "branch": matched_branch
            })
            
            return NodeResult(
                success=True,
                output={
                    "matched_value": value,
                    "matched_branch": matched_branch
                },
                status=NodeStatus.COMPLETED,
                next_node=matched_branch
            )
            
        except Exception as e:
            return NodeResult(success=False, error=str(e), status=NodeStatus.FAILED)


class RouterNode(BaseNode):
    """路由节点 - 基于规则的智能路由"""
    
    node_type = "router"
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """执行智能路由"""
        try:
            routing_type = self.config.get("routing_type", "rule")  # rule, llm, weighted
            
            if routing_type == "rule":
                return await self._rule_based_routing(context)
            elif routing_type == "llm":
                return await self._llm_based_routing(context)
            elif routing_type == "weighted":
                return await self._weighted_routing(context)
            else:
                return NodeResult(
                    success=False,
                    error=f"Unknown routing type: {routing_type}",
                    status=NodeStatus.FAILED
                )
                
        except Exception as e:
            return NodeResult(success=False, error=str(e), status=NodeStatus.FAILED)
    
    async def _rule_based_routing(self, context: NodeContext) -> NodeResult:
        """规则路由"""
        rules = self.config.get("rules", [])
        default_route = self.config.get("default_route")
        
        variables = context.state.get("variables", {})
        
        for rule in rules:
            condition = rule.get("condition", "")
            target = rule.get("target")
            
            # 评估条件
            condition_node = ConditionNode(self.node_id, {"conditions": [{"expression": condition}]})
            if condition_node._evaluate_condition(condition, variables):
                return NodeResult(
                    success=True,
                    output={"route": target, "rule": condition},
                    next_node=target
                )
        
        return NodeResult(
            success=True,
            output={"route": default_route, "rule": "default"},
            next_node=default_route
        )
    
    async def _llm_based_routing(self, context: NodeContext) -> NodeResult:
        """LLM智能路由"""
        from langchain_openai import ChatOpenAI
        from langchain_core.messages import HumanMessage
        
        routes = self.config.get("routes", [])
        input_var = self.config.get("input_variable", "input")
        input_text = context.get_variable(input_var, "")
        
        # 构建路由选择提示
        routes_desc = "\n".join([
            f"- {r['name']}: {r.get('description', '')}"
            for r in routes
        ])
        
        prompt = f"""分析以下用户输入，选择最合适的处理路由。

可用路由:
{routes_desc}

用户输入: {input_text}

请返回最合适的路由名称（仅返回名称，不要其他内容）:"""
        
        llm_config = context.llm_service.get_config() if context.llm_service else {}
        llm = ChatOpenAI(
            model=self.config.get("model", "gpt-3.5-turbo"),
            api_key=llm_config.get("api_key", ""),
            base_url=llm_config.get("base_url", ""),
            temperature=0.1
        )
        
        response = await llm.ainvoke([HumanMessage(content=prompt)])
        selected_route = response.content.strip()
        
        # 查找对应的节点
        route_mapping = {r["name"]: r.get("target") for r in routes}
        target_node = route_mapping.get(selected_route)
        
        if not target_node:
            target_node = self.config.get("default_route")
        
        return NodeResult(
            success=True,
            output={"route": selected_route, "target": target_node},
            next_node=target_node
        )
    
    async def _weighted_routing(self, context: NodeContext) -> NodeResult:
        """加权随机路由"""
        import random
        
        routes = self.config.get("routes", [])
        
        # 计算权重总和
        total_weight = sum(r.get("weight", 1) for r in routes)
        
        # 随机选择
        rand_val = random.random() * total_weight
        cumulative = 0
        
        selected_route = None
        for route in routes:
            cumulative += route.get("weight", 1)
            if rand_val <= cumulative:
                selected_route = route
                break
        
        if not selected_route:
            selected_route = routes[0] if routes else {"name": "default", "target": None}
        
        return NodeResult(
            success=True,
            output={"route": selected_route["name"]},
            next_node=selected_route.get("target")
        )
