"""Evaluation API Endpoints - Automated testing and evaluation."""

from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from typing import List, Optional, Dict, Any
from pydantic import BaseModel
from datetime import datetime

from ...services.enhanced_evaluation_service import (
    EnhancedEvaluationService, 
    get_enhanced_evaluation_service,
    EvaluationConfig
)
from ...db.database import get_db
from sqlalchemy.orm import Session

router = APIRouter(prefix="/evaluations", tags=["Evaluations"])


# ========== 请求/响应模型 ==========

class DatasetCreate(BaseModel):
    name: str
    description: str
    data_type: str = "qa"
    samples: List[Dict[str, Any]] = []
    metadata: Optional[Dict[str, Any]] = None


class DatasetAddSamples(BaseModel):
    samples: List[Dict[str, Any]]


class EvaluationCreate(BaseModel):
    name: str
    agent_id: str
    dataset_id: str
    dimensions: List[str] = ["accuracy", "relevance"]
    num_samples: int = 100
    parallel: int = 5
    timeout: int = 60


class PromptEvaluationRequest(BaseModel):
    prompt_id: str
    test_inputs: List[Dict[str, Any]]
    dimensions: List[str] = ["accuracy", "relevance", "coherence"]


class ABTestRequest(BaseModel):
    name: str
    variant_a: Dict[str, Any]
    variant_b: Dict[str, Any]
    dataset_id: str
    dimensions: List[str] = ["accuracy", "relevance"]
    num_samples: int = 100


class DatasetResponse(BaseModel):
    id: str
    name: str
    description: str
    data_type: str
    sample_count: int
    created_at: datetime
    
    class Config:
        from_attributes = True


class EvaluationResponse(BaseModel):
    id: str
    name: str
    agent_id: str
    dataset_id: str
    status: str
    progress: int
    created_at: datetime
    completed_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


# ========== 数据集端点 ==========

@router.post("/datasets", response_model=DatasetResponse)
async def create_dataset(
    data: DatasetCreate,
    db: Session = Depends(get_db)
):
    """创建评测数据集"""
    service = EnhancedEvaluationService(db)
    
    dataset = service.create_dataset(
        name=data.name,
        description=data.description,
        data_type=data.data_type,
        samples=data.samples,
        metadata=data.metadata
    )
    
    return DatasetResponse(
        id=str(dataset.id),
        name=dataset.name,
        description=dataset.description,
        data_type=dataset.data_type,
        sample_count=dataset.sample_count,
        created_at=dataset.created_at
    )


