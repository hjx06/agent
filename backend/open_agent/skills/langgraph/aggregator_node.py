"""Aggregator Node - Variable aggregation and data merging."""

from typing import Dict, Any, List
from datetime import datetime

from .base import BaseNode, NodeContext, NodeResult, NodeStatus


class AggregatorNode(BaseNode):
    """变量聚合节点 - 实现复杂业务逻辑的统一处理"""
    
    node_type = "aggregator"
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """执行变量聚合"""
        try:
            aggregation_type = self.config.get("aggregation_type", "merge")
            input_variables = self.config.get("input_variables", [])
            
            variables = context.state.get("variables", {})
            
            # 收集输入值
            input_values = []
            input_map = {}
            for var_name in input_variables:
                value = variables.get(var_name)
                input_values.append(value)
                input_map[var_name] = value
            
            # 执行聚合
            if aggregation_type == "merge":
                result = self._merge(input_map)
            elif aggregation_type == "concat":
                result = self._concat(input_values)
            elif aggregation_type == "sum":
                result = self._sum(input_values)
            elif aggregation_type == "avg":
                result = self._avg(input_values)
            elif aggregation_type == "first":
                result = self._first(input_values)
            elif aggregation_type == "last":
                result = self._last(input_values)
            elif aggregation_type == "max":
                result = self._max(input_values)
            elif aggregation_type == "min":
                result = self._min(input_values)
            elif aggregation_type == "count":
                result = len([v for v in input_values if v is not None])
            elif aggregation_type == "flatten":
                result = self._flatten(input_values)
            elif aggregation_type == "unique":
                result = self._unique(input_values)
            elif aggregation_type == "custom":
                result = await self._custom_aggregation(input_map, context)
            else:
                result = input_map
            
            output_var = self.config.get("output_variable", f"aggregated_{self.node_id}")
            
            context.add_debug_info({
                "type": "aggregation",
                "aggregation_type": aggregation_type,
                "input_count": len(input_variables),
                "result_type": type(result).__name__
            })
            
            return NodeResult(
                success=True,
                output={output_var: result},
                status=NodeStatus.COMPLETED
            )
            
        except Exception as e:
            return NodeResult(success=False, error=str(e), status=NodeStatus.FAILED)
    
    def _merge(self, input_map: Dict[str, Any]) -> Dict[str, Any]:
        """合并字典"""
        result = {}
        for key, value in input_map.items():
            if isinstance(value, dict):
                result.update(value)
            else:
                result[key] = value
        return result
    
    def _concat(self, values: List[Any]) -> Any:
        """连接值"""
        separator = self.config.get("separator", "")
        
        # 过滤None值
        filtered = [v for v in values if v is not None]
        
        if not filtered:
            return ""
        
        # 判断类型
        first = filtered[0]
        
        if isinstance(first, str):
            return separator.join(str(v) for v in filtered)
        elif isinstance(first, list):
            result = []
            for v in filtered:
                if isinstance(v, list):
                    result.extend(v)
                else:
                    result.append(v)
            return result
        else:
            return separator.join(str(v) for v in filtered)
    
    def _sum(self, values: List[Any]) -> float:
        """求和"""
        total = 0
        for v in values:
            if isinstance(v, (int, float)):
                total += v
            elif isinstance(v, list):
                total += sum(x for x in v if isinstance(x, (int, float)))
        return total
    
    def _avg(self, values: List[Any]) -> float:
        """求平均值"""
        numbers = []
        for v in values:
            if isinstance(v, (int, float)):
                numbers.append(v)
            elif isinstance(v, list):
                numbers.extend(x for x in v if isinstance(x, (int, float)))
        
        return sum(numbers) / len(numbers) if numbers else 0
    
    def _first(self, values: List[Any]) -> Any:
        """获取第一个非空值"""
        for v in values:
            if v is not None:
                return v
        return None
    
    def _last(self, values: List[Any]) -> Any:
        """获取最后一个非空值"""
        for v in reversed(values):
            if v is not None:
                return v
        return None
    
    def _max(self, values: List[Any]) -> Any:
        """获取最大值"""
        numbers = []
        for v in values:
            if isinstance(v, (int, float)):
                numbers.append(v)
            elif isinstance(v, list):
                numbers.extend(x for x in v if isinstance(x, (int, float)))
        
        return max(numbers) if numbers else None
    
    def _min(self, values: List[Any]) -> Any:
        """获取最小值"""
        numbers = []
        for v in values:
            if isinstance(v, (int, float)):
                numbers.append(v)
            elif isinstance(v, list):
                numbers.extend(x for x in v if isinstance(x, (int, float)))
        
        return min(numbers) if numbers else None
    
    def _flatten(self, values: List[Any]) -> List:
        """展平嵌套列表"""
        result = []
        for v in values:
            if isinstance(v, list):
                result.extend(self._flatten(v))
            elif v is not None:
                result.append(v)
        return result
    
    def _unique(self, values: List[Any]) -> List:
        """去重"""
        flat = self._flatten(values)
        seen = set()
        result = []
        for item in flat:
            # 处理不可哈希的对象
            try:
                if item not in seen:
                    seen.add(item)
                    result.append(item)
            except TypeError:
                # 不可哈希的对象直接添加
                result.append(item)
        return result
    
    async def _custom_aggregation(self, input_map: Dict, context: NodeContext) -> Any:
        """自定义聚合（使用LLM）"""
        from langchain_openai import ChatOpenAI
        from langchain_core.messages import HumanMessage
        
        aggregation_prompt = self.config.get("aggregation_prompt", "")
        
        if not aggregation_prompt:
            return input_map
        
        # 构建提示
        import json
        data_str = json.dumps(input_map, ensure_ascii=False, indent=2)
        
        prompt = f"""{aggregation_prompt}

数据:
{data_str}

请返回聚合后的结果:"""
        
        llm_config = context.llm_service.get_config() if context.llm_service else {}
        llm = ChatOpenAI(
            model=self.config.get("model", "gpt-3.5-turbo"),
            api_key=llm_config.get("api_key", ""),
            base_url=llm_config.get("base_url", ""),
            temperature=0.3
        )
        
        response = await llm.ainvoke([HumanMessage(content=prompt)])
        
        # 尝试解析JSON
        try:
            return json.loads(response.content)
        except:
            return response.content


