"""Guardrail Node - Parameter extraction, validation and repair.

Features:
- Pre-processing
- Post-repair
- NL2JSON conversion
- Parameter reflection
- Auto-query for missing info
- Auxiliary recognition
- Intent escape detection
"""

from typing import Dict, Any, List, Optional
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
import json
import logging
import re

from .base import BaseNode, NodeResult, NodeContext, NodeStatus

logger = logging.getLogger(__name__)


class GuardrailNode(BaseNode):
    """Guardrail node for parameter extraction and validation.
    
    Config options:
        guardrail_type: 'preprocess', 'postprocess', 'nl2json', 'validate', 'repair'
        input_variable: Variable containing input text
        schema: JSON schema for expected parameters
        required_fields: List of required field names
        validation_rules: Validation rules for fields
        repair_strategy: 'ask', 'default', 'infer'
        output_variable: Variable name for extracted data
        escape_detection: Enable intent escape detection
    """
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """Execute guardrail processing."""
        config = {**self.config, **context.config}
        
        guardrail_type = config.get("guardrail_type", "nl2json")
        
        if guardrail_type == "preprocess":
            return await self._preprocess(context, config)
        elif guardrail_type == "postprocess":
            return await self._postprocess(context, config)
        elif guardrail_type == "nl2json":
            return await self._nl2json(context, config)
        elif guardrail_type == "validate":
            return await self._validate(context, config)
        elif guardrail_type == "repair":
            return await self._repair(context, config)
        elif guardrail_type == "escape_detection":
            return await self._escape_detection(context, config)
        else:
            return NodeResult(
                success=False,
                status=NodeStatus.FAILED,
                error=f"Unknown guardrail type: {guardrail_type}"
            )
    
    async def _preprocess(self, context: NodeContext, config: Dict[str, Any]) -> NodeResult:
        """Pre-process input text before main processing."""
        input_var = config.get("input_variable", "input")
        input_text = context.get_variable(input_var, "")
        
        # Apply preprocessing rules
        rules = config.get("preprocess_rules", [])
        processed = input_text
        
        for rule in rules:
            rule_type = rule.get("type")
            
            if rule_type == "trim":
                processed = processed.strip()
            elif rule_type == "lowercase":
                processed = processed.lower()
            elif rule_type == "remove_punctuation":
                processed = re.sub(r'[^\w\s]', '', processed)
            elif rule_type == "normalize_whitespace":
                processed = re.sub(r'\s+', ' ', processed)
            elif rule_type == "regex_replace":
                pattern = rule.get("pattern", "")
                replacement = rule.get("replacement", "")
                processed = re.sub(pattern, replacement, processed)
            elif rule_type == "extract_keywords":
                # Use LLM to extract keywords
                processed = await self._extract_keywords(processed)
        
        output_var = config.get("output_variable", f"preprocessed_{context.node_id}")
        
        return NodeResult(
            success=True,
            variables={
                output_var: processed,
                f"{output_var}_original": input_text
            },
            metadata={"guardrail_type": "preprocess", "rules_applied": len(rules)}
        )
    
    async def _postprocess(self, context: NodeContext, config: Dict[str, Any]) -> NodeResult:
        """Post-process output after main processing."""
        input_var = config.get("input_variable", "output")
        input_text = context.get_variable(input_var, "")
        
        # Apply postprocessing rules
        rules = config.get("postprocess_rules", [])
        processed = input_text
        
        for rule in rules:
            rule_type = rule.get("type")
            
            if rule_type == "truncate":
                max_length = rule.get("max_length", 1000)
                if len(processed) > max_length:
                    processed = processed[:max_length] + "..."
            elif rule_type == "format_json":
                try:
                    data = json.loads(processed)
                    processed = json.dumps(data, ensure_ascii=False, indent=2)
                except:
                    pass
            elif rule_type == "remove_sensitive":
                # Remove potential sensitive data
                patterns = rule.get("patterns", [r'\b\d{11}\b', r'\b\d{18}\b'])
                for pattern in patterns:
                    processed = re.sub(pattern, '[REDACTED]', processed)
            elif rule_type == "add_disclaimer":
                disclaimer = rule.get("text", "")
                processed = f"{processed}\n\n{disclaimer}"
        
        output_var = config.get("output_variable", f"postprocessed_{context.node_id}")
        
        return NodeResult(
            success=True,
            variables={output_var: processed},
            metadata={"guardrail_type": "postprocess", "rules_applied": len(rules)}
        )
    
    async def _nl2json(self, context: NodeContext, config: Dict[str, Any]) -> NodeResult:
        """Convert natural language to structured JSON."""
        input_var = config.get("input_variable", "input")
        input_text = context.get_variable(input_var, "")
        
        schema = config.get("schema", {})
        
        from ...core.config import settings
        llm_config = settings.llm.get_current_config()
        
        llm = ChatOpenAI(
            model=llm_config.get("model", "gpt-4"),
            api_key=llm_config.get("api_key"),
            base_url=llm_config.get("base_url"),
            temperature=0.1
        )
        
        system_prompt = f"""你是一个参数提取专家。从用户输入中提取符合以下Schema的信息。

Schema: {json.dumps(schema, ensure_ascii=False, indent=2)}

规则:
1. 严格按照Schema定义的字段和类型提取
2. 如果信息缺失，使用null
3. 如果信息不确定，添加confidence字段表示置信度
4. 仅返回JSON，不要其他内容

输出格式:
{{
    "extracted": {{...提取的数据...}},
    "missing_fields": ["缺失的必填字段"],
    "confidence": 0.9,
    "needs_clarification": false
}}
"""
        
        try:
            response = await llm.ainvoke([
                SystemMessage(content=system_prompt),
                HumanMessage(content=f"请从以下文本提取参数:\n\n{input_text}")
            ])
            
            # Parse response
            result_text = response.content
            json_match = re.search(r'\{[\s\S]*\}', result_text)
            if json_match:
                result = json.loads(json_match.group())
            else:
                result = {"extracted": {}, "error": "Failed to parse response"}
            
            output_var = config.get("output_variable", f"extracted_{context.node_id}")
            extracted = result.get("extracted", {})
            
            return NodeResult(
                success=True,
                variables={
                    output_var: extracted,
                    f"{output_var}_full": result,
                    f"{output_var}_missing": result.get("missing_fields", []),
                    f"{output_var}_confidence": result.get("confidence", 0),
                    f"{output_var}_needs_clarification": result.get("needs_clarification", False)
                },
                metadata={
                    "guardrail_type": "nl2json",
                    "confidence": result.get("confidence", 0),
                    "missing_count": len(result.get("missing_fields", []))
                }
            )
            
        except Exception as e:
            logger.error(f"NL2JSON error: {str(e)}")
            return NodeResult(
                success=False,
                status=NodeStatus.FAILED,
                error=str(e)
            )
    
    async def _validate(self, context: NodeContext, config: Dict[str, Any]) -> NodeResult:
        """Validate extracted parameters."""
        input_var = config.get("input_variable", "extracted")
        data = context.get_variable(input_var, {})
        
        validation_rules = config.get("validation_rules", {})
        required_fields = config.get("required_fields", [])
        
        errors = []
        warnings = []
        
        # Check required fields
        for field in required_fields:
            if field not in data or data[field] is None:
                errors.append(f"Missing required field: {field}")
        
        # Apply validation rules
        for field, rules in validation_rules.items():
            value = data.get(field)
            
            if value is None:
                continue
            
            for rule in rules:
                rule_type = rule.get("type")
                
                if rule_type == "type":
                    expected_type = rule.get("expected")
                    if expected_type == "number" and not isinstance(value, (int, float)):
                        errors.append(f"Field '{field}' must be a number")
                    elif expected_type == "string" and not isinstance(value, str):
                        errors.append(f"Field '{field}' must be a string")
                    elif expected_type == "boolean" and not isinstance(value, bool):
                        errors.append(f"Field '{field}' must be a boolean")
                        
                elif rule_type == "range":
                    min_val = rule.get("min")
                    max_val = rule.get("max")
                    if min_val is not None and value < min_val:
                        errors.append(f"Field '{field}' must be >= {min_val}")
                    if max_val is not None and value > max_val:
                        errors.append(f"Field '{field}' must be <= {max_val}")
                        
                elif rule_type == "pattern":
                    pattern = rule.get("pattern")
                    if not re.match(pattern, str(value)):
                        errors.append(f"Field '{field}' does not match pattern")
                        
                elif rule_type == "enum":
                    allowed = rule.get("values", [])
                    if value not in allowed:
                        errors.append(f"Field '{field}' must be one of: {allowed}")
        
        output_var = config.get("output_variable", f"validated_{context.node_id}")
        
        return NodeResult(
            success=len(errors) == 0,
            status=NodeStatus.COMPLETED if len(errors) == 0 else NodeStatus.FAILED,
            variables={
                output_var: data,
                f"{output_var}_valid": len(errors) == 0,
                f"{output_var}_errors": errors,
                f"{output_var}_warnings": warnings
            },
            error="; ".join(errors) if errors else None,
            metadata={
                "guardrail_type": "validate",
                "error_count": len(errors),
                "warning_count": len(warnings)
            }
        )
    
    async def _repair(self, context: NodeContext, config: Dict[str, Any]) -> NodeResult:
        """Repair invalid or missing parameters."""
        input_var = config.get("input_variable", "extracted")
        data = context.get_variable(input_var, {})
        
        errors_var = config.get("errors_variable", f"{input_var}_errors")
        errors = context.get_variable(errors_var, [])
        
        repair_strategy = config.get("repair_strategy", "default")
        default_values = config.get("default_values", {})
        
        repaired_data = data.copy()
        repair_actions = []
        
        if repair_strategy == "default":
            # Apply default values
            for field, default in default_values.items():
                if field not in repaired_data or repaired_data[field] is None:
                    repaired_data[field] = default
                    repair_actions.append(f"Set '{field}' to default: {default}")
                    
        elif repair_strategy == "infer":
            # Use LLM to infer missing values
            from ...core.config import settings
            llm_config = settings.llm.get_current_config()
            
            llm = ChatOpenAI(
                model=llm_config.get("model", "gpt-4"),
                api_key=llm_config.get("api_key"),
                base_url=llm_config.get("base_url"),
                temperature=0.3
            )
            
            # Get original input for context
            original_input = context.get_variable("input", "")
            
            prompt = f"""基于以下信息推断缺失的参数值：

原始输入: {original_input}
已提取数据: {json.dumps(data, ensure_ascii=False)}
验证错误: {errors}
Schema: {json.dumps(config.get('schema', {}), ensure_ascii=False)}

请返回修复后的JSON数据："""
            
            try:
                response = await llm.ainvoke([HumanMessage(content=prompt)])
                json_match = re.search(r'\{[\s\S]*\}', response.content)
                if json_match:
                    repaired_data = json.loads(json_match.group())
                    repair_actions.append("Inferred missing values using LLM")
            except Exception as e:
                logger.warning(f"Repair inference failed: {e}")
                
        elif repair_strategy == "ask":
            # Generate questions for missing info
            missing_fields = [
                field for field, error in 
                [(e.split(":")[1].strip() if ":" in e else e, e) for e in errors]
                if "Missing" in error
            ]
            
            if missing_fields:
                questions = [f"请提供{field}的值" for field in missing_fields]
                
                return NodeResult(
                    success=True,
                    status=NodeStatus.WAITING,
                    variables={
                        "_repair_questions": questions,
                        "_repair_missing_fields": missing_fields,
                        "_repair_partial_data": data
                    },
                    metadata={
                        "guardrail_type": "repair",
                        "strategy": "ask",
                        "questions_count": len(questions)
                    }
                )
        
        output_var = config.get("output_variable", f"repaired_{context.node_id}")
        
        return NodeResult(
            success=True,
            variables={
                output_var: repaired_data,
                f"{output_var}_actions": repair_actions
            },
            metadata={
                "guardrail_type": "repair",
                "strategy": repair_strategy,
                "actions_count": len(repair_actions)
            }
        )
    
    async def _escape_detection(self, context: NodeContext, config: Dict[str, Any]) -> NodeResult:
        """Detect intent escape or topic change."""
        input_var = config.get("input_variable", "input")
        input_text = context.get_variable(input_var, "")
        
        current_intent = context.get_variable("current_intent", "")
        
        from ...core.config import settings
        llm_config = settings.llm.get_current_config()
        
        llm = ChatOpenAI(
            model=llm_config.get("model", "gpt-4"),
            api_key=llm_config.get("api_key"),
            base_url=llm_config.get("base_url"),
            temperature=0.1
        )
        
        prompt = f"""分析用户是否试图跳出当前对话意图或切换话题。

当前意图: {current_intent}
用户输入: {input_text}

返回JSON格式:
{{
    "is_escape": true/false,
    "escape_type": "topic_change" | "task_cancel" | "unrelated" | "none",
    "confidence": 0.9,
    "suggested_action": "continue" | "confirm_escape" | "redirect"
}}
"""
        
        try:
            response = await llm.ainvoke([HumanMessage(content=prompt)])
            json_match = re.search(r'\{[\s\S]*\}', response.content)
            if json_match:
                result = json.loads(json_match.group())
            else:
                result = {"is_escape": False, "escape_type": "none"}
            
            output_var = config.get("output_variable", "escape_detection")
            
            return NodeResult(
                success=True,
                variables={
                    output_var: result,
                    f"{output_var}_is_escape": result.get("is_escape", False),
                    f"{output_var}_type": result.get("escape_type", "none"),
                    f"{output_var}_action": result.get("suggested_action", "continue")
                },
                metadata={
                    "guardrail_type": "escape_detection",
                    "is_escape": result.get("is_escape", False)
                }
            )
            
        except Exception as e:
            logger.error(f"Escape detection error: {str(e)}")
            return NodeResult(
                success=True,
                variables={"escape_detection": {"is_escape": False}},
                metadata={"guardrail_type": "escape_detection", "error": str(e)}
            )
    
    async def _extract_keywords(self, text: str) -> str:
        """Extract keywords from text using LLM."""
        from ...core.config import settings
        llm_config = settings.llm.get_current_config()
        
        llm = ChatOpenAI(
            model=llm_config.get("model", "gpt-4"),
            api_key=llm_config.get("api_key"),
            base_url=llm_config.get("base_url"),
            temperature=0.1
        )
        
        response = await llm.ainvoke([
            HumanMessage(content=f"提取以下文本的关键词，用逗号分隔:\n\n{text}")
        ])
        
        return response.content
    
    def validate_config(self) -> List[str]:
        errors = []
        guardrail_type = self.config.get("guardrail_type")
        
        if guardrail_type == "nl2json" and not self.config.get("schema"):
            errors.append("Schema is required for NL2JSON guardrail")
        
        return errors