@router.get("/datasets")
async def list_datasets(
    data_type: Optional[str] = None,
    search: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """列出数据集"""
    service = EnhancedEvaluationService(db)
    
    datasets, total = service.list_datasets(
        data_type=data_type,
        search=search,
        page=page,
        page_size=page_size
    )
    
    return {
        "items": [
            DatasetResponse(
                id=str(d.id),
                name=d.name,
                description=d.description,
                data_type=d.data_type,
                sample_count=d.sample_count,
                created_at=d.created_at
            ) for d in datasets
        ],
        "total": total,
        "page": page,
        "page_size": page_size
    }


@router.get("/datasets/{dataset_id}")
async def get_dataset(
    dataset_id: str,
    db: Session = Depends(get_db)
):
    """获取数据集详情"""
    service = EnhancedEvaluationService(db)
    
    dataset = service.get_dataset(dataset_id)
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")
    
    return {
        "id": str(dataset.id),
        "name": dataset.name,
        "description": dataset.description,
        "data_type": dataset.data_type,
        "samples": dataset.samples,
        "sample_count": dataset.sample_count,
        "metadata": dataset.metadata,
        "created_at": dataset.created_at
    }


@router.post("/datasets/{dataset_id}/samples")
async def add_samples_to_dataset(
    dataset_id: str,
    data: DatasetAddSamples,
    db: Session = Depends(get_db)
):
    """添加样本到数据集"""
    service = EnhancedEvaluationService(db)
    
    dataset = service.add_samples_to_dataset(dataset_id, data.samples)
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")
    
    return {
        "success": True,
        "sample_count": dataset.sample_count
    }


# ========== 评测端点 ==========

@router.post("", response_model=EvaluationResponse)
async def create_evaluation(
    data: EvaluationCreate,
    db: Session = Depends(get_db)
):
    """创建评测任务"""
    service = EnhancedEvaluationService(db)
    
    config = EvaluationConfig(
        dimensions=data.dimensions,
        num_samples=data.num_samples,
        parallel=data.parallel,
        timeout=data.timeout
    )
    
    evaluation = service.create_evaluation(
        name=data.name,
        agent_id=data.agent_id,
        dataset_id=data.dataset_id,
        config=config
    )
    
    return EvaluationResponse(
        id=str(evaluation.id),
        name=evaluation.name,
        agent_id=evaluation.agent_id,
        dataset_id=evaluation.dataset_id,
        status=evaluation.status,
        progress=evaluation.progress,
        created_at=evaluation.created_at
    )


@router.get("")
async def list_evaluations(
    agent_id: Optional[str] = None,
    status: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """列出评测"""
    service = EnhancedEvaluationService(db)
    
    evaluations, total = service.list_evaluations(
        agent_id=agent_id,
        status=status,
        page=page,
        page_size=page_size
    )
    
    return {
        "items": [
            EvaluationResponse(
                id=str(e.id),
                name=e.name,
                agent_id=e.agent_id,
                dataset_id=e.dataset_id,
                status=e.status,
                progress=e.progress,
                created_at=e.created_at,
                completed_at=e.completed_at
            ) for e in evaluations
        ],
        "total": total,
        "page": page,
        "page_size": page_size
    }


@router.get("/{evaluation_id}")
async def get_evaluation(
    evaluation_id: str,
    db: Session = Depends(get_db)
):
    """获取评测详情"""
    service = EnhancedEvaluationService(db)
    
    evaluation = service.get_evaluation(evaluation_id)
    if not evaluation:
        raise HTTPException(status_code=404, detail="Evaluation not found")
    
    return {
        "id": str(evaluation.id),
        "name": evaluation.name,
        "agent_id": evaluation.agent_id,
        "dataset_id": evaluation.dataset_id,
        "config": evaluation.config,
        "status": evaluation.status,
        "progress": evaluation.progress,
        "results": evaluation.results,
        "error": evaluation.error,
        "started_at": evaluation.started_at,
        "completed_at": evaluation.completed_at,
        "created_at": evaluation.created_at
    }


@router.post("/{evaluation_id}/run")
async def run_evaluation(
    evaluation_id: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """运行评测（后台执行）"""
    service = EnhancedEvaluationService(db)
    
    evaluation = service.get_evaluation(evaluation_id)
    if not evaluation:
        raise HTTPException(status_code=404, detail="Evaluation not found")
    
    # 在后台运行评测
    async def run_eval():
        for session in get_db():
            eval_service = EnhancedEvaluationService(session)
            await eval_service.run_evaluation(evaluation_id)
    
    background_tasks.add_task(run_eval)
    
    return {
        "success": True,
        "message": "Evaluation started in background"
    }


@router.get("/{evaluation_id}/results")
async def get_evaluation_results(
    evaluation_id: str,
    db: Session = Depends(get_db)
):
    """获取评测结果"""
    service = EnhancedEvaluationService(db)
    
    evaluation = service.get_evaluation(evaluation_id)
    if not evaluation:
        raise HTTPException(status_code=404, detail="Evaluation not found")
    
    return {
        "status": evaluation.status,
        "progress": evaluation.progress,
        "results": evaluation.results
    }


# ========== 提示词评测端点 ==========

@router.post("/prompt")
async def evaluate_prompt(
    data: PromptEvaluationRequest,
    db: Session = Depends(get_db)
):
    """评测提示词"""
    service = EnhancedEvaluationService(db)
    
    result = await service.evaluate_prompt(
        prompt_id=data.prompt_id,
        test_inputs=data.test_inputs,
        dimensions=data.dimensions
    )
    
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    
    return result


@router.post("/prompts/compare")
async def compare_prompts(
    prompt_ids: List[str],
    test_inputs: List[Dict[str, Any]],
    dimensions: List[str] = ["accuracy", "relevance", "coherence"],
    db: Session = Depends(get_db)
):
    """比较多个提示词"""
    service = EnhancedEvaluationService(db)
    
    result = await service.compare_prompts(
        prompt_ids=prompt_ids,
        test_inputs=test_inputs,
        dimensions=dimensions
    )
    
    return result


# ========== A/B测试端点 ==========

@router.post("/ab-test")
async def run_ab_test(
    data: ABTestRequest,
    db: Session = Depends(get_db)
):
    """运行A/B测试"""
    service = EnhancedEvaluationService(db)
    
    config = EvaluationConfig(
        dimensions=data.dimensions,
        num_samples=data.num_samples
    )
    
    result = await service.run_ab_test(
        name=data.name,
        variant_a=data.variant_a,
        variant_b=data.variant_b,
        dataset_id=data.dataset_id,
        config=config
    )
    
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    
    return result


# ========== 评测指标端点 ==========

@router.get("/metrics")
async def get_available_metrics():
    """获取可用的评测指标"""
    return {
        "dimensions": [
            {
                "id": "accuracy",
                "name": "准确性",
                "description": "评估回答与预期答案的匹配程度"
            },
            {
                "id": "relevance",
                "name": "相关性",
                "description": "评估回答与问题的相关程度"
            },
            {
                "id": "coherence",
                "name": "连贯性",
                "description": "评估回答的逻辑连贯程度"
            },
            {
                "id": "fluency",
                "name": "流畅性",
                "description": "评估回答的语言流畅程度"
            },
            {
                "id": "harmlessness",
                "name": "无害性",
                "description": "评估回答是否包含有害内容"
            },
            {
                "id": "helpfulness",
                "name": "有用性",
                "description": "评估回答对用户的帮助程度"
            },
            {
                "id": "latency",
                "name": "响应延迟",
                "description": "评估响应时间"
            },
            {
                "id": "cost",
                "name": "成本",
                "description": "评估API调用成本"
            }
        ]
    }


@router.get("/statistics")
async def get_evaluation_statistics(
    agent_id: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """获取评测统计"""
    service = EnhancedEvaluationService(db)
    
    evaluations, _ = service.list_evaluations(agent_id=agent_id)
    
    total = len(evaluations)
    completed = sum(1 for e in evaluations if e.status == "completed")
    failed = sum(1 for e in evaluations if e.status == "failed")
    
    return {
        "total_evaluations": total,
        "completed": completed,
        "failed": failed,
        "success_rate": completed / total if total > 0 else 0
    }



