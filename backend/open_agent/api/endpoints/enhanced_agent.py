"""Enhanced Agent Platform API Endpoints.

整合所有新功能的 API 端点：
1. 应用指令配置与智能优化
2. 第三方插件注册管理
3. 开场白与推荐问题配置
4. 应用预览和调试功能
5. 应用列表管理操作
6. 原生RAG知识库能力
7. 模型灵活配置
8. 多版本管理与回溯
"""

import json
from fastapi import APIRouter, Depends, HTTPException, status, Query, Body
from fastapi.responses import StreamingResponse
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field

from ...db.database import get_db
from ...services.auth import AuthService
from ...models.user import User
from ...utils.logger import get_logger

logger = get_logger("enhanced_agent_api")

router = APIRouter(prefix="/v2/agents", tags=["enhanced-agents"])


# ==================== Request/Response Models ====================

class InstructionOptimizeRequest(BaseModel):
    """指令优化请求"""
    instruction: str
    context: Optional[str] = None
    tone: str = "professional"


class PluginRegisterRequest(BaseModel):
    """插件注册请求"""
    name: str
    plugin_type: str = "mcp"
    config: Dict[str, Any] = Field(default_factory=dict)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ConversationStarterRequest(BaseModel):
    """开场白配置请求"""
    opening_message: Optional[str] = None
    suggested_questions: List[str] = Field(default_factory=list)
    scene_tags: List[str] = Field(default_factory=list)
    auto_generate: bool = False


class GenerateStarterRequest(BaseModel):
    """生成开场白请求"""
    system_prompt: Optional[str] = None
    description: Optional[str] = None


class DebugRequest(BaseModel):
    """调试请求"""
    query: str
    debug_level: str = "normal"
    include_state_snapshots: bool = True


class CreateVersionRequest(BaseModel):
    """创建版本请求"""
    version_label: Optional[str] = None
    description: Optional[str] = None
    changes: Dict[str, Any] = Field(default_factory=dict)


class RollbackRequest(BaseModel):
    """回滚请求"""
    target_version: int
    create_backup: bool = True
    reason: Optional[str] = None


class RAGQueryRequest(BaseModel):
    """RAG 查询请求"""
    query: str
    top_k: int = 5
    score_threshold: float = 0.5


class ModelTestRequest(BaseModel):
    """模型测试请求"""
    model_config_id: int
    test_prompt: str = "你好，请介绍一下你自己。"


# ==================== 1. 应用指令配置与智能优化 ====================

