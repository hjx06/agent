"""Agent configuration service."""

import json
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_

from ..models.agent_config import AgentConfig
from ..models.llm_config import LLMConfig
from ..utils.logger import get_logger
from ..utils.exceptions import ValidationError, NotFoundError
from .llm_service import LLMService

logger = get_logger("agent_config_service")


class AgentConfigService:
    """Service for managing agent configurations with dynamic optimization and versioning."""
    
    def __init__(self, db: Session):
        self.db = db
    
    def create_config(self, config_data: Dict[str, Any]) -> AgentConfig:
        """Create a new agent configuration (Version 1)."""
        try:
            if not config_data.get("name"):
                raise ValidationError("Configuration name is required")
            
            # Use data to create model instance
            config = AgentConfig(
                name=config_data["name"],
                description=config_data.get("description", ""),
                version=1,
                version_label=config_data.get("version_label", "v1.0.0"),
                is_published=config_data.get("is_published", False),
                enabled_tools=config_data.get("enabled_tools", []),
                max_iterations=config_data.get("max_iterations", 10),
                temperature=config_data.get("temperature", 0.7),
                top_p=config_data.get("top_p", 1.0),
                presence_penalty=config_data.get("presence_penalty", 0.0),
                frequency_penalty=config_data.get("frequency_penalty", 0.0),
                system_message=config_data.get("system_message", ""),
                optimized_prompt=config_data.get("optimized_prompt", ""),
                verbose=config_data.get("verbose", True),
                model_config_id=config_data.get("model_config_id"),
                model_name=config_data.get("model_name", "gpt-3.5-turbo"),
                max_tokens=config_data.get("max_tokens", 2048),
                opening_remarks=config_data.get("opening_remarks", ""),
                suggested_questions=config_data.get("suggested_questions", []),
                agent_type=config_data.get("agent_type", "single"),
                sub_agents=config_data.get("sub_agents", []),
                is_active=config_data.get("is_active", True),
                is_default=config_data.get("is_default", False)
            )
            
            if config.is_default:
                self.db.query(AgentConfig).filter(AgentConfig.is_default == True).update({"is_default": False})
            
            self.db.add(config)
            self.db.commit()
            self.db.refresh(config)
            return config
        except Exception as e:
            self.db.rollback()
            logger.error(f"Error creating agent config: {str(e)}")
            raise

    def create_new_version(self, parent_id: int, config_data: Dict[str, Any]) -> AgentConfig:
        """Create a new version of an existing configuration."""
        parent = self.get_config(parent_id)
        if not parent:
            raise NotFoundError(f"Parent configuration {parent_id} not found")
        
        # Increment version
        new_version = self.db.query(AgentConfig).filter(
            or_(AgentConfig.id == parent_id, AgentConfig.parent_id == parent_id)
        ).count() + 1
        
        config = AgentConfig(
            name=parent.name,
            description=config_data.get("description", parent.description),
            version=new_version,
            version_label=config_data.get("version_label", f"v{new_version}.0.0"),
            parent_id=parent_id,
            is_published=False,
            enabled_tools=config_data.get("enabled_tools", parent.enabled_tools),
            max_iterations=config_data.get("max_iterations", parent.max_iterations),
            temperature=config_data.get("temperature", parent.temperature),
            top_p=config_data.get("top_p", parent.top_p),
            presence_penalty=config_data.get("presence_penalty", parent.presence_penalty),
            frequency_penalty=config_data.get("frequency_penalty", parent.frequency_penalty),
            system_message=config_data.get("system_message", parent.system_message),
            optimized_prompt=config_data.get("optimized_prompt", parent.optimized_prompt),
            verbose=config_data.get("verbose", parent.verbose),
            model_config_id=config_data.get("model_config_id", parent.model_config_id),
            model_name=config_data.get("model_name", parent.model_name),
            max_tokens=config_data.get("max_tokens", parent.max_tokens),
            opening_remarks=config_data.get("opening_remarks", parent.opening_remarks),
            suggested_questions=config_data.get("suggested_questions", parent.suggested_questions),
            agent_type=config_data.get("agent_type", parent.agent_type),
            sub_agents=config_data.get("sub_agents", parent.sub_agents),
            is_active=True,
            is_default=False
        )
        
        self.db.add(config)
        self.db.commit()
        self.db.refresh(config)
        return config

    async def optimize_instruction(self, config_id: int, user_context: str) -> str:
        """Optimize system prompt using LLM based on user context."""
        config = self.get_config(config_id)
        if not config:
            raise NotFoundError("Config not found")
        
        llm_service = LLMService(self.db)
        # Use default active model for optimization
        prompt = f"""
        你是一个指令优化专家。请根据用户的应用场景和输入内容，优化并扩充以下智能体指令，使其更精准、专业、可执行。
        原始指令: {config.system_message}
        用户提供的增强背景/需求: {user_context}
        
        请直接输出优化后的完整系统指令，不要包含任何多余的解释。
        """
        
        optimized = await llm_service.completion(prompt)
        config.optimized_prompt = optimized
        self.db.commit()
        return optimized

    def rollback_version(self, config_id: int, version: int) -> AgentConfig:
        """Rollback to a specific version."""
        target = self.db.query(AgentConfig).filter(
            and_(or_(AgentConfig.id == config_id, AgentConfig.parent_id == config_id), 
                 AgentConfig.version == version)
        ).first()
        
        if not target:
            raise NotFoundError(f"Version {version} not found for config {config_id}")
        
        # Implement rollback by making this version the 'published' or 'active' one 
        # for that config name/group. Simplified here as setting is_published=True
        self.db.query(AgentConfig).filter(
            or_(AgentConfig.id == config_id, AgentConfig.parent_id == config_id)
        ).update({"is_published": False})
        
        target.is_published = True
        self.db.commit()
        return target

    def get_config(self, config_id: int) -> Optional[AgentConfig]:
        return self.db.query(AgentConfig).filter(AgentConfig.id == config_id).first()

    async def rag_hit_test(self, agent_id: int, query: str) -> List[Dict[str, Any]]:
        """(新) RAG 命中率测试：验证知识库检索效果"""
        from .knowledge_base import KnowledgeBaseService
        kb_service = KnowledgeBaseService(self.db)
        
        # 实际情况中可以从 agent_id 获取绑定的知识库
        # 这里统一调用检索服务进行模拟
        search_results = await kb_service.search_knowledge_base(query)
        return search_results

    def list_configs(self, search: str = None) -> List[AgentConfig]:
        """List latest versions of agent configs with search."""
        # Only get root configs or published versions
        query = self.db.query(AgentConfig).filter(AgentConfig.parent_id == None)
        if search:
            query = query.filter(AgentConfig.name.ilike(f"%{search}%"))
        return query.all()

    def publish_agent(self, config_id: int) -> AgentConfig:
        """发布 Agent：使其成为生产可用版本，并同步到 API 节点"""
        config = self.get_config(config_id)
        if not config:
            raise NotFoundError("Agent not found")
        
        # 将同名/同组的其他版本设为未发布
        self.db.query(AgentConfig).filter(
            or_(AgentConfig.id == config_id, AgentConfig.parent_id == config_id)
        ).update({"is_published": False})
        
        config.is_published = True
        self.db.commit()
        logger.info(f"Agent {config.name} (v{config.version}) published successfully.")
        return config

    def duplicate_config(self, config_id: int) -> AgentConfig:
        """Copy/Duplicate an agent configuration."""
        source = self.get_config(config_id)
        if not source:
            raise NotFoundError("Source config not found")
        
        new_data = source.to_dict()
        new_data.pop("id")
        new_data.pop("created_at")
        new_data.pop("updated_at")
        new_data["name"] = f"{source.name} (Copy)"
        new_data["is_default"] = False
        new_data["version"] = 1
        new_data["parent_id"] = None
        
        return self.create_config(new_data)

    def get_active_config(self) -> Optional[AgentConfig]:
        """Return the active agent configuration.

        Priority: published config -> default config -> latest active config
        """
        try:
            # Prefer published config
            cfg = (
                self.db.query(AgentConfig)
                .filter(AgentConfig.is_published == True)
                .order_by(AgentConfig.updated_at.desc())
                .first()
            )
            if cfg:
                return cfg

            # Then default
            cfg = self.db.query(AgentConfig).filter(AgentConfig.is_default == True).first()
            if cfg:
                return cfg

            # Fallback to most recently updated active config
            cfg = (
                self.db.query(AgentConfig)
                .filter(AgentConfig.is_active == True)
                .order_by(AgentConfig.updated_at.desc())
                .first()
            )
            return cfg
        except Exception as e:
            logger.warning(f"Failed to fetch active agent config: {e}")
            return None

    def get_config_dict(self, config_id: Optional[int] = None) -> Dict[str, Any]:
        """Return a plain dict of configuration values suitable for applying to in-memory agent config.

        If `config_id` is provided, return that config; otherwise return the active config.
        """
        try:
            cfg = None
            if config_id is not None:
                cfg = self.get_config(config_id)
            else:
                cfg = self.get_active_config()

            if not cfg:
                return {}

            data = cfg.to_dict()

            # Map to expected runtime keys
            result = {
                "enabled_tools": data.get("enabled_tools", []),
                "max_iterations": data.get("max_iterations", 10),
                "temperature": data.get("temperature", 0.7),
                "top_p": data.get("top_p", 1.0),
                "presence_penalty": data.get("presence_penalty", 0.0),
                "frequency_penalty": data.get("frequency_penalty", 0.0),
                "system_message": data.get("optimized_prompt") or data.get("system_message") or "",
                "verbose": data.get("verbose", True),
                "model_name": data.get("model_name"),
                "max_tokens": data.get("max_tokens"),
                "agent_type": data.get("agent_type"),
                "sub_agents": data.get("sub_agents", [])
            }

            return result
        except Exception as e:
            logger.warning(f"Failed to build config dict: {e}")
            return {}
