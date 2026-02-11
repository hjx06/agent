"""统一的 Agent 平台接口，聚合插件、工作流、RAG 与评测操作的轻量路由。"""

from fastapi import APIRouter, Depends, HTTPException, status
from typing import List, Dict, Any
from sqlalchemy.orm import Session

from ...db.database import get_db
from ...services.plugin_service import PluginService
from ...services.workflow_engine import WorkflowEngine
from ...services.knowledge_chat import KnowledgeChatService
from ...services.evaluation_service import EvaluationService
from ...services.auth import AuthService

router = APIRouter()


@router.post('/plugins/discover', response_model=List[Dict[str, Any]])
async def discover_mcp_plugins(url: str, db: Session = Depends(get_db), current_user = Depends(AuthService.get_current_user)):
    """从远端 MCP 服务自动发现工具定义（示例接口）。"""
    service = PluginService(db)
    result = await service.discover_mcp_services(url)
    return result


@router.get('/plugins', response_model=List[Dict[str, Any]])
def list_plugins(plugin_type: str = None, db: Session = Depends(get_db), current_user = Depends(AuthService.get_current_user)):
    svc = PluginService(db)
    plugins = svc.list_plugins(plugin_type)
    # 简化响应
    return [p.as_dict() if hasattr(p, 'as_dict') else dict(id=p.id, name=getattr(p, 'name', ''), description=getattr(p, 'description', '')) for p in plugins]


@router.post('/workflows/{workflow_id}/execute')
async def execute_workflow(workflow_id: int, input_data: Dict[str, Any] = None, db: Session = Depends(get_db), current_user = Depends(AuthService.get_current_user)):
    """触发工作流执行（会在后台创建执行记录并返回执行结果）。"""
    wf_engine = WorkflowEngine(db)
    from ...models.workflow import Workflow
    workflow = db.query(Workflow).filter(Workflow.id == workflow_id).first()
    if not workflow:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='workflow not found')
    resp = await wf_engine.execute_workflow(workflow, input_data or {}, user_id=current_user.id, db=db)
    return resp


@router.post('/rag/{kb_id}/search')
async def rag_search(kb_id: int, query: str, k: int = 5, db: Session = Depends(get_db), current_user = Depends(AuthService.get_current_user)):
    """对指定知识库执行相似度检索（RAG Hit Test）。"""
    chat_service = KnowledgeChatService(db)
    results = await chat_service.similarity_hit_test(kb_id, query, k)
    return results


@router.post('/eval/{agent_id}/run')
async def run_evaluation(agent_id: int, dataset: List[Dict[str, str]], db: Session = Depends(get_db), current_user = Depends(AuthService.get_current_user)):
    """对指定 Agent 执行批量自动化评测。dataset 为 [{"query":"...","expected":"..."}, ...]"""
    eval_service = EvaluationService(db)
    results = await eval_service.run_batch_evaluation(agent_id, dataset)
    return results


