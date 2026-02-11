"""Database models for openAgent."""

from .user import User
from .conversation import Conversation
from .message import Message
from .knowledge_base import KnowledgeBase, Document, KnowledgeChunk, ConversationStarter
from .agent_config import AgentConfig
from .excel_file import ExcelFile
from .permission import Role, UserRole
from .llm_config import LLMConfig
from .workflow import Workflow, WorkflowExecution, NodeExecution
from .mcp_server import MCPServer
from .orchestration import Orchestration, OrchestrationExecution

# Enhanced models for Agent Platform
from .evaluation import EvaluationDataset, Evaluation, EvaluationResult, PromptEvaluation, EvaluationMetric, EvaluationStatus, DatasetType
from .industry_template import IndustryTemplate, UserTemplateInstance, TemplateCategory, TemplateType, TemplateStatus
from .plugin_extended import PluginExtended, PluginExecution, PluginVersion, PluginStatus, AuthType, PluginCategory
from .prompt_extended import PromptTemplateExtended, PromptVersion, PromptTestCase, PromptOptimizationHistory, PromptStatus, PromptCategory
from .agent_extended import AgentVersion, AssetMigration, MultiAgentConfig, SmartGuardrail

__all__ = [
    # Core models
    "User",
    "Conversation", 
    "Message",
    "KnowledgeBase",
    "Document",
    "KnowledgeChunk",
    "ConversationStarter",
    "AgentConfig",
    "ExcelFile",
    "MCPServer",
    "Role",
    "UserRole",
    "LLMConfig",
    "Workflow",
    "WorkflowExecution",
    "NodeExecution",
    "Orchestration",
    "OrchestrationExecution",
    
    # Evaluation models
    "EvaluationDataset",
    "Evaluation",
    "EvaluationResult",
    "PromptEvaluation",
    "EvaluationMetric",
    "EvaluationStatus",
    "DatasetType",
    
    # Industry template models
    "IndustryTemplate",
    "UserTemplateInstance",
    "TemplateCategory",
    "TemplateType",
    "TemplateStatus",
    
    # Plugin models
    "PluginExtended",
    "PluginExecution",
    "PluginVersion",
    "PluginStatus",
    "AuthType",
    "PluginCategory",
    
    # Prompt models
    "PromptTemplateExtended",
    "PromptVersion",
    "PromptTestCase",
    "PromptOptimizationHistory",
    "PromptStatus",
    "PromptCategory",
    
    # Agent models
    "AgentVersion",
    "AssetMigration",
    "MultiAgentConfig",
    "SmartGuardrail"
]