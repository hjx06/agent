"""Code Execution Node - Safe Python code execution in workflow."""

from typing import Dict, Any, List
from datetime import datetime
import ast
import traceback

from .base import BaseNode, NodeContext, NodeResult, NodeStatus


class CodeExecutionNode(BaseNode):
    """代码节点 - 支持引入代码片段，增强流程编程能力"""
    
    node_type = "code"
    
    # 允许使用的内置函数
    ALLOWED_BUILTINS = {
        'abs', 'all', 'any', 'bool', 'dict', 'enumerate', 'filter', 'float',
        'int', 'len', 'list', 'map', 'max', 'min', 'range', 'round', 'set',
        'sorted', 'str', 'sum', 'tuple', 'zip', 'type', 'isinstance',
        'print', 'format', 'repr', 'ord', 'chr', 'hex', 'oct', 'bin'
    }
    
    # 禁止的模块
    FORBIDDEN_MODULES = {
        'os', 'sys', 'subprocess', 'shutil', 'socket', 'pickle',
        'marshal', 'importlib', 'builtins', '__builtins__'
    }
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """执行代码"""
        try:
            code = self.config.get("code", "")
            
            if not code:
                return NodeResult(
                    success=False,
                    error="No code provided",
                    status=NodeStatus.FAILED
                )
            
            # 安全检查
            safety_check = self._check_code_safety(code)
            if not safety_check["safe"]:
                return NodeResult(
                    success=False,
                    error=f"Code safety violation: {safety_check['reason']}",
                    status=NodeStatus.FAILED
                )
            
            # 准备执行环境
            variables = context.state.get("variables", {}).copy()
            
            # 添加输入变量
            input_vars = self.config.get("input_variables", [])
            for var in input_vars:
                if var in context.state.get("variables", {}):
                    variables[var] = context.state["variables"][var]
            
            # 准备安全的执行环境
            safe_globals = self._create_safe_globals()
            safe_globals["variables"] = variables
            safe_globals["result"] = None
            
            # 执行代码
            start_time = datetime.now()
            timeout = self.config.get("timeout", 30)
            
            exec_result = await self._execute_with_timeout(code, safe_globals, timeout)
            
            end_time = datetime.now()
            
            if not exec_result["success"]:
                return NodeResult(
                    success=False,
                    error=exec_result["error"],
                    status=NodeStatus.FAILED
                )
            
            # 提取结果
            result = safe_globals.get("result")
            output_vars = self.config.get("output_variables", ["result"])
            
            output = {}
            for var in output_vars:
                if var in safe_globals:
                    output[var] = safe_globals[var]
                elif var == "result":
                    output["result"] = result
            
            # 如果定义了特定输出变量
            output_var = self.config.get("output_variable", "code_result")
            output[output_var] = result
            
            context.add_debug_info({
                "type": "code_execution",
                "code_length": len(code),
                "duration_ms": (end_time - start_time).total_seconds() * 1000,
                "output_vars": list(output.keys())
            })
            
            return NodeResult(
                success=True,
                output=output,
                status=NodeStatus.COMPLETED,
                metadata={
                    "execution_time": (end_time - start_time).total_seconds()
                }
            )
            
        except Exception as e:
            context.add_debug_info({"type": "error", "error": str(e)})
            return NodeResult(
                success=False,
                error=f"Code execution failed: {str(e)}",
                status=NodeStatus.FAILED
            )
    
    def _check_code_safety(self, code: str) -> Dict[str, Any]:
        """检查代码安全性"""
        try:
            # 解析AST
            tree = ast.parse(code)
            
            for node in ast.walk(tree):
                # 检查导入语句
                if isinstance(node, (ast.Import, ast.ImportFrom)):
                    module_name = ""
                    if isinstance(node, ast.Import):
                        module_name = node.names[0].name.split('.')[0]
                    elif isinstance(node, ast.ImportFrom) and node.module:
                        module_name = node.module.split('.')[0]
                    
                    if module_name in self.FORBIDDEN_MODULES:
                        return {
                            "safe": False,
                            "reason": f"Forbidden module: {module_name}"
                        }
                
                # 检查危险函数调用
                if isinstance(node, ast.Call):
                    if isinstance(node.func, ast.Name):
                        if node.func.id in ['eval', 'exec', 'compile', 'open', '__import__']:
                            return {
                                "safe": False,
                                "reason": f"Forbidden function: {node.func.id}"
                            }
                    elif isinstance(node.func, ast.Attribute):
                        # 检查危险属性访问
                        if node.func.attr in ['__class__', '__bases__', '__subclasses__', '__globals__']:
                            return {
                                "safe": False,
                                "reason": f"Forbidden attribute access: {node.func.attr}"
                            }
            
            return {"safe": True, "reason": None}
            
        except SyntaxError as e:
            return {"safe": False, "reason": f"Syntax error: {str(e)}"}
    
    def _create_safe_globals(self) -> Dict[str, Any]:
        """创建安全的全局命名空间"""
        import json
        import re
        import math
        from datetime import datetime, timedelta
        
        safe_builtins = {
            name: __builtins__[name] if isinstance(__builtins__, dict) else getattr(__builtins__, name)
            for name in self.ALLOWED_BUILTINS
            if (name in __builtins__ if isinstance(__builtins__, dict) else hasattr(__builtins__, name))
        }
        
        return {
            '__builtins__': safe_builtins,
            'json': json,
            're': re,
            'math': math,
            'datetime': datetime,
            'timedelta': timedelta,
        }
    
    async def _execute_with_timeout(self, code: str, globals_dict: Dict, timeout: int) -> Dict[str, Any]:
        """带超时的代码执行"""
        import asyncio
        
        def run_code():
            try:
                exec(code, globals_dict)
                return {"success": True, "error": None}
            except Exception as e:
                return {"success": False, "error": f"{type(e).__name__}: {str(e)}"}
        
        try:
            loop = asyncio.get_event_loop()
            result = await asyncio.wait_for(
                loop.run_in_executor(None, run_code),
                timeout=timeout
            )
            return result
        except asyncio.TimeoutError:
            return {"success": False, "error": f"Execution timeout ({timeout}s)"}
    
    def validate_config(self) -> List[str]:
        """验证配置"""
        errors = []
        code = self.config.get("code", "")
        
        if not code:
            errors.append("代码节点需要配置code")
        else:
            safety = self._check_code_safety(code)
            if not safety["safe"]:
                errors.append(f"代码安全检查失败: {safety['reason']}")
        
        return errors


