"""Base node classes and types for LangGraph workflow."""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List, TypedDict, Annotated
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime

from langchain_core.messages import BaseMessage, HumanMessage, AIMessage
from langgraph.graph.message import add_messages


class NodeStatus(Enum):
    """节点执行状态"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"
    WAITING = "waiting"


@dataclass
class NodeResult:
    """节点执行结果"""
    success: bool
    output: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None
    status: NodeStatus = NodeStatus.COMPLETED
    next_node: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self):
        return {
            "success": self.success,
            "output": self.output,
            "error": self.error,
            "status": self.status.value,
            "next_node": self.next_node,
            "metadata": self.metadata
        }


class WorkflowState(TypedDict):
    """工作流状态"""
    messages: Annotated[List[BaseMessage], add_messages]
    variables: Dict[str, Any]
    current_node: str
    history: List[Dict[str, Any]]
    status: str
    memory: Dict[str, Any]
    debug_info: List[Dict[str, Any]]
    iteration_data: Dict[str, Any]
    waiting_for_input: bool
    input_request: Optional[Dict[str, Any]]


@dataclass
class NodeContext:
    """节点执行上下文"""
    node_id: str
    node_type: str
    config: Dict[str, Any]
    state: WorkflowState
    db_session: Any = None
    llm_service: Any = None
    execution_id: Optional[int] = None
    user_id: Optional[int] = None
    debug_mode: bool = False
    
    def get_variable(self, name: str, default: Any = None) -> Any:
        """获取变量值"""
        return self.state.get("variables", {}).get(name, default)
    
    def set_variable(self, name: str, value: Any) -> None:
        """设置变量值"""
        if "variables" not in self.state:
            self.state["variables"] = {}
        self.state["variables"][name] = value
    
    def add_debug_info(self, info: Dict[str, Any]) -> None:
        """添加调试信息"""
        if self.debug_mode:
            if "debug_info" not in self.state:
                self.state["debug_info"] = []
            self.state["debug_info"].append({
                "node_id": self.node_id,
                "timestamp": datetime.now().isoformat(),
                **info
            })


class BaseNode(ABC):
    """节点基类"""
    
    node_type: str = "base"
    
    def __init__(self, node_id: str, config: Dict[str, Any]):
        self.node_id = node_id
        self.config = config
    
    @abstractmethod
    async def execute(self, context: NodeContext) -> NodeResult:
        """执行节点逻辑"""
        pass
    
    def validate_config(self) -> List[str]:
        """验证节点配置，返回错误列表"""
        return []
    
    def get_input_variables(self) -> List[str]:
        """获取输入变量名列表"""
        return self.config.get("input_variables", [])
    
    def get_output_variables(self) -> List[str]:
        """获取输出变量名列表"""
        return self.config.get("output_variables", [])
    
    def format_template(self, template: str, variables: Dict[str, Any]) -> str:
        """格式化模板字符串"""
        try:
            result = template
            for key, value in variables.items():
                result = result.replace(f"{{{key}}}", str(value))
                result = result.replace(f"{{{{" + key + "}}}}", str(value))
            return result
        except Exception:
            return template
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "node_id": self.node_id,
            "node_type": self.node_type,
            "config": self.config
        }


class StartNode(BaseNode):
    """开始节点"""
    
    node_type = "start"
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """初始化工作流状态"""
        initial_vars = self.config.get("initial_variables", {})
        
        return NodeResult(
            success=True,
            output={"initialized": True, "variables": initial_vars},
            status=NodeStatus.COMPLETED,
            metadata={"start_time": datetime.now().isoformat()}
        )


class EndNode(BaseNode):
    """结束节点"""
    
    node_type = "end"
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """结束工作流"""
        output_vars = self.config.get("output_variables", [])
        final_output = {}
        
        for var in output_vars:
            if var in context.state.get("variables", {}):
                final_output[var] = context.state["variables"][var]
        
        return NodeResult(
            success=True,
            output=final_output,
            status=NodeStatus.COMPLETED,
            metadata={"end_time": datetime.now().isoformat()}
        )


class VariableNode(BaseNode):
    """变量处理节点"""
    
    node_type = "variable"
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """处理变量操作"""
        operation = self.config.get("operation", "set")  # set, get, delete, transform
        var_name = self.config.get("variable_name")
        var_value = self.config.get("value")
        
        if operation == "set":
            context.set_variable(var_name, var_value)
            return NodeResult(success=True, output={var_name: var_value})
        
        elif operation == "get":
            value = context.get_variable(var_name)
            return NodeResult(success=True, output={"value": value})
        
        elif operation == "delete":
            if var_name in context.state.get("variables", {}):
                del context.state["variables"][var_name]
            return NodeResult(success=True, output={"deleted": var_name})
        
        elif operation == "transform":
            # 支持简单的变换操作
            transform_type = self.config.get("transform_type", "none")
            source_var = context.get_variable(var_name)
            
            if transform_type == "uppercase":
                result = str(source_var).upper()
            elif transform_type == "lowercase":
                result = str(source_var).lower()
            elif transform_type == "json_parse":
                import json
                result = json.loads(str(source_var))
            elif transform_type == "json_stringify":
                import json
                result = json.dumps(source_var)
            else:
                result = source_var
            
            output_var = self.config.get("output_variable", f"{var_name}_transformed")
            context.set_variable(output_var, result)
            return NodeResult(success=True, output={output_var: result})
        
        return NodeResult(success=False, error=f"Unknown operation: {operation}")


class TextNode(BaseNode):
    """文本处理节点"""
    
    node_type = "text"
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """处理文本操作"""
        operation = self.config.get("operation", "template")
        
        if operation == "template":
            template = self.config.get("template", "")
            result = self.format_template(template, context.state.get("variables", {}))
            
        elif operation == "concat":
            texts = self.config.get("texts", [])
            separator = self.config.get("separator", "")
            resolved_texts = [
                context.get_variable(t) if t.startswith("$") else t
                for t in texts
            ]
            result = separator.join(str(t) for t in resolved_texts)
            
        elif operation == "split":
            text = self.config.get("text", "")
            if text.startswith("$"):
                text = context.get_variable(text[1:], "")
            separator = self.config.get("separator", "\n")
            result = text.split(separator)
            
        elif operation == "replace":
            text = self.config.get("text", "")
            if text.startswith("$"):
                text = context.get_variable(text[1:], "")
            find = self.config.get("find", "")
            replace_with = self.config.get("replace", "")
            result = text.replace(find, replace_with)
            
        else:
            result = ""
        
        output_var = self.config.get("output_variable", f"text_{self.node_id}")
        context.set_variable(output_var, result)
        
        return NodeResult(success=True, output={output_var: result})
