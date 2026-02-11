"""Question Node - Human-in-the-loop interaction."""

from typing import Dict, Any, List
from datetime import datetime

from .base import BaseNode, NodeContext, NodeResult, NodeStatus


class QuestionNode(BaseNode):
    """提问器节点 - 支持配置人机对话交互，提高业务灵活性"""
    
    node_type = "question"
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """执行提问"""
        try:
            # 获取配置
            question_text = self.config.get("question", "")
            question_type = self.config.get("question_type", "text")  # text, choice, confirm, form
            options = self.config.get("options", [])
            validation = self.config.get("validation", {})
            timeout = self.config.get("timeout", 300)  # 默认5分钟超时
            
            # 变量替换
            variables = context.state.get("variables", {})
            formatted_question = self.format_template(question_text, variables)
            
            # 检查是否已有用户输入
            input_var = f"user_input_{self.node_id}"
            user_input = context.get_variable(input_var)
            
            if user_input is not None:
                # 已有输入，验证并处理
                validation_result = self._validate_input(user_input, question_type, options, validation)
                
                if not validation_result["valid"]:
                    # 验证失败，继续等待
                    return NodeResult(
                        success=True,
                        output={
                            "validation_error": validation_result["error"],
                            "waiting_for_input": True
                        },
                        status=NodeStatus.WAITING,
                        metadata={
                            "question": formatted_question,
                            "question_type": question_type,
                            "options": options
                        }
                    )
                
                # 验证通过
                output_var = self.config.get("output_variable", f"answer_{self.node_id}")
                
                context.add_debug_info({
                    "type": "question_answered",
                    "question_type": question_type,
                    "answer": user_input
                })
                
                return NodeResult(
                    success=True,
                    output={
                        output_var: user_input,
                        "answered": True
                    },
                    status=NodeStatus.COMPLETED
                )
            
            # 没有输入，设置等待状态
            context.state["waiting_for_input"] = True
            context.state["input_request"] = {
                "node_id": self.node_id,
                "question": formatted_question,
                "question_type": question_type,
                "options": options,
                "validation": validation,
                "timeout": timeout,
                "input_variable": input_var
            }
            
            context.add_debug_info({
                "type": "waiting_for_input",
                "question_type": question_type,
                "question": formatted_question[:100]
            })
            
            return NodeResult(
                success=True,
                output={
                    "waiting_for_input": True,
                    "question": formatted_question,
                    "question_type": question_type,
                    "options": options
                },
                status=NodeStatus.WAITING,
                metadata={
                    "input_variable": input_var,
                    "timeout": timeout
                }
            )
            
        except Exception as e:
            return NodeResult(success=False, error=str(e), status=NodeStatus.FAILED)
    
    def _validate_input(self, input_value: Any, question_type: str, 
                        options: List, validation: Dict) -> Dict[str, Any]:
        """验证用户输入"""
        # 基于类型验证
        if question_type == "choice":
            valid_values = [opt if isinstance(opt, str) else opt.get("value") for opt in options]
            if input_value not in valid_values:
                return {
                    "valid": False,
                    "error": f"请从以下选项中选择: {', '.join(str(v) for v in valid_values)}"
                }
        
        elif question_type == "confirm":
            if input_value not in [True, False, "yes", "no", "是", "否", "确认", "取消"]:
                return {
                    "valid": False,
                    "error": "请回答是/否或确认/取消"
                }
        
        elif question_type == "number":
            try:
                num_value = float(input_value)
                min_val = validation.get("min")
                max_val = validation.get("max")
                
                if min_val is not None and num_value < min_val:
                    return {"valid": False, "error": f"值不能小于 {min_val}"}
                if max_val is not None and num_value > max_val:
                    return {"valid": False, "error": f"值不能大于 {max_val}"}
                    
            except (ValueError, TypeError):
                return {"valid": False, "error": "请输入有效的数字"}
        
        elif question_type == "text":
            if isinstance(input_value, str):
                min_len = validation.get("min_length", 0)
                max_len = validation.get("max_length")
                pattern = validation.get("pattern")
                
                if len(input_value) < min_len:
                    return {"valid": False, "error": f"输入长度不能少于 {min_len} 个字符"}
                if max_len and len(input_value) > max_len:
                    return {"valid": False, "error": f"输入长度不能超过 {max_len} 个字符"}
                
                if pattern:
                    import re
                    if not re.match(pattern, input_value):
                        return {"valid": False, "error": validation.get("pattern_error", "输入格式不正确")}
        
        elif question_type == "form":
            # 表单验证
            required_fields = validation.get("required", [])
            for field in required_fields:
                if not input_value.get(field):
                    return {"valid": False, "error": f"请填写必填字段: {field}"}
        
        return {"valid": True, "error": None}