class ParallelAggregatorNode(AggregatorNode):
    """并行聚合节点 - 等待多个并行分支完成后聚合"""
    
    node_type = "parallel_aggregator"
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """等待并聚合并行分支结果"""
        try:
            # 获取需要等待的分支
            branches = self.config.get("branches", [])
            timeout = self.config.get("timeout", 60)
            require_all = self.config.get("require_all", True)
            
            # 检查分支完成状态
            variables = context.state.get("variables", {})
            completed_branches = []
            branch_results = {}
            
            for branch in branches:
                result_var = f"branch_{branch}_result"
                status_var = f"branch_{branch}_status"
                
                if variables.get(status_var) == "completed":
                    completed_branches.append(branch)
                    branch_results[branch] = variables.get(result_var)
            
            # 检查是否所有分支都完成
            if require_all and len(completed_branches) < len(branches):
                # 还需等待
                return NodeResult(
                    success=True,
                    output={"waiting_for": [b for b in branches if b not in completed_branches]},
                    status=NodeStatus.WAITING
                )
            
            # 执行聚合
            self.config["input_variables"] = [f"branch_{b}_result" for b in branches]
            return await super().execute(context)
            
        except Exception as e:
            return NodeResult(success=False, error=str(e), status=NodeStatus.FAILED)


class DataMergeNode(BaseNode):
    """数据合并节点 - 高级数据合并操作"""
    
    node_type = "data_merge"
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """执行数据合并"""
        try:
            merge_type = self.config.get("merge_type", "inner")  # inner, outer, left, right
            left_var = self.config.get("left_variable")
            right_var = self.config.get("right_variable")
            left_key = self.config.get("left_key")
            right_key = self.config.get("right_key")
            
            variables = context.state.get("variables", {})
            left_data = variables.get(left_var, [])
            right_data = variables.get(right_var, [])
            
            if not isinstance(left_data, list):
                left_data = [left_data]
            if not isinstance(right_data, list):
                right_data = [right_data]
            
            # 构建右侧索引
            right_index = {}
            for item in right_data:
                if isinstance(item, dict):
                    key = item.get(right_key or left_key)
                    if key is not None:
                        right_index.setdefault(key, []).append(item)
            
            # 执行合并
            result = []
            matched_right_keys = set()
            
            for left_item in left_data:
                if isinstance(left_item, dict):
                    key = left_item.get(left_key)
                    
                    if key in right_index:
                        matched_right_keys.add(key)
                        for right_item in right_index[key]:
                            merged = {**left_item, **right_item}
                            result.append(merged)
                    elif merge_type in ["left", "outer"]:
                        result.append(left_item)
            
            # 处理右侧未匹配的项
            if merge_type in ["right", "outer"]:
                for item in right_data:
                    if isinstance(item, dict):
                        key = item.get(right_key or left_key)
                        if key not in matched_right_keys:
                            result.append(item)
            
            output_var = self.config.get("output_variable", "merged_data")
            
            return NodeResult(
                success=True,
                output={
                    output_var: result,
                    f"{output_var}_count": len(result)
                }
            )
            
        except Exception as e:
            return NodeResult(success=False, error=str(e), status=NodeStatus.FAILED)
