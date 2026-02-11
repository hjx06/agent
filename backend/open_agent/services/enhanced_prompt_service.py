"""Enhanced Prompt Service - Prompt management with versioning and comparison."""

from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime
from sqlalchemy import select, update, delete, func, and_, or_
from sqlalchemy.orm import Session
import json
import re
from difflib import unified_diff

from ..db.database import get_db
from ..models.prompt_template import PromptTemplate
from ..models.prompt_extended import (
    PromptTemplateExtended, PromptVersion, PromptTestCase,
    PromptOptimizationHistory, PromptStatus, PromptCategory
)
from ..utils.logger import get_logger

logger = get_logger("enhanced_prompt_service")


class EnhancedPromptService:
    """增强的提示词服务 - 支持版本管理、比较和优化"""
    
    def __init__(self, db: Session):
        self.db = db
    
    # ========== 基础CRUD ==========
    
    def create_prompt(
        self,
        name: str,
        content: str,
        description: str = "",
        category: str = "general",
        variables: Optional[List[Dict[str, Any]]] = None,
        tags: Optional[List[str]] = None,
        agent_id: Optional[str] = None,
        created_by: Optional[str] = None,
        parent_id: Optional[str] = None
    ) -> PromptTemplateExtended:
        """创建提示词模板"""
        
        # 解析变量
        parsed_variables = variables or self._extract_variables(content)
        
        # 处理分类 Enum
        db_category = PromptCategory.TASK
        if category:
            if isinstance(category, str):
                cat_lower = category.lower()
                for pc in PromptCategory:
                    if pc.value == cat_lower or pc.name.lower() == cat_lower:
                        db_category = pc
                        break
            elif isinstance(category, PromptCategory):
                db_category = category

        # 处理 ID 类型转换
        try:
            if agent_id and isinstance(agent_id, str) and agent_id.isdigit():
                agent_id = int(agent_id)
            if created_by and isinstance(created_by, str) and created_by.isdigit():
                created_by = int(created_by)
            if parent_id and isinstance(parent_id, str) and parent_id.isdigit():
                parent_id = int(parent_id)
        except (ValueError, TypeError):
            pass

        prompt = PromptTemplateExtended(
            name=name,
            content=content,
            description=description,
            category=db_category,
            variables=parsed_variables,
            tags=tags or [],
            agent_id=agent_id,
            created_by=created_by,
            owner_id=created_by,
            parent_id=parent_id,
            status=PromptStatus.DRAFT,
            version=1,
            usage_count=0,
            avg_rating=0.0
        )
        
        self.db.add(prompt)
        self.db.commit()
        self.db.refresh(prompt)
        
        # 创建初始版本
        self._create_version(prompt, "初始版本", created_by)
        
        logger.info(f"Prompt created: {name}")
        return prompt
    
    def get_prompt(self, prompt_id: str) -> Optional[PromptTemplateExtended]:
        """获取提示词详情"""
        result = self.db.execute(
            select(PromptTemplateExtended).where(PromptTemplateExtended.id == prompt_id)
        )
        return result.scalar_one_or_none()
    
    def list_prompts(
        self,
        category: Optional[str] = None,
        status: Optional[str] = None,
        agent_id: Optional[str] = None,
        tags: Optional[List[str]] = None,
        search: Optional[str] = None,
        page: int = 1,
        page_size: int = 20
    ) -> Tuple[List[PromptTemplateExtended], int]:
        """列出提示词"""
        
        query = select(PromptTemplateExtended)
        
        conditions = []
        if category:
            conditions.append(PromptTemplateExtended.category == category)
        if status:
            conditions.append(PromptTemplateExtended.status == status)
        if agent_id:
            conditions.append(PromptTemplateExtended.agent_id == agent_id)
        if search:
            conditions.append(
                or_(
                    PromptTemplateExtended.name.ilike(f"%{search}%"),
                    PromptTemplateExtended.content.ilike(f"%{search}%"),
                    PromptTemplateExtended.description.ilike(f"%{search}%")
                )
            )
        
        if conditions:
            query = query.where(and_(*conditions))
        
        # 获取总数
        count_query = select(func.count()).select_from(query.subquery())
        total = self.db.scalar(count_query)
        
        # 分页
        query = query.offset((page - 1) * page_size).limit(page_size)
        query = query.order_by(PromptTemplateExtended.created_at.desc())
        
        result = self.db.execute(query)
        prompts = result.scalars().all()
        
        return list(prompts), total or 0
    
    def update_prompt(
        self,
        prompt_id: str,
        updates: Dict[str, Any],
        updated_by: Optional[str] = None,
        create_version: bool = True
    ) -> Optional[PromptTemplateExtended]:
        """更新提示词"""
        
        prompt = self.get_prompt(prompt_id)
        if not prompt:
            return None
        
        old_content = prompt.content
        
        # 更新字段
        for key, value in updates.items():
            # 特别处理 category 字段：将字符串或枚举名映射为 PromptCategory 实例
            if key == "category":
                db_category = None
                if value:
                    if isinstance(value, str):
                        cat_lower = value.lower()
                        for pc in PromptCategory:
                            if pc.value == cat_lower or pc.name.lower() == cat_lower:
                                db_category = pc
                                break
                    elif isinstance(value, PromptCategory):
                        db_category = value

                if db_category is not None:
                    setattr(prompt, "category", db_category)
                    continue
                else:
                    logger.warning(f"Unknown category value when updating prompt {prompt.id}: {value}")

            if hasattr(prompt, key):
                setattr(prompt, key, value)
        
        # 如果内容变更，更新版本
        if "content" in updates and updates["content"] != old_content:
            prompt.version += 1
            
            # 重新解析变量
            if "variables" not in updates:
                prompt.variables = self._extract_variables(updates["content"])
            
            if create_version:
                self._create_version(prompt, f"版本 {prompt.version}", updated_by)
        
        prompt.updated_at = datetime.utcnow()
        
        self.db.commit()
        self.db.refresh(prompt)
        
        logger.info(f"Prompt updated: {prompt_id}")
        return prompt
    
    def delete_prompt(self, prompt_id: str) -> bool:
        """删除提示词"""
        
        prompt = self.get_prompt(prompt_id)
        if not prompt:
            return False
        try:
            # 先删除相关的子记录（版本、测试用例、优化历史），以避免外键约束错误
            try:
                self.db.execute(delete(PromptVersion).where(PromptVersion.prompt_id == prompt_id))
            except Exception:
                logger.debug(f"No prompt versions to delete for prompt {prompt_id} or delete failed")

            try:
                self.db.execute(delete(PromptTestCase).where(PromptTestCase.prompt_id == prompt_id))
            except Exception:
                logger.debug(f"No prompt test cases to delete for prompt {prompt_id} or delete failed")

            try:
                self.db.execute(delete(PromptOptimizationHistory).where(PromptOptimizationHistory.prompt_id == prompt_id))
            except Exception:
                logger.debug(f"No prompt optimization history to delete for prompt {prompt_id} or delete failed")

            # 最后删除提示词本身
            self.db.delete(prompt)
            self.db.commit()

            logger.info(f"Prompt deleted: {prompt_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to delete prompt {prompt_id}: {e}")
            try:
                self.db.rollback()
            except Exception:
                pass
            return False
    
    # ========== 版本管理 ==========
    
    def _create_version(
        self,
        prompt: PromptTemplateExtended,
        notes: str,
        created_by: Optional[str]
    ) -> PromptVersion:
        """创建版本记录"""
        
        # Convert created_by to int if needed
        created_by_int = None
        if created_by:
            try:
                created_by_int = int(created_by) if isinstance(created_by, str) else created_by
            except (ValueError, TypeError):
                pass
        
        version = PromptVersion(
            prompt_id=prompt.id,
            version=prompt.version,
            content=prompt.content,
            variables=prompt.variables,
            change_log=notes,
            created_by=created_by_int
        )
        
        self.db.add(version)
        self.db.commit()
        
        return version
    
    def list_versions(
        self,
        prompt_id: str,
        page: int = 1,
        page_size: int = 20
    ) -> List[PromptVersion]:
        """列出版本历史"""
        
        result = self.db.execute(
            select(PromptVersion)
            .where(PromptVersion.prompt_id == prompt_id)
            .order_by(PromptVersion.version.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        
        return list(result.scalars().all())
    
    def get_version(
        self,
        prompt_id: str,
        version: int
    ) -> Optional[PromptVersion]:
        """获取指定版本"""
        
        result = self.db.execute(
            select(PromptVersion).where(
                and_(
                    PromptVersion.prompt_id == prompt_id,
                    PromptVersion.version == version
                )
            )
        )
        
        return result.scalar_one_or_none()
    
    def rollback_to_version(
        self,
        prompt_id: str,
        version: int,
        updated_by: Optional[str] = None
    ) -> Optional[PromptTemplateExtended]:
        """回滚到指定版本"""
        
        version_record = self.get_version(prompt_id, version)
        if not version_record:
            return None
        
        return self.update_prompt(
            prompt_id,
            {
                "content": version_record.content,
                "variables": version_record.variables
            },
            updated_by,
            create_version=True
        )
    
    def compare_versions(
        self,
        prompt_id: str,
        version1: int,
        version2: int
    ) -> Dict[str, Any]:
        """比较两个版本"""
        
        v1 = self.get_version(prompt_id, version1)
        v2 = self.get_version(prompt_id, version2)
        
        if not v1 or not v2:
            return {"error": "Version not found"}
        
        # 生成差异
        diff = list(unified_diff(
            v1.content.splitlines(keepends=True),
            v2.content.splitlines(keepends=True),
            fromfile=f"v{version1}",
            tofile=f"v{version2}",
            lineterm=""
        ))
        
        # 变量差异
        v1_vars = {v.get("name"): v for v in (v1.variables or [])}
        v2_vars = {v.get("name"): v for v in (v2.variables or [])}
        
        added_vars = [v for name, v in v2_vars.items() if name not in v1_vars]
        removed_vars = [v for name, v in v1_vars.items() if name not in v2_vars]
        modified_vars = [
            {"name": name, "old": v1_vars[name], "new": v2_vars[name]}
            for name in v1_vars
            if name in v2_vars and v1_vars[name] != v2_vars[name]
        ]
        
        return {
            "version1": version1,
            "version2": version2,
            "content_diff": diff,
            "diff_text": "\n".join(diff) if isinstance(diff, list) else (diff or ""),
            "variables": {
                "added": added_vars,
                "removed": removed_vars,
                "modified": modified_vars
            }
        }
    
    # ========== 变量管理 ==========
    
    def _extract_variables(self, content: str) -> List[Dict[str, Any]]:
        """从内容中提取变量"""
        
        # 匹配 {{variable_name}} 和 {variable_name} 格式
        patterns = [
            r'\{\{(\w+)\}\}',
            r'\{(\w+)\}'
        ]
        
        variables = set()
        for pattern in patterns:
            matches = re.findall(pattern, content)
            variables.update(matches)
        
        return [
            {
                "name": var,
                "type": "string",
                "required": True,
                "description": ""
            }
            for var in sorted(variables)
        ]
    
    def render_prompt(
        self,
        content: str,
        variables: Dict[str, Any]
    ) -> str:
        """渲染提示词"""
        
        result = content
        
        for key, value in variables.items():
            # 替换 {{key}} 格式
            result = result.replace(f"{{{{{key}}}}}", str(value))
            # 替换 {key} 格式
            result = result.replace(f"{{{key}}}", str(value))
        
        return result
    
    def validate_variables(
        self,
        prompt_id: str,
        variables: Dict[str, Any]
    ) -> Dict[str, Any]:
        """验证变量"""
        
        prompt = self.get_prompt(prompt_id)
        if not prompt:
            return {"valid": False, "errors": ["Prompt not found"]}
        
        errors = []
        warnings = []
        
        required_vars = {
            v.get("name"): v
            for v in (prompt.variables or [])
            if v.get("required", True)
        }
        
        # 检查必需变量
        for name, spec in required_vars.items():
            if name not in variables:
                errors.append(f"Missing required variable: {name}")
            elif variables[name] is None or variables[name] == "":
                errors.append(f"Variable {name} cannot be empty")
        
        # 检查未知变量
        known_vars = {v.get("name") for v in (prompt.variables or [])}
        for name in variables:
            if name not in known_vars:
                warnings.append(f"Unknown variable: {name}")
        
        return {
            "valid": len(errors) == 0,
            "errors": errors,
            "warnings": warnings
        }
    
    # ========== 测试用例 ==========
    
    def create_test_case(
        self,
        prompt_id: str,
        name: str,
        input_variables: Dict[str, Any],
        expected_output: Optional[str] = None,
        expected_patterns: Optional[List[str]] = None,
        created_by: Optional[str] = None
    ) -> PromptTestCase:
        """创建测试用例"""
        
        test_case = PromptTestCase(
            prompt_id=prompt_id,
            name=name,
            input_variables=input_variables,
            expected_output=expected_output,
            expected_patterns=expected_patterns or [],
            created_by=created_by
        )
        
        self.db.add(test_case)
        self.db.commit()
        self.db.refresh(test_case)
        
        return test_case
    
    def list_test_cases(
        self,
        prompt_id: str
    ) -> List[PromptTestCase]:
        """列出测试用例"""
        
        result = self.db.execute(
            select(PromptTestCase)
            .where(PromptTestCase.prompt_id == prompt_id)
            .order_by(PromptTestCase.created_at.desc())
        )
        
        return list(result.scalars().all())
    
    def run_test_case(
        self,
        test_case_id: str,
        llm_client: Any = None
    ) -> Dict[str, Any]:
        """运行测试用例"""
        
        result = self.db.execute(
            select(PromptTestCase).where(PromptTestCase.id == test_case_id)
        )
        test_case = result.scalar_one_or_none()
        
        if not test_case:
            return {"success": False, "error": "Test case not found"}
        
        prompt = self.get_prompt(test_case.prompt_id)
        if not prompt:
            return {"success": False, "error": "Prompt not found"}
        
        # 渲染提示词
        rendered = self.render_prompt(prompt.content, test_case.input_variables)
        
        # 调用LLM（如果提供）
        actual_output = None
        if llm_client:
            try:
                response = llm_client.chat(rendered)
                actual_output = response
            except Exception as e:
                return {"success": False, "error": str(e)}
        
        # 验证输出
        passed = True
        failures = []
        
        if test_case.expected_output and actual_output:
            if actual_output != test_case.expected_output:
                passed = False
                failures.append("Output mismatch")
        
        if test_case.expected_patterns and actual_output:
            for pattern in test_case.expected_patterns:
                if not re.search(pattern, actual_output):
                    passed = False
                    failures.append(f"Pattern not matched: {pattern}")
        
        # 更新测试用例
        test_case.last_run_at = datetime.utcnow()
        test_case.last_run_passed = passed
        test_case.last_run_output = actual_output
        
        self.db.commit()
        
        return {
            "success": True,
            "passed": passed,
            "rendered_prompt": rendered,
            "actual_output": actual_output,
            "failures": failures
        }
    
    # ========== 优化历史 ==========
    
    def record_optimization(
        self,
        prompt_id: str,
        original_content: str,
        optimized_content: str,
        optimization_type: str,
        improvements: Dict[str, Any],
        optimized_by: Optional[str] = None
    ) -> PromptOptimizationHistory:
        """记录优化历史"""
        
        record = PromptOptimizationHistory(
            prompt_id=prompt_id,
            original_content=original_content,
            optimized_content=optimized_content,
            optimization_type=optimization_type,
            improvements=improvements,
            optimized_by=optimized_by
        )
        
        self.db.add(record)
        self.db.commit()
        
        return record
    
    def get_optimization_history(
        self,
        prompt_id: str,
        limit: int = 10
    ) -> List[PromptOptimizationHistory]:
        """获取优化历史"""
        
        result = self.db.execute(
            select(PromptOptimizationHistory)
            .where(PromptOptimizationHistory.prompt_id == prompt_id)
            .order_by(PromptOptimizationHistory.created_at.desc())
            .limit(limit)
        )
        
        return list(result.scalars().all())
    
    # ========== AI优化 ==========
    
    def suggest_optimization(
        self,
        prompt_id: str,
        optimization_goal: str = "clarity",
        llm_client: Any = None
    ) -> Dict[str, Any]:
        """使用AI建议优化"""
        
        prompt = self.get_prompt(prompt_id)
        if not prompt:
            return {"error": "Prompt not found"}
        
        optimization_prompt = f"""分析以下提示词并提供优化建议：

当前提示词：
{prompt.content}

优化目标：{optimization_goal}

请提供：
1. 问题分析
2. 优化建议
3. 优化后的版本

请以JSON格式返回：
{{
    "analysis": "问题分析",
    "suggestions": ["建议1", "建议2"],
    "optimized_content": "优化后的内容"
}}
"""
        
        if llm_client:
            try:
                response = llm_client.chat(optimization_prompt)
                result = json.loads(response)
                
                return {
                    "success": True,
                    "original": prompt.content,
                    **result
                }
            except Exception as e:
                return {"success": False, "error": str(e)}
        
        return {
            "success": False,
            "error": "LLM client not provided"
        }

    async def suggest_optimization_async(
        self,
        prompt_id: str,
        optimization_goal: str = "clarity"
    ) -> Dict[str, Any]:
        """异步使用AI建议优化（会选择数据库中的激活 LLM 配置并调用 LLMService）"""
        from .llm_service import LLMService
        from ..core.config import get_settings
        from ..models.llm_config import LLMConfig as LLMConfigModel

        prompt = self.get_prompt(prompt_id)
        if not prompt:
            return {"error": "Prompt not found", "success": False}

        optimization_prompt = f"""分析以下提示词并提供优化建议：

当前提示词：
{prompt.content}

优化目标：{optimization_goal}

请提供：
1. 问题分析
2. 优化建议
3. 优化后的版本

请以JSON格式返回：
{{
    "analysis": "问题分析",
    "suggestions": ["建议1", "建议2"],
    "optimized_content": "优化后的内容"
}}
"""

        # 选择 LLM 配置：优先数据库中激活的配置
        llm_config = None
        try:
            llm_config = self.db.query(LLMConfigModel).filter(LLMConfigModel.is_active == True).first()
            if not llm_config:
                llm_config = self.db.query(LLMConfigModel).first()
        except Exception:
            llm_config = None

        # 如果仍然没有，从 settings 读取临时配置
        if not llm_config:
            settings = get_settings()
            llm_conf = settings.llm.get_current_config()

            class TempLLMConfig:
                def __init__(self, c):
                    self.model_name = c.get('model', 'gpt-3.5-turbo')
                    self.provider = c.get('provider', 'openai')
                    self.api_key = c.get('api_key')
                    self.base_url = c.get('base_url')
                    self.temperature = c.get('temperature', 0.7)
                    self.max_tokens = c.get('max_tokens', 2000)

            llm_config = TempLLMConfig(llm_conf)

        llm_service = LLMService()

        try:
            response = await llm_service.chat_completion(
                model_config=llm_config,
                messages=[{"role": "user", "content": optimization_prompt}],
                temperature=0.2,
                max_tokens=1500
            )

            # 尝试解析为JSON；先清理可能的 Markdown 代码块（```json ... ```）并提取首个 JSON 对象
            sanitized = response.strip()
            # 移除 ```json 或 ``` 前缀和末尾 ```
            sanitized = re.sub(r"^```(?:json)?\s*", "", sanitized, flags=re.I)
            sanitized = re.sub(r"\s*```$", "", sanitized)

            parsed = None
            # 尝试直接解析
            try:
                parsed = json.loads(sanitized)
            except Exception:
                # 试图从文本中提取第一个花括号包裹的 JSON 对象
                try:
                    first = sanitized.find('{')
                    last = sanitized.rfind('}')
                    if first != -1 and last != -1 and last > first:
                        json_str = sanitized[first:last+1]
                        parsed = json.loads(json_str)
                except Exception:
                    parsed = None

            if parsed and isinstance(parsed, dict):
                # 优先返回 optimized_content 字段（若存在）作为优化后的提示词
                optimized = parsed.get('optimized_content') or parsed.get('optimized_prompt') or parsed.get('optimized')
                # 若 optimized 包含代码块，做相同清理
                if isinstance(optimized, str):
                    optimized = re.sub(r"^```(?:json)?\s*", "", optimized, flags=re.I)
                    optimized = re.sub(r"\s*```$", "", optimized)

                result_obj = parsed
                # 将 optimized_content 保证存在于返回结果
                if optimized:
                    result_obj['optimized_content'] = optimized

                return {"success": True, "original": prompt.content, **result_obj}

            # 无法解析为 JSON -> 将原始响应作为 optimized_content 回传（之前前端直接显示原始 JSON 的情况即由此产生）
            return {"success": True, "original": prompt.content, "analysis": None, "suggestions": [], "optimized_content": response}

        except Exception as e:
            return {"success": False, "error": str(e)}
    
    # ========== 模板库 ==========
    
    def create_from_template(
        self,
        template_id: str,
        name: str,
        customizations: Optional[Dict[str, Any]] = None,
        created_by: Optional[str] = None
    ) -> Optional[PromptTemplateExtended]:
        """从模板创建提示词"""
        
        template = self.get_prompt(template_id)
        if not template:
            return None
        
        content = template.content
        
        # 应用自定义
        if customizations:
            for key, value in customizations.items():
                content = content.replace(f"[{key}]", str(value))
        
        return self.create_prompt(
            name=name,
            content=content,
            description=template.description,
            category=template.category,
            tags=template.tags,
            parent_id=str(template.id),
            created_by=created_by
        )
    
    def get_template_library(
        self,
        category: Optional[str] = None
    ) -> List[PromptTemplateExtended]:
        """获取模板库"""
        
        query = select(PromptTemplateExtended).where(
            PromptTemplateExtended.status == PromptStatus.PUBLISHED.value
        )
        
        if category:
            query = query.where(PromptTemplateExtended.category == category)
        
        query = query.order_by(
            PromptTemplateExtended.usage_count.desc()
        ).limit(50)
        
        result = self.db.execute(query)
        return list(result.scalars().all())
    
    # ========== 统计 ==========
    
    def record_usage(
        self,
        prompt_id: str,
        rating: Optional[float] = None
    ) -> None:
        """记录使用"""
        
        prompt = self.get_prompt(prompt_id)
        if prompt:
            prompt.usage_count += 1
            
            if rating is not None:
                # 更新平均评分
                total_rating = prompt.avg_rating * (prompt.usage_count - 1) + rating
                prompt.avg_rating = total_rating / prompt.usage_count
            
            self.db.commit()
    
    def get_usage_stats(
        self,
        prompt_id: str
    ) -> Dict[str, Any]:
        """获取使用统计"""
        
        prompt = self.get_prompt(prompt_id)
        if not prompt:
            return {}
        
        # 获取版本数
        version_count = self.db.scalar(
            select(func.count()).where(PromptVersion.prompt_id == prompt_id)
        )
        
        # 获取测试用例数
        test_count = self.db.scalar(
            select(func.count()).where(PromptTestCase.prompt_id == prompt_id)
        )
        
        return {
            "usage_count": prompt.usage_count,
            "avg_rating": prompt.avg_rating,
            "version_count": version_count or 0,
            "test_case_count": test_count or 0,
            "created_at": prompt.created_at.isoformat() if prompt.created_at else None,
            "updated_at": prompt.updated_at.isoformat() if prompt.updated_at else None
        }


# 服务实例获取函数
def get_enhanced_prompt_service() -> EnhancedPromptService:
    """获取增强提示词服务实例"""
    for db in get_db():
        return EnhancedPromptService(db)