class FormNode(QuestionNode):
    """表单节点 - 收集多个字段的用户输入"""
    
    node_type = "form"
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """执行表单收集"""
        fields = self.config.get("fields", [])
        
        if not fields:
            return NodeResult(
                success=False,
                error="No form fields defined",
                status=NodeStatus.FAILED
            )
        
        # 检查是否已有完整表单数据
        form_data = context.get_variable(f"form_{self.node_id}", {})
        
        # 检查必填字段
        required_fields = [f["name"] for f in fields if f.get("required", False)]
        missing_fields = [f for f in required_fields if f not in form_data]
        
        if not missing_fields:
            # 表单完成
            output_var = self.config.get("output_variable", f"form_data_{self.node_id}")
            
            return NodeResult(
                success=True,
                output={
                    output_var: form_data,
                    "form_completed": True
                },
                status=NodeStatus.COMPLETED
            )
        
        # 还需要收集数据
        context.state["waiting_for_input"] = True
        context.state["input_request"] = {
            "node_id": self.node_id,
            "question_type": "form",
            "fields": fields,
            "current_data": form_data,
            "missing_fields": missing_fields,
            "input_variable": f"form_{self.node_id}"
        }
        
        return NodeResult(
            success=True,
            output={
                "waiting_for_input": True,
                "fields": fields,
                "missing_fields": missing_fields
            },
            status=NodeStatus.WAITING
        )


class ConfirmNode(QuestionNode):
    """确认节点 - 简单的是/否确认"""
    
    node_type = "confirm"
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """执行确认"""
        # 设置为确认类型
        self.config["question_type"] = "confirm"
        self.config["options"] = [
            {"label": "确认", "value": True},
            {"label": "取消", "value": False}
        ]
        
        result = await super().execute(context)
        
        # 处理确认结果
        if result.status == NodeStatus.COMPLETED:
            output_var = self.config.get("output_variable", f"confirmed_{self.node_id}")
            answer = result.output.get(output_var)
            
            # 标准化确认值
            confirmed = answer in [True, "yes", "是", "确认", "确定", "ok"]
            result.output["confirmed"] = confirmed
            
            # 根据确认结果设置下一节点
            if confirmed:
                result.next_node = self.config.get("confirm_node")
            else:
                result.next_node = self.config.get("cancel_node")
        
        return result


class FeedbackNode(BaseNode):
    """反馈收集节点 - 收集用户反馈和评分"""
    
    node_type = "feedback"
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """收集用户反馈"""
        try:
            feedback_type = self.config.get("feedback_type", "rating")  # rating, text, both
            
            # 检查是否已有反馈
            feedback_var = f"feedback_{self.node_id}"
            feedback = context.get_variable(feedback_var)
            
            if feedback is not None:
                # 处理反馈
                output_var = self.config.get("output_variable", feedback_var)
                
                # 记录反馈（可以保存到数据库）
                context.add_debug_info({
                    "type": "feedback_collected",
                    "feedback_type": feedback_type,
                    "feedback": feedback
                })
                
                return NodeResult(
                    success=True,
                    output={
                        output_var: feedback,
                        "feedback_collected": True
                    },
                    status=NodeStatus.COMPLETED
                )
            
            # 请求反馈
            prompt = self.config.get("prompt", "请提供您的反馈")
            
            context.state["waiting_for_input"] = True
            context.state["input_request"] = {
                "node_id": self.node_id,
                "question_type": "feedback",
                "feedback_type": feedback_type,
                "prompt": prompt,
                "rating_scale": self.config.get("rating_scale", 5),
                "input_variable": feedback_var
            }
            
            return NodeResult(
                success=True,
                output={
                    "waiting_for_feedback": True,
                    "prompt": prompt
                },
                status=NodeStatus.WAITING
            )
            
        except Exception as e:
            return NodeResult(success=False, error=str(e), status=NodeStatus.FAILED)
