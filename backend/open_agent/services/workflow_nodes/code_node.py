"""Code Execution Node - Safe Python code execution.

Features:
- Sandboxed execution environment
- Variable access and output
- Timeout protection
- Safe built-in functions
"""

from typing import Dict, Any, List, Optional
import logging
import ast
import builtins
import asyncio
from concurrent.futures import ThreadPoolExecutor

from .base import BaseNode, NodeResult, NodeContext, NodeStatus

logger = logging.getLogger(__name__)


# Safe builtins for code execution
SAFE_BUILTINS = {
    'abs': builtins.abs,
    'all': builtins.all,
    'any': builtins.any,
    'bool': builtins.bool,
    'chr': builtins.chr,
    'dict': builtins.dict,
    'divmod': builtins.divmod,
    'enumerate': builtins.enumerate,
    'filter': builtins.filter,
    'float': builtins.float,
    'format': builtins.format,
    'frozenset': builtins.frozenset,
    'getattr': builtins.getattr,
    'hasattr': builtins.hasattr,
    'hash': builtins.hash,
    'hex': builtins.hex,
    'int': builtins.int,
    'isinstance': builtins.isinstance,
    'issubclass': builtins.issubclass,
    'iter': builtins.iter,
    'len': builtins.len,
    'list': builtins.list,
    'map': builtins.map,
    'max': builtins.max,
    'min': builtins.min,
    'next': builtins.next,
    'oct': builtins.oct,
    'ord': builtins.ord,
    'pow': builtins.pow,
    'print': builtins.print,
    'range': builtins.range,
    'repr': builtins.repr,
    'reversed': builtins.reversed,
    'round': builtins.round,
    'set': builtins.set,
    'slice': builtins.slice,
    'sorted': builtins.sorted,
    'str': builtins.str,
    'sum': builtins.sum,
    'tuple': builtins.tuple,
    'type': builtins.type,
    'zip': builtins.zip,
    'True': True,
    'False': False,
    'None': None,
}

# Dangerous modules/functions to block
BLOCKED_IMPORTS = {
    'os', 'sys', 'subprocess', 'shutil', 'socket', 'requests',
    'urllib', 'http', 'ftplib', 'smtplib', 'telnetlib',
    '__builtins__', '__import__', 'eval', 'exec', 'compile',
    'open', 'file', 'input', 'raw_input'
}


class CodeExecutionNode(BaseNode):
    """Code execution node for workflow.
    
    Config options:
        code: Python code to execute
        timeout_seconds: Execution timeout
        input_variables: Variables to pass to code
        output_variable: Variable name for result
        allow_imports: List of allowed module imports
    """
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """Execute Python code in sandboxed environment."""
        config = {**self.config, **context.config}
        
        code = config.get("code", "")
        if not code:
            return NodeResult(
                success=False,
                status=NodeStatus.FAILED,
                error="No code provided"
            )
        
        # Validate code safety
        safety_check = self._check_code_safety(code)
        if not safety_check["safe"]:
            return NodeResult(
                success=False,
                status=NodeStatus.FAILED,
                error=f"Code safety check failed: {safety_check['reason']}"
            )
        
        timeout = config.get("timeout_seconds", 30)
        
        # Prepare execution environment
        input_vars = config.get("input_variables", [])
        exec_globals = {
            '__builtins__': SAFE_BUILTINS,
            'variables': context.variables.copy(),
            'result': None,
            'output': {}
        }
        
        # Add allowed imports
        allowed_imports = config.get("allow_imports", ['json', 're', 'math', 'datetime', 'collections'])
        for module_name in allowed_imports:
            if module_name not in BLOCKED_IMPORTS:
                try:
                    exec_globals[module_name] = __import__(module_name)
                except ImportError:
                    pass
        
        # Add input variables directly
        for var_name in input_vars:
            if var_name in context.variables:
                exec_globals[var_name] = context.variables[var_name]
        
        # Execute code with timeout
        try:
            loop = asyncio.get_event_loop()
            with ThreadPoolExecutor(max_workers=1) as executor:
                future = loop.run_in_executor(
                    executor,
                    self._execute_code_sync,
                    code,
                    exec_globals,
                    {}
                )
                
                try:
                    result = await asyncio.wait_for(future, timeout=timeout)
                except asyncio.TimeoutError:
                    return NodeResult(
                        success=False,
                        status=NodeStatus.FAILED,
                        error=f"Code execution timed out after {timeout} seconds"
                    )
            
            if result.get("error"):
                return NodeResult(
                    success=False,
                    status=NodeStatus.FAILED,
                    error=result["error"]
                )
            
            output_var = config.get("output_variable", f"code_result_{context.node_id}")
            
            return NodeResult(
                success=True,
                variables={
                    output_var: result.get("result"),
                    **result.get("output", {})
                },
                metadata={
                    "execution_time_ms": result.get("execution_time_ms"),
                    "output_type": type(result.get("result")).__name__
                }
            )
            
        except Exception as e:
            logger.error(f"Code execution error: {str(e)}")
            return NodeResult(
                success=False,
                status=NodeStatus.FAILED,
                error=str(e)
            )
    
    def _execute_code_sync(
        self, 
        code: str, 
        globals_dict: Dict, 
        locals_dict: Dict
    ) -> Dict[str, Any]:
        """Execute code synchronously."""
        import time
        start_time = time.time()
        
        try:
            exec(code, globals_dict, locals_dict)
            
            return {
                "result": globals_dict.get("result") or locals_dict.get("result"),
                "output": globals_dict.get("output", {}),
                "execution_time_ms": (time.time() - start_time) * 1000,
                "error": None
            }
        except Exception as e:
            return {
                "result": None,
                "output": {},
                "execution_time_ms": (time.time() - start_time) * 1000,
                "error": str(e)
            }
    
    def _check_code_safety(self, code: str) -> Dict[str, Any]:
        """Check code for dangerous patterns.
        
        Args:
            code: Python code to check
            
        Returns:
            {"safe": bool, "reason": Optional[str]}
        """
        try:
            tree = ast.parse(code)
        except SyntaxError as e:
            return {"safe": False, "reason": f"Syntax error: {e}"}
        
        for node in ast.walk(tree):
            # Check for import statements
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                if isinstance(node, ast.Import):
                    module_names = [alias.name.split('.')[0] for alias in node.names]
                else:
                    module_names = [node.module.split('.')[0] if node.module else '']
                
                for mod in module_names:
                    if mod in BLOCKED_IMPORTS:
                        return {"safe": False, "reason": f"Import of '{mod}' is not allowed"}
            
            # Check for exec/eval calls
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name):
                    if node.func.id in ['exec', 'eval', 'compile', '__import__']:
                        return {"safe": False, "reason": f"Use of '{node.func.id}' is not allowed"}
            
            # Check for attribute access to dangerous modules
            if isinstance(node, ast.Attribute):
                if isinstance(node.value, ast.Name):
                    if node.value.id in BLOCKED_IMPORTS:
                        return {"safe": False, "reason": f"Access to '{node.value.id}' is not allowed"}
        
        return {"safe": True, "reason": None}
    
    def validate_config(self) -> List[str]:
        errors = []
        code = self.config.get("code", "")
        if not code:
            errors.append("Code is required")
        else:
            safety = self._check_code_safety(code)
            if not safety["safe"]:
                errors.append(safety["reason"])
        return errors
