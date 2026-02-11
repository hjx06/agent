"""Model Configuration Service with Flexible Settings.

模型灵活配置服务：提供模型下拉选择、参数模式设定与生成多样性控制。
满足不同场景下的模型调用需求。
"""

import json
from typing import Dict, Any, List, Optional
from datetime import datetime
from enum import Enum
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func, desc

from ..models.llm_config import LLMConfig
from ..core.config import get_settings
from ..utils.logger import get_logger

logger = get_logger("model_config_service")


# ==================== 枚举定义 ====================

class ModelProvider(str, Enum):
    """模型提供商"""
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    DEEPSEEK = "deepseek"
    DOUBAO = "doubao"  # 字节跳动豆包
    ZHIPU = "zhipu"  # 智谱 AI
    MOONSHOT = "moonshot"  # 月之暗面
    BAIDU = "baidu"  # 百度文心
    QWEN = "qwen"  # 阿里通义千问
    OLLAMA = "ollama"  # 本地模型
    CUSTOM = "custom"  # 自定义


class ParameterMode(str, Enum):
    """参数模式"""
    PRECISE = "precise"  # 精确模式：低温度，确定性输出
    BALANCED = "balanced"  # 平衡模式：中等参数
    CREATIVE = "creative"  # 创意模式：高温度，多样性输出
    CUSTOM = "custom"  # 自定义模式


class UsageScenario(str, Enum):
    """使用场景"""
    CHAT = "chat"  # 对话
    COMPLETION = "completion"  # 文本补全
    EMBEDDING = "embedding"  # 向量嵌入
    CODE = "code"  # 代码生成
    ANALYSIS = "analysis"  # 分析任务
    CREATIVE_WRITING = "creative_writing"  # 创意写作


# ==================== Pydantic 模型 ====================

class ModelInfo(BaseModel):
    """模型信息"""
    id: str
    name: str
    provider: ModelProvider
    description: Optional[str] = None
    context_length: int = 4096
    supports_function_calling: bool = True
    supports_vision: bool = False
    price_per_1k_input: Optional[float] = None
    price_per_1k_output: Optional[float] = None


class ParameterPreset(BaseModel):
    """参数预设"""
    mode: ParameterMode
    temperature: float
    top_p: float
    frequency_penalty: float
    presence_penalty: float
    max_tokens: int
    description: str


class ModelConfigCreate(BaseModel):
    """创建模型配置"""
    name: str
    provider: ModelProvider
    model_name: str
    api_key: str
    base_url: Optional[str] = None
    description: Optional[str] = None
    parameter_mode: ParameterMode = ParameterMode.BALANCED
    max_tokens: int = 2048
    temperature: float = 0.7
    top_p: float = 1.0
    frequency_penalty: float = 0.0
    presence_penalty: float = 0.0
    is_default: bool = False
    extra_config: Dict[str, Any] = Field(default_factory=dict)


class ModelTestRequest(BaseModel):
    """模型测试请求"""
    config_id: Optional[int] = None
    provider: Optional[ModelProvider] = None
    model_name: Optional[str] = None
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    test_prompt: str = "你好，请简单介绍一下你自己。"


# ==================== 预设定义 ====================

PARAMETER_PRESETS: Dict[ParameterMode, ParameterPreset] = {
    ParameterMode.PRECISE: ParameterPreset(
        mode=ParameterMode.PRECISE,
        temperature=0.1,
        top_p=0.9,
        frequency_penalty=0.0,
        presence_penalty=0.0,
        max_tokens=2048,
        description="精确模式：适用于需要确定性、一致性输出的场景，如数据提取、代码生成、FAQ问答"
    ),
    ParameterMode.BALANCED: ParameterPreset(
        mode=ParameterMode.BALANCED,
        temperature=0.7,
        top_p=1.0,
        frequency_penalty=0.0,
        presence_penalty=0.0,
        max_tokens=2048,
        description="平衡模式：适用于大多数通用场景，在创意性和准确性之间取得平衡"
    ),
    ParameterMode.CREATIVE: ParameterPreset(
        mode=ParameterMode.CREATIVE,
        temperature=1.0,
        top_p=1.0,
        frequency_penalty=0.5,
        presence_penalty=0.5,
        max_tokens=4096,
        description="创意模式：适用于创意写作、头脑风暴、故事生成等需要多样性输出的场景"
    )
}

