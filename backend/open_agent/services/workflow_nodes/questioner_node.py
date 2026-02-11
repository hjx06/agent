"""Questioner Node - Human-in-the-loop interaction.

Features:
- Interactive question asking
- Suggested answers
- Input validation
- Timeout handling
"""

from typing import Dict, Any, List, Optional
from langchain_core.messages import AIMessage
import logging

from .base import BaseNode, NodeResult, NodeContext, NodeStatus

logger = logging.getLogger(__name__)


class QuestionerNode(BaseNode):
    """Questioner node for human interaction.
    
    Config options:
        question: Question to ask user
        question_variable: Variable containing dynamic question
        suggested_answers: List of suggested answers
        validation_rules: Input validation rules
        required: Whether input is required
        timeout_seconds: Timeout for response
        output_variable: Variable name for answer
    """
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """Execute questioner - triggers wait for input."""
        config = {**self.config, **context.config}
        
        # Get question
        question = config.get("question", "")
        question_var = config.get("question_variable")
        
        if question_var:
            question = context.get_variable(question_var, question)
        
        question = context.resolve_template(question) if question else "请提供更多信息："
        
        # Get suggested answers
        suggestions = config.get("suggested_answers", [])
        
        # Check if we already have a response (resuming from checkpoint)
        response_var = config.get("response_variable", f"response_{context.node_id}")
        existing_response = context.get_variable(response_var)
        
        if existing_response is not None:
            # Validate response if rules provided
            validation_rules = config.get("validation_rules", {})
            validation_result = self._validate_input(existing_response, validation_rules)
            
            if not validation_result["valid"]:
                return NodeResult(
                    success=False,
                    status=NodeStatus.WAITING,
                    variables={
                        "_questioner_error": validation_result["error"],
                        "_questioner_question": question,
                        "_questioner_suggestions": suggestions
                    },
                    messages=[AIMessage(content=f"{validation_result['error']}\n\n{question}")],
                    error=validation_result["error"]
                )
            
            # Response is valid, continue
            output_var = config.get("output_variable", f"answer_{context.node_id}")
            return NodeResult(
                success=True,
                variables={output_var: existing_response},
                metadata={
                    "question": question,
                    "response": existing_response
                }
            )
        
        # No response yet, wait for input
        return NodeResult(
            success=True,
            status=NodeStatus.WAITING,
            variables={
                "_questioner_node_id": context.node_id,
                "_questioner_question": question,
                "_questioner_suggestions": suggestions,
                "_questioner_required": config.get("required", True),
                "_questioner_timeout": config.get("timeout_seconds", 300)
            },
            messages=[AIMessage(content=question)],
            metadata={
                "waiting_for_input": True,
                "question": question,
                "suggestions": suggestions
            }
        )
    
    def _validate_input(
        self, 
        value: Any, 
        rules: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Validate user input against rules.
        
        Args:
            value: User input value
            rules: Validation rules
            
        Returns:
            {"valid": bool, "error": Optional[str]}
        """
        if not rules:
            return {"valid": True, "error": None}
        
        # Required check
        if rules.get("required", False) and not value:
            return {"valid": False, "error": "此项为必填"}
        
        # Type check
        expected_type = rules.get("type")
        if expected_type:
            if expected_type == "number":
                try:
                    float(value)
                except (ValueError, TypeError):
                    return {"valid": False, "error": "请输入有效的数字"}
            elif expected_type == "integer":
                try:
                    int(value)
                except (ValueError, TypeError):
                    return {"valid": False, "error": "请输入有效的整数"}
            elif expected_type == "email":
                import re
                if not re.match(r'^[\w\.-]+@[\w\.-]+\.\w+$', str(value)):
                    return {"valid": False, "error": "请输入有效的邮箱地址"}
        
        # Min/Max length
        min_len = rules.get("min_length")
        max_len = rules.get("max_length")
        if min_len and len(str(value)) < min_len:
            return {"valid": False, "error": f"输入长度不能少于{min_len}个字符"}
        if max_len and len(str(value)) > max_len:
            return {"valid": False, "error": f"输入长度不能超过{max_len}个字符"}
        
        # Pattern match
        pattern = rules.get("pattern")
        if pattern:
            import re
            if not re.match(pattern, str(value)):
                return {"valid": False, "error": rules.get("pattern_error", "输入格式不正确")}
        
        # Enum check
        allowed_values = rules.get("enum")
        if allowed_values and value not in allowed_values:
            return {"valid": False, "error": f"请从以下选项中选择: {', '.join(map(str, allowed_values))}"}
        
        return {"valid": True, "error": None}
    
    def validate_config(self) -> List[str]:
        errors = []
        if not self.config.get("question") and not self.config.get("question_variable"):
            errors.append("Either question or question_variable is required")
        return errors