class PythonFunctionNode(CodeExecutionNode):
    """Python函数节点 - 定义和调用Python函数"""
    
    node_type = "python_function"
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """执行Python函数"""
        function_name = self.config.get("function_name", "main")
        function_code = self.config.get("function_code", "")
        args = self.config.get("args", {})
        
        # 解析参数值
        resolved_args = {}
        for key, value in args.items():
            if isinstance(value, str) and value.startswith("$"):
                resolved_args[key] = context.get_variable(value[1:])
            else:
                resolved_args[key] = value
        
        # 构建完整代码
        full_code = f"""
{function_code}

# Call the function
result = {function_name}(**{repr(resolved_args)})
"""
        
        # 更新配置并执行
        self.config["code"] = full_code
        return await super().execute(context)


class DataTransformNode(CodeExecutionNode):
    """数据转换节点 - 预置常用数据处理操作"""
    
    node_type = "data_transform"
    
    TRANSFORM_TEMPLATES = {
        "filter": """
result = [item for item in variables.get('{input_var}', []) if {condition}]
""",
        "map": """
result = [{expression} for item in variables.get('{input_var}', [])]
""",
        "reduce": """
from functools import reduce
result = reduce(lambda acc, item: {expression}, variables.get('{input_var}', []), {initial})
""",
        "sort": """
result = sorted(variables.get('{input_var}', []), key=lambda x: {key}, reverse={reverse})
""",
        "group": """
from itertools import groupby
data = sorted(variables.get('{input_var}', []), key=lambda x: {key})
result = {{k: list(g) for k, g in groupby(data, key=lambda x: {key})}}
""",
        "flatten": """
result = [item for sublist in variables.get('{input_var}', []) for item in sublist]
""",
        "unique": """
result = list(dict.fromkeys(variables.get('{input_var}', [])))
"""
    }
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """执行数据转换"""
        transform_type = self.config.get("transform_type", "filter")
        input_var = self.config.get("input_variable", "data")
        
        if transform_type not in self.TRANSFORM_TEMPLATES:
            return NodeResult(
                success=False,
                error=f"Unknown transform type: {transform_type}",
                status=NodeStatus.FAILED
            )
        
        # 获取模板参数
        template_params = {
            "input_var": input_var,
            "condition": self.config.get("condition", "True"),
            "expression": self.config.get("expression", "item"),
            "key": self.config.get("key", "x"),
            "reverse": self.config.get("reverse", False),
            "initial": self.config.get("initial", 0)
        }
        
        # 生成代码
        code = self.TRANSFORM_TEMPLATES[transform_type].format(**template_params)
        
        self.config["code"] = code
        return await super().execute(context)