@router.post("/{agent_id}/instructions/optimize")
async def optimize_instruction(
    agent_id: int,
    request: InstructionOptimizeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """优化 Agent 指令，使用 LangGraph 多阶段处理"""
    from ...services.instruction_optimizer import get_instruction_optimizer
    
    optimizer = get_instruction_optimizer(db, agent_id)
    result = await optimizer.optimize(
        original_instruction=request.instruction,
        user_context=request.context or ""
    )
    return result


@router.post("/{agent_id}/instructions/analyze")
async def analyze_instruction(
    agent_id: int,
    instruction: str = Body(..., embed=True),
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """分析指令质量和改进建议"""
    from ...services.instruction_optimizer import get_instruction_optimizer
    
    optimizer = get_instruction_optimizer(db, agent_id)
    analysis = await optimizer.analyze_instruction(instruction)
    return analysis


# ==================== 2. 第三方插件注册管理 ====================

@router.post("/plugins/register")
async def register_plugin(
    request: PluginRegisterRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """注册新插件"""
    from ...services.plugin_registry import get_plugin_registry, PluginRegistration, PluginType, PluginConfig
    
    registry = get_plugin_registry(db)
    
    # 构造注册信息对象，转换请求数据
    registration = PluginRegistration(
        name=request.name.lower().replace(" ", "_"),
        display_name=request.name,
        description=request.metadata.get("description", ""),
        plugin_type=PluginType(request.plugin_type) if request.plugin_type else PluginType.MCP,
        config=PluginConfig(**request.config),
        is_active=True
    )
    
    plugin = registry.register_plugin(registration)
    return plugin


@router.get("/plugins")
async def list_plugins(
    category: Optional[str] = None,
    enabled_only: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """获取插件列表"""
    from ...services.plugin_registry import get_plugin_registry
    
    registry = get_plugin_registry(db)
    plugins = registry.list_plugins(category=category, enabled_only=enabled_only)
    return plugins


@router.post("/plugins/{plugin_id}/discover")
async def discover_plugin_tools(
    plugin_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """发现插件提供的工具"""
    from ...services.plugin_registry import get_plugin_registry
    
    registry = get_plugin_registry(db)
    tools = await registry.discover_tools(plugin_id)
    return {"plugin_id": plugin_id, "tools": tools}


@router.post("/plugins/smart-select")
async def smart_select_plugins(
    query: str = Body(..., embed=True),
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """智能选择并执行插件"""
    from ...services.plugin_registry import get_plugin_registry
    
    registry = get_plugin_registry(db)
    result = await registry.smart_select_and_execute(query)
    return result


# ==================== 3. 开场白与推荐问题配置 ====================

@router.get("/{agent_id}/conversation-starter")
async def get_conversation_starter(
    agent_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """获取 Agent 的开场白配置"""
    from ...services.conversation_starter import get_conversation_starter_service
    
    service = get_conversation_starter_service(db, agent_id)
    return service.get_starter_config()


@router.put("/{agent_id}/conversation-starter")
async def update_conversation_starter(
    agent_id: int,
    request: ConversationStarterRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """更新 Agent 的开场白配置"""
    from ...services.conversation_starter import get_conversation_starter_service
    
    service = get_conversation_starter_service(db, agent_id)
    
    if request.auto_generate:
        # 使用 LangGraph 自动生成
        result = await service.generate_starter()
    else:
        result = service.update_starter(
            opening_message=request.opening_message,
            suggested_questions=request.suggested_questions,
            scene_tags=request.scene_tags
        )
    
    return result


@router.post("/{agent_id}/conversation-starter/generate")
async def generate_conversation_starter(
    agent_id: int,
    request: GenerateStarterRequest = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """自动生成开场白和推荐问题"""
    from ...services.conversation_starter import get_conversation_starter_service
    
    service = get_conversation_starter_service(db, agent_id if agent_id > 0 else None)
    
    # 如果 agent_id 为 0 或请求体中有系统指令，使用自定义生成
    if agent_id == 0 or (request and request.system_prompt):
        system_prompt = request.system_prompt if request else None
        description = request.description if request else None
        result = await service.generate_starter_from_prompt(
            system_prompt=system_prompt or "默认智能体",
            description=description
        )
    else:
        result = await service.generate_starter()
    
    return result


# ==================== 4. 应用预览和调试功能 ====================

@router.post("/{agent_id}/debug")
async def debug_agent(
    agent_id: int,
    request: DebugRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """调试 Agent，返回详细执行信息"""
    from ...services.agent_debugger import get_agent_debugger
    
    debugger = get_agent_debugger(db)
    result = await debugger.debug_query(
        agent_config_id=agent_id,
        query=request.query,
        debug_level=request.debug_level,
        include_state_snapshots=request.include_state_snapshots
    )
    return result


@router.post("/{agent_id}/preview")
async def preview_agent(
    agent_id: int,
    query: str = Body(..., embed=True),
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """预览 Agent 响应（流式）"""
    from ...services.agent_debugger import get_agent_debugger
    
    debugger = get_agent_debugger(db)
    
    async def generate():
        async for chunk in debugger.preview_agent(agent_id, query):
            yield f"data: {json.dumps(chunk, ensure_ascii=False)}\n\n"
    
    return StreamingResponse(generate(), media_type="text/event-stream")


@router.post("/{agent_id}/diagnose")
async def diagnose_agent(
    agent_id: int,
    error_message: str = Body(..., embed=True),
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """诊断 Agent 问题"""
    from ...services.agent_debugger import get_agent_debugger
    
    debugger = get_agent_debugger(db)
    diagnosis = await debugger.diagnose_issue(agent_id, error_message)
    return diagnosis


# ==================== 5. 应用列表管理操作 ====================

@router.post("/")
async def create_agent(
    agent_data: Dict[str, Any],
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """创建新 Agent"""
    from ...services.agent_manager import get_agent_manager
    manager = get_agent_manager(db)
    agent = manager.create_agent(agent_data)
    return agent.to_dict()


@router.put("/{agent_id}")
async def update_agent(
    agent_id: int,
    agent_data: Dict[str, Any],
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """更新现有 Agent"""
    from ...services.agent_manager import get_agent_manager
    manager = get_agent_manager(db)
    agent = manager.update_agent(agent_id, agent_data)
    return agent.to_dict()


@router.get("/")
async def list_agents(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: Optional[str] = None,
    status: Optional[str] = None,
    sort_by: str = "updated_at",
    sort_order: str = "desc",
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """获取 Agent 列表（分页、搜索、筛选）"""
    from ...services.agent_manager import get_agent_manager, AgentFilter, PaginationParams, SortField, SortOrder
    
    manager = get_agent_manager(db)
    
    # 构造筛选参数
    filter_params = AgentFilter(
        search=search,
        status=status if status and status != "all" else None
    )
    
    # 构造分页参数
    pagination = PaginationParams(
        page=page,
        page_size=page_size,
        sort_by=SortField(sort_by) if sort_by in [s.value for s in SortField] else SortField.UPDATED_AT,
        sort_order=SortOrder(sort_order) if sort_order in [s.value for s in SortOrder] else SortOrder.DESC
    )
    
    result = manager.list_agents(
        filter_params=filter_params,
        pagination=pagination
    )
    return result


@router.post("/{agent_id}/duplicate")
async def duplicate_agent(
    agent_id: int,
    new_name: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """复制 Agent"""
    from ...services.agent_manager import get_agent_manager
    
    manager = get_agent_manager(db)
    new_agent = manager.duplicate_agent(agent_id, new_name)
    return new_agent.to_dict()


@router.delete("/batch")
async def batch_delete_agents(
    agent_ids: List[int] = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """批量删除 Agent"""
    from ...services.agent_manager import get_agent_manager
    
    manager = get_agent_manager(db)
    result = manager.batch_delete(agent_ids)
    return result


@router.get("/dashboard")
async def get_dashboard_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """获取仪表盘统计数据"""
    from ...services.agent_manager import get_agent_manager
    
    manager = get_agent_manager(db)
    stats = manager.get_dashboard_stats()
    return stats


# ==================== 6. 原生RAG知识库能力 ====================

@router.post("/{agent_id}/knowledge/upload")
async def upload_document(
    agent_id: int,
    file_path: str = Body(...),
    chunk_strategy: str = Body("recursive"),
    chunk_size: int = Body(1000),
    chunk_overlap: int = Body(200),
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """上传文档到知识库"""
    from ...services.enhanced_rag_service import get_enhanced_rag_service
    
    # Find agent and its associated knowledge base
    from ...services.agent_manager import get_agent_manager
    from ...services.document import DocumentService
    from ...models.knowledge_base import Document as DocModel

    manager = get_agent_manager(db)
    agent = manager.get_agent(agent_id)
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    kb_ids = agent.knowledge_base_ids or []
    if not kb_ids:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="该智能体未关联知识库")

    kb_id = kb_ids[0]

    # If frontend provides a server-side file path, create a Document record for it
    try:
        file_size = 0
        import os
        if os.path.exists(file_path):
            file_size = os.path.getsize(file_path)
    except Exception:
        file_size = 0

    document = DocModel(
        knowledge_base_id=kb_id,
        filename=os.path.basename(file_path),
        original_filename=os.path.basename(file_path),
        file_path=file_path,
        file_size=file_size,
        file_type=os.path.splitext(file_path)[1].lower(),
        mime_type=None,
        is_processed=False
    )
    # Set audit fields via constructor side-effect
    db.add(document)
    db.commit()
    db.refresh(document)

    rag_service = get_enhanced_rag_service(db, agent_id)
    result = await rag_service.parse_document(
        file_path=file_path,
        knowledge_base_id=kb_id,
        document_id=document.id,
        chunk_strategy=chunk_strategy,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap
    )
    return result


@router.post("/{agent_id}/knowledge/hit-test")
async def knowledge_hit_test(
    agent_id: int,
    request: RAGQueryRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """知识库命中测试"""
    from ...services.enhanced_rag_service import get_enhanced_rag_service
    from ...services.agent_manager import get_agent_manager
    from ...models.agent_config import AgentConfig
    
    manager = get_agent_manager(db)
    agent: AgentConfig = manager.get_agent(agent_id)
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    kb_ids = agent.knowledge_base_ids or []
    if not kb_ids:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="该智能体未关联知识库")

    rag_service = get_enhanced_rag_service(db, agent_id)
    results = await rag_service.hit_test(
        knowledge_base_id=kb_ids[0],
        query=request.query,
        top_k=request.top_k,
        threshold=request.score_threshold
    )
    return results


@router.post("/{agent_id}/knowledge/query")
async def query_knowledge_base(
    agent_id: int,
    request: RAGQueryRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """查询知识库并生成回答"""
    from ...services.enhanced_rag_service import get_enhanced_rag_service
    from ...services.agent_manager import get_agent_manager
    from ...models.agent_config import AgentConfig
    
    manager = get_agent_manager(db)
    agent: AgentConfig = manager.get_agent(agent_id)
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    kb_ids = agent.knowledge_base_ids or []
    if not kb_ids:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="该智能体未关联知识库")

    rag_service = get_enhanced_rag_service(db, agent_id)
    result = await rag_service.rag_query(
        knowledge_base_id=kb_ids[0],
        query=request.query,
    )
    return result


@router.post("/{agent_id}/knowledge/query/stream")
async def query_knowledge_base_stream(
    agent_id: int,
    request: RAGQueryRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """流式查询知识库"""
    from ...services.enhanced_rag_service import get_enhanced_rag_service
    from ...services.agent_manager import get_agent_manager
    from ...models.agent_config import AgentConfig
    
    manager = get_agent_manager(db)
    agent: AgentConfig = manager.get_agent(agent_id)
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    kb_ids = agent.knowledge_base_ids or []
    if not kb_ids:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="该智能体未关联知识库")

    rag_service = get_enhanced_rag_service(db, agent_id)
    
    async def generate():
        async for chunk in rag_service.rag_query_stream(
            knowledge_base_id=kb_ids[0],
            query=request.query,
        ):
            yield f"data: {chunk}\n\n"
    
    return StreamingResponse(generate(), media_type="text/event-stream")


# ==================== 7. 模型灵活配置 ====================

@router.get("/models/providers")
async def list_model_providers(
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """获取支持的模型提供商列表"""
    from ...services.model_config_service import get_model_config_service
    
    service = get_model_config_service(db)
    return service.get_providers()


@router.get("/models")
async def list_models(
    provider: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """获取可用模型列表"""
    from ...services.model_config_service import get_model_config_service, ModelProvider
    
    service = get_model_config_service(db)
    if provider:
        try:
            p_enum = ModelProvider(provider)
            return service.get_models_by_provider(p_enum)
        except ValueError:
            return []
    return service.get_all_models()


@router.get("/models/presets")
async def get_parameter_presets(
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """获取参数预设模式"""
    from ...services.model_config_service import get_model_config_service
    
    service = get_model_config_service(db)
    return service.get_parameter_presets()


@router.post("/models/test")
async def test_model(
    request: ModelTestRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """测试模型配置"""
    from ...services.model_config_service import get_model_config_service
    
    service = get_model_config_service(db)
    result = await service.test_model(
        config_id=request.model_config_id,
        test_prompt=request.test_prompt
    )
    return result


@router.get("/models/{config_id}/usage")
async def get_model_usage(
    config_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """获取模型使用统计"""
    from ...services.model_config_service import get_model_config_service
    
    service = get_model_config_service(db)
    return service.get_usage_statistics(config_id)


# ==================== 8. 多版本管理与回溯 ====================

@router.get("/{agent_id}/versions")
async def list_versions(
    agent_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """获取 Agent 的所有版本"""
    from ...services.version_manager import get_version_manager
    
    manager = get_version_manager(db)
    versions = manager.get_versions(agent_id)
    return [v.dict() for v in versions]


@router.post("/{agent_id}/versions")
async def create_version(
    agent_id: int,
    request: CreateVersionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """创建新版本"""
    from ...services.version_manager import get_version_manager, CreateVersionRequest as VMRequest
    
    manager = get_version_manager(db)
    vm_request = VMRequest(
        version_label=request.version_label,
        description=request.description,
        changes=request.changes
    )
    new_version = manager.create_version(agent_id, vm_request)
    return new_version.to_dict()


@router.post("/{agent_id}/versions/{version_id}/switch")
async def switch_version(
    agent_id: int,
    version_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """切换到指定版本"""
    from ...services.version_manager import get_version_manager
    
    manager = get_version_manager(db)
    switched = manager.switch_version(agent_id, version_id)
    return switched.to_dict()


@router.post("/{agent_id}/versions/rollback")
async def rollback_version(
    agent_id: int,
    request: RollbackRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """回滚到指定版本"""
    from ...services.version_manager import get_version_manager, RollbackRequest as VMRollback
    
    manager = get_version_manager(db)
    vm_request = VMRollback(
        target_version=request.target_version,
        create_backup=request.create_backup,
        reason=request.reason
    )
    rolled_back = manager.rollback(agent_id, vm_request)
    return rolled_back.to_dict()


@router.get("/{agent_id}/versions/compare")
async def compare_versions(
    agent_id: int,
    version_a: int = Query(...),
    version_b: int = Query(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """比较两个版本的差异"""
    from ...services.version_manager import get_version_manager
    
    manager = get_version_manager(db)
    
    # 根据版本号获取版本ID
    versions = manager.get_versions(agent_id)
    version_a_id = next((v.id for v in versions if v.version == version_a), None)
    version_b_id = next((v.id for v in versions if v.version == version_b), None)
    
    if not version_a_id or not version_b_id:
        raise HTTPException(status_code=404, detail="Version not found")
    
    diff = manager.get_version_diff_summary(version_a_id, version_b_id)
    return diff


@router.post("/{agent_id}/versions/{version_id}/publish")
async def publish_version(
    agent_id: int,
    version_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """发布指定版本"""
    from ...services.version_manager import get_version_manager
    
    manager = get_version_manager(db)
    published = manager.publish_version(version_id)
    return published.to_dict()


@router.post("/{agent_id}/versions/snapshot")
async def create_snapshot(
    agent_id: int,
    label: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """创建配置快照"""
    from ...services.version_manager import get_version_manager
    
    manager = get_version_manager(db)
    snapshot = manager.create_snapshot(agent_id, label)
    return snapshot


@router.get("/{agent_id}/versions/stats")
async def get_version_stats(
    agent_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """获取版本统计信息"""
    from ...services.version_manager import get_version_manager
    
    manager = get_version_manager(db)
    stats = manager.get_version_statistics(agent_id)
    return stats