# 内置模型列表
BUILTIN_MODELS: Dict[ModelProvider, List[ModelInfo]] = {
    ModelProvider.OPENAI: [
        ModelInfo(id="gpt-4o", name="GPT-4o", provider=ModelProvider.OPENAI, context_length=128000, supports_vision=True),
        ModelInfo(id="gpt-4o-mini", name="GPT-4o Mini", provider=ModelProvider.OPENAI, context_length=128000),
        ModelInfo(id="gpt-4-turbo", name="GPT-4 Turbo", provider=ModelProvider.OPENAI, context_length=128000, supports_vision=True),
        ModelInfo(id="gpt-3.5-turbo", name="GPT-3.5 Turbo", provider=ModelProvider.OPENAI, context_length=16385),
        ModelInfo(id="text-embedding-3-small", name="Embedding 3 Small", provider=ModelProvider.OPENAI, context_length=8191),
        ModelInfo(id="text-embedding-3-large", name="Embedding 3 Large", provider=ModelProvider.OPENAI, context_length=8191),
    ],
    ModelProvider.ANTHROPIC: [
        ModelInfo(id="claude-3-5-sonnet-20241022", name="Claude 3.5 Sonnet", provider=ModelProvider.ANTHROPIC, context_length=200000, supports_vision=True),
        ModelInfo(id="claude-3-opus-20240229", name="Claude 3 Opus", provider=ModelProvider.ANTHROPIC, context_length=200000, supports_vision=True),
        ModelInfo(id="claude-3-haiku-20240307", name="Claude 3 Haiku", provider=ModelProvider.ANTHROPIC, context_length=200000),
    ],
    ModelProvider.DEEPSEEK: [
        ModelInfo(id="deepseek-chat", name="DeepSeek Chat", provider=ModelProvider.DEEPSEEK, context_length=64000),
        ModelInfo(id="deepseek-coder", name="DeepSeek Coder", provider=ModelProvider.DEEPSEEK, context_length=64000),
        ModelInfo(id="deepseek-reasoner", name="DeepSeek Reasoner", provider=ModelProvider.DEEPSEEK, context_length=64000),
    ],
    ModelProvider.ZHIPU: [
        ModelInfo(id="glm-4-plus", name="GLM-4 Plus", provider=ModelProvider.ZHIPU, context_length=128000),
        ModelInfo(id="glm-4", name="GLM-4", provider=ModelProvider.ZHIPU, context_length=128000),
        ModelInfo(id="glm-4-flash", name="GLM-4 Flash", provider=ModelProvider.ZHIPU, context_length=128000),
    ],
    ModelProvider.MOONSHOT: [
        ModelInfo(id="moonshot-v1-8k", name="Moonshot 8K", provider=ModelProvider.MOONSHOT, context_length=8000),
        ModelInfo(id="moonshot-v1-32k", name="Moonshot 32K", provider=ModelProvider.MOONSHOT, context_length=32000),
        ModelInfo(id="moonshot-v1-128k", name="Moonshot 128K", provider=ModelProvider.MOONSHOT, context_length=128000),
    ],
    ModelProvider.QWEN: [
        ModelInfo(id="qwen-max", name="通义千问 Max", provider=ModelProvider.QWEN, context_length=32000),
        ModelInfo(id="qwen-plus", name="通义千问 Plus", provider=ModelProvider.QWEN, context_length=32000),
        ModelInfo(id="qwen-turbo", name="通义千问 Turbo", provider=ModelProvider.QWEN, context_length=8000),
    ],
    ModelProvider.DOUBAO: [
        ModelInfo(id="doubao-pro-32k", name="豆包 Pro 32K", provider=ModelProvider.DOUBAO, context_length=32000),
        ModelInfo(id="doubao-lite-32k", name="豆包 Lite 32K", provider=ModelProvider.DOUBAO, context_length=32000),
    ],
}

