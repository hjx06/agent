"""Services package.

包含所有业务逻辑服务：
- instruction_optimizer: 应用指令配置与智能优化
- plugin_registry: 第三方插件注册管理
- conversation_starter: 开场白与推荐问题配置
- agent_debugger: 应用预览和调试功能
- agent_manager: 应用列表管理操作
- enhanced_rag_service: 原生RAG知识库能力
- model_config_service: 模型灵活配置
- version_manager: 多版本管理与回溯
- enhanced_plugin_service: 插件全生命周期管理
- enhanced_prompt_service: 提示词工程管理
- enhanced_evaluation_service: 自动化评测服务
- industry_template_service: 行业模板服务
- mcp_common_tools: MCP通用工具集
"""

from .instruction_optimizer import InstructionOptimizerService, get_instruction_optimizer
from .plugin_registry import PluginRegistryService, get_plugin_registry
from .conversation_starter import ConversationStarterService, get_conversation_starter_service
from .agent_debugger import AgentDebuggerService, get_agent_debugger
from .agent_manager import AgentManagementService, get_agent_manager
from .enhanced_rag_service import EnhancedRAGService, get_enhanced_rag_service
from .model_config_service import ModelConfigService, get_model_config_service
from .version_manager import VersionManagerService, get_version_manager

# Enhanced services for Agent Platform
from .enhanced_plugin_service import EnhancedPluginService
from .enhanced_prompt_service import EnhancedPromptService
from .enhanced_evaluation_service import EnhancedEvaluationService
from .industry_template_service import IndustryTemplateService
from .mcp_common_tools import MCPToolRegistry, BaseMCPTool

__all__ = [
    # Original services
    "InstructionOptimizerService",
    "get_instruction_optimizer",
    "PluginRegistryService",
    "get_plugin_registry",
    "ConversationStarterService",
    "get_conversation_starter_service",
    "AgentDebuggerService",
    "get_agent_debugger",
    "AgentManagementService",
    "get_agent_manager",
    "EnhancedRAGService",
    "get_enhanced_rag_service",
    "ModelConfigService",
    "get_model_config_service",
    "VersionManagerService",
    "get_version_manager",
    
    # Enhanced services
    "EnhancedPluginService",
    "EnhancedPromptService",
    "EnhancedEvaluationService",
    "IndustryTemplateService",
    "MCPToolRegistry",
    "BaseMCPTool",
]