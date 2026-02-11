"""Guardrail Node - Smart input/output validation and repair."""

from typing import Dict, Any, List, Optional
from datetime import datetime

from .base import BaseNode, NodeContext, NodeResult, NodeStatus


class GuardrailNode(BaseNode):
    """智能护栏节点 - 提供全面的链路处理能力，包括参数提取与修复"""
    
    node_type = "guardrail"
    
    # 预置的检查规则
    BUILTIN_RULES = {
        "pii_check": {
            "name": "个人信息检查",
            "patterns": [
                r"\b\d{18}\b",  # 身份证号
                r"\b1[3-9]\d{9}\b",  # 手机号
                r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b",  # 邮箱
            ],
            "action": "mask"
        },
        "profanity_check": {
            "name": "敏感词检查",
            "keywords": [],  # 自定义敏感词列表
            "action": "block"
        },
        "length_check": {
            "name": "长度检查",
            "min_length": 1,
            "max_length": 10000,
            "action": "truncate"
        },
        "format_check": {
            "name": "格式检查",
            "required_format": None,  # json, xml, etc.
            "action": "repair"
        },
        "injection_check": {
            "name": "注入检查",
            "patterns": [
                r"(?i)(drop|delete|truncate|insert|update)\s+(table|database)",
                r"<script[^>]*>",
                r"javascript:",
            ],
            "action": "block"
        }
    }
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """执行护栏检查"""
        try:
            guardrail_type = self.config.get("guardrail_type", "input")  # input, output, both
            rules = self.config.get("rules", [])
            repair_enabled = self.config.get("repair_enabled", True)
            
            # 获取要检查的内容
            if guardrail_type == "input":
                content = self._get_input_content(context)
            elif guardrail_type == "output":
                content = self._get_output_content(context)
            else:
                content = {
                    "input": self._get_input_content(context),
                    "output": self._get_output_content(context)
                }
            
            # 执行检查
            check_results = []
            all_passed = True
            repaired_content = content
            
            for rule in rules:
                rule_config = self._get_rule_config(rule)
                result = await self._check_rule(repaired_content, rule_config, context)
                check_results.append(result)
                
                if not result["passed"]:
                    all_passed = False
                    
                    # 尝试修复
                    if repair_enabled and result.get("can_repair"):
                        repaired_content = result.get("repaired_content", repaired_content)
                        result["repaired"] = True
                    elif result.get("action") == "block":
                        # 阻断
                        return NodeResult(
                            success=False,
                            output={
                                "blocked": True,
                                "reason": result.get("message"),
                                "rule": rule_config.get("name")
                            },
                            status=NodeStatus.FAILED,
                            error=f"Guardrail blocked: {result.get('message')}"
                        )
            
            # 参数提取
            extracted_params = {}
            if self.config.get("parameter_extraction"):
                extracted_params = await self._extract_parameters(repaired_content, context)
            
            output_var = self.config.get("output_variable", f"guardrail_result_{self.node_id}")
            
            context.add_debug_info({
                "type": "guardrail_check",
                "guardrail_type": guardrail_type,
                "rules_checked": len(rules),
                "all_passed": all_passed,
                "repairs_made": sum(1 for r in check_results if r.get("repaired"))
            })
            
            return NodeResult(
                success=True,
                output={
                    output_var: repaired_content,
                    f"{output_var}_original": content,
                    "check_results": check_results,
                    "all_passed": all_passed,
                    "extracted_params": extracted_params
                },
                status=NodeStatus.COMPLETED
            )
            
        except Exception as e:
            return NodeResult(success=False, error=str(e), status=NodeStatus.FAILED)
    
    def _get_input_content(self, context: NodeContext) -> Any:
        """获取输入内容"""
        input_var = self.config.get("input_variable", "input")
        return context.get_variable(input_var, "")
    
    def _get_output_content(self, context: NodeContext) -> Any:
        """获取输出内容"""
        output_var = self.config.get("check_output_variable")
        if output_var:
            return context.get_variable(output_var, "")
        
        # 获取最新的LLM输出
        messages = context.state.get("messages", [])
        if messages:
            last_message = messages[-1]
            return last_message.content if hasattr(last_message, 'content') else str(last_message)
        return ""
    
    def _get_rule_config(self, rule: Any) -> Dict[str, Any]:
        """获取规则配置"""
        if isinstance(rule, str):
            # 使用预置规则
            return self.BUILTIN_RULES.get(rule, {"name": rule, "action": "warn"})
        elif isinstance(rule, dict):
            # 合并预置规则和自定义配置
            base_rule = rule.get("type")
            if base_rule and base_rule in self.BUILTIN_RULES:
                config = self.BUILTIN_RULES[base_rule].copy()
                config.update(rule)
                return config
            return rule
        return {"name": "unknown", "action": "warn"}
    
    async def _check_rule(self, content: Any, rule_config: Dict, context: NodeContext) -> Dict[str, Any]:
        """检查单个规则"""
        import re
        
        rule_name = rule_config.get("name", "unknown")
        action = rule_config.get("action", "warn")
        
        content_str = str(content) if not isinstance(content, str) else content
        
        # 模式匹配检查
        patterns = rule_config.get("patterns", [])
        for pattern in patterns:
            if re.search(pattern, content_str):
                return {
                    "rule": rule_name,
                    "passed": False,
                    "message": f"内容匹配到禁止模式",
                    "action": action,
                    "can_repair": action in ["mask", "replace"],
                    "repaired_content": re.sub(pattern, "[已屏蔽]", content_str) if action == "mask" else content
                }
        
        # 关键词检查
        keywords = rule_config.get("keywords", [])
        for keyword in keywords:
            if keyword.lower() in content_str.lower():
                return {
                    "rule": rule_name,
                    "passed": False,
                    "message": f"内容包含敏感关键词",
                    "action": action,
                    "can_repair": action == "mask",
                    "repaired_content": content_str.replace(keyword, "[已屏蔽]") if action == "mask" else content
                }
        
        # 长度检查
        min_length = rule_config.get("min_length")
        max_length = rule_config.get("max_length")
        
        if min_length and len(content_str) < min_length:
            return {
                "rule": rule_name,
                "passed": False,
                "message": f"内容长度小于最小要求 ({min_length})",
                "action": action,
                "can_repair": False
            }
        
        if max_length and len(content_str) > max_length:
            return {
                "rule": rule_name,
                "passed": False,
                "message": f"内容长度超过最大限制 ({max_length})",
                "action": action,
                "can_repair": action == "truncate",
                "repaired_content": content_str[:max_length] if action == "truncate" else content
            }
        
        # 格式检查
        required_format = rule_config.get("required_format")
        if required_format:
            format_valid, repaired = self._check_format(content_str, required_format)
            if not format_valid:
                return {
                    "rule": rule_name,
                    "passed": False,
                    "message": f"内容格式不符合要求 ({required_format})",
                    "action": action,
                    "can_repair": repaired is not None,
                    "repaired_content": repaired
                }
        
        return {"rule": rule_name, "passed": True, "message": "检查通过", "action": None}
    
    def _check_format(self, content: str, required_format: str) -> tuple:
        """检查并尝试修复格式"""
        import json
        
        if required_format == "json":
            try:
                json.loads(content)
                return True, None
            except json.JSONDecodeError:
                # 尝试修复JSON
                repaired = self._try_repair_json(content)
                return False, repaired
        
        elif required_format == "number":
            try:
                float(content)
                return True, None
            except ValueError:
                # 尝试提取数字
                import re
                numbers = re.findall(r'-?\d+\.?\d*', content)
                if numbers:
                    return False, numbers[0]
                return False, None
        
        return True, None
    
    def _try_repair_json(self, content: str) -> Optional[str]:
        """尝试修复JSON"""
        import json
        
        # 常见的JSON修复尝试
        attempts = [
            content.strip(),
            content.replace("'", '"'),  # 单引号替换为双引号
            f'[{content}]',  # 尝试包装为数组
            f'{{"data": {content}}}',  # 尝试包装为对象
        ]
        
        for attempt in attempts:
            try:
                json.loads(attempt)
                return attempt
            except:
                continue
        
        return None
    
    async def _extract_parameters(self, content: Any, context: NodeContext) -> Dict[str, Any]:
        """提取参数"""
        extraction_config = self.config.get("parameter_extraction", {})
        extraction_type = extraction_config.get("type", "regex")  # regex, llm, schema
        
        if extraction_type == "regex":
            return self._regex_extract(str(content), extraction_config.get("patterns", {}))
        
        elif extraction_type == "llm":
            return await self._llm_extract(str(content), extraction_config, context)
        
        elif extraction_type == "schema":
            return self._schema_extract(content, extraction_config.get("schema", {}))
        
        return {}
    
    def _regex_extract(self, content: str, patterns: Dict[str, str]) -> Dict[str, Any]:
        """正则表达式提取"""
        import re
        
        extracted = {}
        for param_name, pattern in patterns.items():
            match = re.search(pattern, content)
            if match:
                extracted[param_name] = match.group(1) if match.groups() else match.group()
        
        return extracted
    
    async def _llm_extract(self, content: str, config: Dict, context: NodeContext) -> Dict[str, Any]:
        """LLM提取参数"""
        from langchain_openai import ChatOpenAI
        from langchain_core.messages import HumanMessage
        import json
        
        parameters = config.get("parameters", [])
        
        prompt = f"""从以下内容中提取参数:

内容: {content}

需要提取的参数:
{json.dumps(parameters, ensure_ascii=False, indent=2)}

请以JSON格式返回提取的参数:"""
        
        llm_config = context.llm_service.get_config() if context.llm_service else {}
        llm = ChatOpenAI(
            model="gpt-3.5-turbo",
            api_key=llm_config.get("api_key", ""),
            base_url=llm_config.get("base_url", ""),
            temperature=0.1
        )
        
        response = await llm.ainvoke([HumanMessage(content=prompt)])
        
        try:
            return json.loads(response.content)
        except:
            return {"raw_extraction": response.content}
    
    def _schema_extract(self, content: Any, schema: Dict) -> Dict[str, Any]:
        """基于schema提取"""
        if not isinstance(content, dict):
            return {}
        
        extracted = {}
        for field_name, field_config in schema.items():
            path = field_config.get("path", field_name)
            default = field_config.get("default")
            
            # 简单路径解析
            value = content
            for key in path.split("."):
                if isinstance(value, dict):
                    value = value.get(key)
                else:
                    value = None
                    break
            
            extracted[field_name] = value if value is not None else default
        
        return extracted


class ContentFilterNode(GuardrailNode):
    """内容过滤节点 - 专注于内容安全过滤"""
    
    node_type = "content_filter"
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """执行内容过滤"""
        # 使用预置的安全规则
        self.config["rules"] = [
            "pii_check",
            "profanity_check",
            "injection_check"
        ]
        self.config["repair_enabled"] = True
        
        return await super().execute(context)


class OutputValidatorNode(GuardrailNode):
    """输出验证节点 - 验证LLM输出"""
    
    node_type = "output_validator"
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """验证输出"""
        self.config["guardrail_type"] = "output"
        
        # 添加输出特定的验证规则
        expected_format = self.config.get("expected_format")
        if expected_format:
            self.config.setdefault("rules", []).append({
                "name": "format_validation",
                "required_format": expected_format,
                "action": "repair"
            })
        
        return await super().execute(context)