# 提供商默认 Base URL
PROVIDER_BASE_URLS: Dict[ModelProvider, str] = {
    ModelProvider.OPENAI: "https://api.openai.com/v1",
    ModelProvider.ANTHROPIC: "https://api.anthropic.com/v1",
    ModelProvider.DEEPSEEK: "https://api.deepseek.com/v1",
    ModelProvider.ZHIPU: "https://open.bigmodel.cn/api/paas/v4",
    ModelProvider.MOONSHOT: "https://api.moonshot.cn/v1",
    ModelProvider.QWEN: "https://dashscope.aliyuncs.com/compatible-mode/v1",
    ModelProvider.DOUBAO: "https://ark.cn-beijing.volces.com/api/v3",
}


class ModelConfigService:
    """模型配置服务
    
    功能：
    1. 模型配置 CRUD
    2. 提供商和模型列表
    3. 参数预设管理
    4. 模型测试
    5. 使用统计
    """
    
    def __init__(self, db: Session):
        self.db = db
        self.settings = get_settings()
    
    # ==================== 模型列表 ====================
    
    def get_providers(self) -> List[Dict[str, Any]]:
        """获取所有支持的模型提供商"""
        return [
            {
                "id": provider.value,
                "name": self._get_provider_display_name(provider),
                "base_url": PROVIDER_BASE_URLS.get(provider, ""),
                "model_count": len(BUILTIN_MODELS.get(provider, []))
            }
            for provider in ModelProvider
        ]
    
    def _get_provider_display_name(self, provider: ModelProvider) -> str:
        """获取提供商显示名称"""
        names = {
            ModelProvider.OPENAI: "OpenAI",
            ModelProvider.ANTHROPIC: "Anthropic (Claude)",
            ModelProvider.DEEPSEEK: "DeepSeek (深度求索)",
            ModelProvider.DOUBAO: "豆包 (字节跳动)",
            ModelProvider.ZHIPU: "智谱 AI (GLM)",
            ModelProvider.MOONSHOT: "Moonshot (月之暗面)",
            ModelProvider.BAIDU: "文心一言 (百度)",
            ModelProvider.QWEN: "通义千问 (阿里)",
            ModelProvider.OLLAMA: "Ollama (本地)",
            ModelProvider.CUSTOM: "自定义"
        }
        return names.get(provider, provider.value)
    
    def get_models_by_provider(self, provider: ModelProvider) -> List[ModelInfo]:
        """获取指定提供商的模型列表"""
        return BUILTIN_MODELS.get(provider, [])
    
    def get_all_models(self) -> Dict[str, List[ModelInfo]]:
        """获取所有模型（按提供商分组）"""
        return {
            provider.value: models
            for provider, models in BUILTIN_MODELS.items()
        }
    
    # ==================== 参数预设 ====================
    
    def get_parameter_presets(self) -> List[ParameterPreset]:
        """获取所有参数预设"""
        return list(PARAMETER_PRESETS.values())
    
    def get_preset_by_mode(self, mode: ParameterMode) -> ParameterPreset:
        """获取指定模式的参数预设"""
        return PARAMETER_PRESETS.get(mode, PARAMETER_PRESETS[ParameterMode.BALANCED])
    
    def get_recommended_preset(self, scenario: UsageScenario) -> ParameterPreset:
        """根据使用场景推荐参数预设"""
        scenario_presets = {
            UsageScenario.CHAT: ParameterMode.BALANCED,
            UsageScenario.COMPLETION: ParameterMode.BALANCED,
            UsageScenario.EMBEDDING: ParameterMode.PRECISE,
            UsageScenario.CODE: ParameterMode.PRECISE,
            UsageScenario.ANALYSIS: ParameterMode.PRECISE,
            UsageScenario.CREATIVE_WRITING: ParameterMode.CREATIVE
        }
        
        mode = scenario_presets.get(scenario, ParameterMode.BALANCED)
        return PARAMETER_PRESETS[mode]
    
    # ==================== 配置 CRUD ====================
    
    def create_config(self, config_data: ModelConfigCreate) -> LLMConfig:
        """创建模型配置"""
        # 应用参数预设
        if config_data.parameter_mode != ParameterMode.CUSTOM:
            preset = self.get_preset_by_mode(config_data.parameter_mode)
            config_data.temperature = preset.temperature
            config_data.top_p = preset.top_p
            config_data.frequency_penalty = preset.frequency_penalty
            config_data.presence_penalty = preset.presence_penalty
        
        # 设置默认 base_url
        if not config_data.base_url:
            config_data.base_url = PROVIDER_BASE_URLS.get(config_data.provider, "")
        
        config = LLMConfig(
            name=config_data.name,
            provider=config_data.provider.value,
            model_name=config_data.model_name,
            api_key=config_data.api_key,
            base_url=config_data.base_url,
            description=config_data.description,
            max_tokens=config_data.max_tokens,
            temperature=config_data.temperature,
            top_p=config_data.top_p,
            frequency_penalty=config_data.frequency_penalty,
            presence_penalty=config_data.presence_penalty,
            is_default=config_data.is_default,
            extra_config=config_data.extra_config,
            is_active=True
        )
        
        # 如果设为默认，取消其他默认配置
        if config_data.is_default:
            self.db.query(LLMConfig).filter(
                LLMConfig.is_default == True
            ).update({"is_default": False})
        
        self.db.add(config)
        self.db.commit()
        self.db.refresh(config)
        
        logger.info(f"Created model config: {config.name}")
        return config
    
    def update_config(self, config_id: int, update_data: Dict[str, Any]) -> Optional[LLMConfig]:
        """更新模型配置"""
        config = self.db.query(LLMConfig).filter(LLMConfig.id == config_id).first()
        if not config:
            return None
        
        # 处理参数模式
        if "parameter_mode" in update_data:
            mode = ParameterMode(update_data.pop("parameter_mode"))
            if mode != ParameterMode.CUSTOM:
                preset = self.get_preset_by_mode(mode)
                update_data.update({
                    "temperature": preset.temperature,
                    "top_p": preset.top_p,
                    "frequency_penalty": preset.frequency_penalty,
                    "presence_penalty": preset.presence_penalty
                })
        
        for key, value in update_data.items():
            if hasattr(config, key):
                setattr(config, key, value)
        
        # 处理默认配置
        if update_data.get("is_default"):
            self.db.query(LLMConfig).filter(
                LLMConfig.id != config_id,
                LLMConfig.is_default == True
            ).update({"is_default": False})
        
        self.db.commit()
        self.db.refresh(config)
        
        return config
    
    def delete_config(self, config_id: int) -> bool:
        """删除模型配置"""
        config = self.db.query(LLMConfig).filter(LLMConfig.id == config_id).first()
        if config:
            self.db.delete(config)
            self.db.commit()
            return True
        return False
    
    def get_config(self, config_id: int) -> Optional[LLMConfig]:
        """获取单个配置"""
        return self.db.query(LLMConfig).filter(LLMConfig.id == config_id).first()
    
    def get_default_config(self) -> Optional[LLMConfig]:
        """获取默认配置"""
        return self.db.query(LLMConfig).filter(
            LLMConfig.is_default == True,
            LLMConfig.is_active == True
        ).first()
    
    def list_configs(
        self,
        provider: Optional[str] = None,
        is_active: Optional[bool] = None,
        is_embedding: Optional[bool] = None,
        search: Optional[str] = None
    ) -> List[LLMConfig]:
        """列出模型配置"""
        query = self.db.query(LLMConfig)
        
        if provider:
            query = query.filter(LLMConfig.provider == provider)
        if is_active is not None:
            query = query.filter(LLMConfig.is_active == is_active)
        if is_embedding is not None:
            query = query.filter(LLMConfig.is_embedding == is_embedding)
        if search:
            query = query.filter(
                or_(
                    LLMConfig.name.ilike(f"%{search}%"),
                    LLMConfig.model_name.ilike(f"%{search}%")
                )
            )
        
        return query.order_by(desc(LLMConfig.is_default), desc(LLMConfig.updated_at)).all()
    
    # ==================== 模型测试 ====================
    
    async def test_model(self, request: ModelTestRequest) -> Dict[str, Any]:
        """测试模型连接和响应"""
        from langchain.chat_models import init_chat_model
        from langchain_core.messages import HumanMessage
        import time
        
        # 获取配置
        if request.config_id:
            config = self.get_config(request.config_id)
            if not config:
                return {"success": False, "error": "配置不存在"}
            
            provider = config.provider
            model_name = config.model_name
            api_key = config.api_key
            base_url = config.base_url
        else:
            provider = request.provider.value if request.provider else "openai"
            model_name = request.model_name or "gpt-3.5-turbo"
            api_key = request.api_key
            base_url = request.base_url
        
        if not api_key:
            return {"success": False, "error": "API Key 不能为空"}
        
        try:
            start_time = time.time()
            
            # 创建模型实例
            model = init_chat_model(
                model=model_name,
                model_provider=provider,
                api_key=api_key,
                base_url=base_url,
                temperature=0.7,
                max_tokens=100
            )
            
            # 发送测试请求
            response = await model.ainvoke([HumanMessage(content=request.test_prompt)])
            
            latency = (time.time() - start_time) * 1000
            
            return {
                "success": True,
                "response": response.content,
                "latency_ms": round(latency, 2),
                "model": model_name,
                "provider": provider
            }
            
        except Exception as e:
            logger.error(f"Model test failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "model": model_name,
                "provider": provider
            }
    
    # ==================== 使用统计 ====================
    
    def record_usage(self, config_id: int):
        """记录模型使用"""
        config = self.get_config(config_id)
        if config:
            config.usage_count = (config.usage_count or 0) + 1
            config.last_used_at = datetime.now().isoformat()
            self.db.commit()
    
    def get_usage_statistics(self) -> Dict[str, Any]:
        """获取使用统计"""
        configs = self.db.query(LLMConfig).all()
        
        total_usage = sum(c.usage_count or 0 for c in configs)
        
        by_provider = {}
        by_model = {}
        
        for config in configs:
            provider = config.provider
            model = config.model_name
            usage = config.usage_count or 0
            
            by_provider[provider] = by_provider.get(provider, 0) + usage
            by_model[model] = by_model.get(model, 0) + usage
        
        # 获取最常用的模型
        most_used = sorted(configs, key=lambda x: x.usage_count or 0, reverse=True)[:5]
        
        return {
            "total_configs": len(configs),
            "active_configs": len([c for c in configs if c.is_active]),
            "total_usage": total_usage,
            "by_provider": by_provider,
            "by_model": by_model,
            "most_used": [
                {
                    "id": c.id,
                    "name": c.name,
                    "model": c.model_name,
                    "usage_count": c.usage_count
                }
                for c in most_used
            ]
        }
    
    # ==================== 快捷方法 ====================
    
    def get_dropdown_options(self) -> Dict[str, Any]:
        """获取下拉选择所需的所有数据"""
        configs = self.list_configs(is_active=True)
        
        return {
            "providers": self.get_providers(),
            "models": self.get_all_models(),
            "parameter_presets": [p.dict() for p in self.get_parameter_presets()],
            "saved_configs": [
                {
                    "id": c.id,
                    "name": c.name,
                    "provider": c.provider,
                    "model": c.model_name,
                    "is_default": c.is_default
                }
                for c in configs
            ],
            "default_config_id": next((c.id for c in configs if c.is_default), None)
        }


def get_model_config_service(db: Session) -> ModelConfigService:
    """获取模型配置服务实例"""
    return ModelConfigService(db)
