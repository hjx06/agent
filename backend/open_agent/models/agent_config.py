"""Agent configuration model."""

from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime, JSON, Float
from sqlalchemy.sql import func
from ..db.base import BaseModel


class AgentConfig(BaseModel):
    """Agent configuration model."""
    
    __tablename__ = "agent_configs"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False, index=True)
    description = Column(Text, nullable=True)
    
    # Versioning
    version = Column(Integer, default=1)
    version_label = Column(String(50), nullable=True)  # e.g., "v1.0.0"
    parent_id = Column(Integer, nullable=True)  # Link to parent config for version history
    is_published = Column(Boolean, default=False)
    
    # Agent configuration
    enabled_tools = Column(JSON, nullable=False, default=list)
    max_iterations = Column(Integer, default=10)
    temperature = Column(Float, default=0.7)
    top_p = Column(Float, default=1.0)
    presence_penalty = Column(Float, default=0.0)
    frequency_penalty = Column(Float, default=0.0)
    system_message = Column(Text, nullable=True)
    user_prompt = Column(Text, nullable=True)  # User prompt template
    optimized_prompt = Column(Text, nullable=True)  # Result of instruction optimization
    verbose = Column(Boolean, default=True)
    
    # Model configuration
    model_config_id = Column(Integer, nullable=True)  # Reference to LLMConfig
    model_name = Column(String(100), default="gpt-3.5-turbo")
    max_tokens = Column(Integer, default=2048)
    
    # UI/Interaction configuration
    opening_remarks = Column(Text, nullable=True)
    suggested_questions = Column(JSON, nullable=True)  # List of strings

    # Knowledge base association (store IDs)
    knowledge_base_ids = Column(JSON, nullable=True, default=list)
    
    # Multi-agent configuration
    agent_type = Column(String(20), default="single")  # single, multi_agent_controller
    sub_agents = Column(JSON, nullable=True)  # List of agent_ids for multi-agent mode
    
    # Status
    is_active = Column(Boolean, default=True)
    is_default = Column(Boolean, default=False)

    
    def __repr__(self):
        return f"<AgentConfig(id={self.id}, name='{self.name}', version={self.version}, is_active={self.is_active})>"
    
    def to_dict(self):
        """Convert to dictionary."""
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "version": self.version,
            "version_label": self.version_label,
            "parent_id": self.parent_id,
            "is_published": self.is_published,
            "enabled_tools": self.enabled_tools or [],
            "max_iterations": self.max_iterations,
            "temperature": self.temperature,
            "top_p": self.top_p,
            "presence_penalty": self.presence_penalty,
            "frequency_penalty": self.frequency_penalty,
            "system_message": self.system_message,
            "system_prompt": self.system_message, # 前端兼容
            "user_prompt": self.user_prompt,
            "optimized_prompt": self.optimized_prompt,
            "verbose": self.verbose,
            "model_config_id": self.model_config_id,
            "model_name": self.model_name,
            "max_tokens": self.max_tokens,
            "opening_remarks": self.opening_remarks,
            "suggested_questions": self.suggested_questions or [],
            "knowledge_base_ids": self.knowledge_base_ids or [],
            "agent_type": self.agent_type,
            "sub_agents": self.sub_agents or [],
            "is_active": self.is_active,
            "is_default": self.is_default,
            "created_at": self.created_at,
            "updated_at": self.updated_at
        }
