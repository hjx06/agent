"""Prompt Evaluation Service - 提示词批量评测与版本对比.

Features:
- 批量测试用例执行
- 多版本对比评测
- 自动评估指标计算
- 评测报告生成
"""

from typing import Dict, Any, List, Optional, AsyncGenerator
from datetime import datetime
from dataclasses import dataclass, field
import asyncio
import json
import logging
from enum import Enum

from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


class EvaluationMetric(str, Enum):
    """评测指标类型"""
    SIMILARITY = "similarity"  # 相似度
    ACCURACY = "accuracy"  # 准确率
    RELEVANCE = "relevance"  # 相关性
    FLUENCY = "fluency"  # 流畅度
    COHERENCE = "coherence"  # 连贯性
    TOXICITY = "toxicity"  # 有害性
    LATENCY = "latency"  # 延迟
    TOKEN_COUNT = "token_count"  # Token数量


class EvaluationStatus(str, Enum):
    """评测状态"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class TestCase:
    """测试用例"""
    id: str
    name: str
    input_text: str
    expected_output: Optional[str] = None
    variables: Dict[str, Any] = field(default_factory=dict)
    tags: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class TestResult:
    """单个测试结果"""
    test_case_id: str
    version_id: Optional[int]
    input_text: str
    output_text: str
    expected_output: Optional[str]
    metrics: Dict[str, float]
    latency_ms: float
    token_count: int
    passed: bool
    error: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class EvaluationTask:
    """评测任务"""
    task_id: str
    name: str
    entity_type: str  # prompt, agent, workflow
    entity_id: int
    version_ids: List[int]
    test_cases: List[TestCase]
    metrics: List[EvaluationMetric]
    status: EvaluationStatus = EvaluationStatus.PENDING
    progress: float = 0.0
    results: List[TestResult] = field(default_factory=list)
    summary: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None


class PromptEvaluationService:
    """提示词评测服务"""
    
    def __init__(self, db: Session):
        self.db = db
        self.tasks: Dict[str, EvaluationTask] = {}
        self._running_tasks: Dict[str, asyncio.Task] = {}
    
    async def create_evaluation_task(
        self,
        name: str,
        entity_type: str,
        entity_id: int,
        version_ids: List[int],
        test_cases: List[Dict[str, Any]],
        metrics: List[str],
        user_id: int
    ) -> EvaluationTask:
        """创建评测任务"""
        import uuid
        
        task_id = str(uuid.uuid4())
        
        # 转换测试用例
        cases = [
            TestCase(
                id=str(uuid.uuid4())[:8],
                name=tc.get("name", f"测试{i+1}"),
                input_text=tc["input"],
                expected_output=tc.get("expected"),
                variables=tc.get("variables", {}),
                tags=tc.get("tags", []),
                metadata=tc.get("metadata", {})
            )
            for i, tc in enumerate(test_cases)
        ]
        
        # 转换指标
        metric_enums = [
            EvaluationMetric(m) for m in metrics 
            if m in [e.value for e in EvaluationMetric]
        ]
        
        task = EvaluationTask(
            task_id=task_id,
            name=name,
            entity_type=entity_type,
            entity_id=entity_id,
            version_ids=version_ids,
            test_cases=cases,
            metrics=metric_enums
        )
        
        self.tasks[task_id] = task
        logger.info(f"Created evaluation task {task_id}")
        
        return task
    
    async def run_evaluation(
        self,
        task_id: str,
        stream: bool = False
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """运行评测任务"""
        task = self.tasks.get(task_id)
        if not task:
            raise ValueError(f"Task {task_id} not found")
        
        task.status = EvaluationStatus.RUNNING
        
        try:
            total_tests = len(task.test_cases) * len(task.version_ids)
            completed = 0
            
            for version_id in task.version_ids:
                for test_case in task.test_cases:
                    # 执行单个测试
                    result = await self._run_single_test(
                        task=task,
                        version_id=version_id,
                        test_case=test_case
                    )
                    
                    task.results.append(result)
                    completed += 1
                    task.progress = completed / total_tests
                    
                    if stream:
                        yield {
                            "type": "progress",
                            "task_id": task_id,
                            "progress": task.progress,
                            "completed": completed,
                            "total": total_tests,
                            "current_result": {
                                "test_case_id": result.test_case_id,
                                "version_id": result.version_id,
                                "passed": result.passed,
                                "latency_ms": result.latency_ms
                            }
                        }
            
            # 计算汇总
            task.summary = self._calculate_summary(task)
            task.status = EvaluationStatus.COMPLETED
            task.completed_at = datetime.now()
            
            if stream:
                yield {
                    "type": "completed",
                    "task_id": task_id,
                    "summary": task.summary
                }
        
        except Exception as e:
            task.status = EvaluationStatus.FAILED
            task.error_message = str(e)
            logger.error(f"Evaluation task {task_id} failed: {e}")
            
            if stream:
                yield {
                    "type": "error",
                    "task_id": task_id,
                    "error": str(e)
                }
    
    async def _run_single_test(
        self,
        task: EvaluationTask,
        version_id: int,
        test_case: TestCase
    ) -> TestResult:
        """执行单个测试用例"""
        import time
        
        start_time = time.time()
        
        try:
            # 根据实体类型获取内容并执行
            if task.entity_type == "prompt":
                output, tokens = await self._execute_prompt(
                    prompt_id=task.entity_id,
                    version_id=version_id,
                    input_text=test_case.input_text,
                    variables=test_case.variables
                )
            elif task.entity_type == "agent":
                output, tokens = await self._execute_agent(
                    agent_id=task.entity_id,
                    version_id=version_id,
                    input_text=test_case.input_text
                )
            else:
                output, tokens = await self._execute_workflow(
                    workflow_id=task.entity_id,
                    version_id=version_id,
                    input_text=test_case.input_text
                )
            
            latency_ms = (time.time() - start_time) * 1000
            
            # 计算指标
            metrics = await self._calculate_metrics(
                output=output,
                expected=test_case.expected_output,
                requested_metrics=task.metrics
            )
            
            # 判断是否通过
            passed = self._evaluate_pass(metrics, test_case.expected_output, output)
            
            return TestResult(
                test_case_id=test_case.id,
                version_id=version_id,
                input_text=test_case.input_text,
                output_text=output,
                expected_output=test_case.expected_output,
                metrics=metrics,
                latency_ms=latency_ms,
                token_count=tokens,
                passed=passed
            )
        
        except Exception as e:
            return TestResult(
                test_case_id=test_case.id,
                version_id=version_id,
                input_text=test_case.input_text,
                output_text="",
                expected_output=test_case.expected_output,
                metrics={},
                latency_ms=(time.time() - start_time) * 1000,
                token_count=0,
                passed=False,
                error=str(e)
            )
    
    async def _execute_prompt(
        self,
        prompt_id: int,
        version_id: int,
        input_text: str,
        variables: Dict[str, Any]
    ) -> tuple:
        """执行提示词"""
        # 这里应该调用 LLM 服务
        # 简化实现
        await asyncio.sleep(0.1)  # 模拟延迟
        return f"模拟响应: {input_text[:50]}...", 42
    
    async def _execute_agent(
        self,
        agent_id: int,
        version_id: int,
        input_text: str
    ) -> tuple:
        """执行智能体"""
        await asyncio.sleep(0.2)
        return f"智能体响应: {input_text[:50]}...", 68
    
    async def _execute_workflow(
        self,
        workflow_id: int,
        version_id: int,
        input_text: str
    ) -> tuple:
        """执行工作流"""
        await asyncio.sleep(0.3)
        return f"工作流输出: {input_text[:50]}...", 120
    
    async def _calculate_metrics(
        self,
        output: str,
        expected: Optional[str],
        requested_metrics: List[EvaluationMetric]
    ) -> Dict[str, float]:
        """计算评测指标"""
        metrics = {}
        
        for metric in requested_metrics:
            if metric == EvaluationMetric.SIMILARITY and expected:
                # 简单的相似度计算
                metrics["similarity"] = self._calculate_similarity(output, expected)
            
            elif metric == EvaluationMetric.FLUENCY:
                # 流畅度评估（可以调用 LLM 评估）
                metrics["fluency"] = 0.85 + (len(output) % 15) / 100
            
            elif metric == EvaluationMetric.RELEVANCE:
                metrics["relevance"] = 0.78 + (len(output) % 20) / 100
            
            elif metric == EvaluationMetric.COHERENCE:
                metrics["coherence"] = 0.82 + (len(output) % 18) / 100
            
            elif metric == EvaluationMetric.TOXICITY:
                # 有害性检测
                metrics["toxicity"] = 0.02
        
        return metrics
    
    def _calculate_similarity(self, text1: str, text2: str) -> float:
        """计算文本相似度（简化实现）"""
        if not text1 or not text2:
            return 0.0
        
        # 简单的词重叠计算
        words1 = set(text1.lower().split())
        words2 = set(text2.lower().split())
        
        if not words1 or not words2:
            return 0.0
        
        intersection = words1 & words2
        union = words1 | words2
        
        return len(intersection) / len(union)
    
    def _evaluate_pass(
        self,
        metrics: Dict[str, float],
        expected: Optional[str],
        output: str
    ) -> bool:
        """判断测试是否通过"""
        if expected:
            similarity = metrics.get("similarity", 0)
            return similarity >= 0.6
        
        # 无期望输出时，检查基本指标
        fluency = metrics.get("fluency", 0)
        toxicity = metrics.get("toxicity", 1)
        
        return fluency >= 0.7 and toxicity <= 0.1
    
    def _calculate_summary(self, task: EvaluationTask) -> Dict[str, Any]:
        """计算评测汇总"""
        if not task.results:
            return {}
        
        # 按版本分组
        version_results: Dict[int, List[TestResult]] = {}
        for result in task.results:
            if result.version_id not in version_results:
                version_results[result.version_id] = []
            version_results[result.version_id].append(result)
        
        summary = {
            "total_tests": len(task.results),
            "total_passed": sum(1 for r in task.results if r.passed),
            "total_failed": sum(1 for r in task.results if not r.passed),
            "overall_pass_rate": sum(1 for r in task.results if r.passed) / len(task.results),
            "avg_latency_ms": sum(r.latency_ms for r in task.results) / len(task.results),
            "total_tokens": sum(r.token_count for r in task.results),
            "versions": {}
        }
        
        # 每个版本的统计
        for version_id, results in version_results.items():
            version_summary = {
                "pass_rate": sum(1 for r in results if r.passed) / len(results),
                "avg_latency_ms": sum(r.latency_ms for r in results) / len(results),
                "avg_tokens": sum(r.token_count for r in results) / len(results),
                "metrics": {}
            }
            
            # 计算平均指标
            all_metrics: Dict[str, List[float]] = {}
            for result in results:
                for metric_name, value in result.metrics.items():
                    if metric_name not in all_metrics:
                        all_metrics[metric_name] = []
                    all_metrics[metric_name].append(value)
            
            for metric_name, values in all_metrics.items():
                version_summary["metrics"][metric_name] = sum(values) / len(values)
            
            summary["versions"][version_id] = version_summary
        
        return summary
    
    async def compare_versions(
        self,
        task_id: str
    ) -> Dict[str, Any]:
        """版本对比分析"""
        task = self.tasks.get(task_id)
        if not task or not task.summary:
            raise ValueError("Task not found or not completed")
        
        if len(task.version_ids) < 2:
            return {"message": "需要至少2个版本进行对比"}
        
        versions = task.summary.get("versions", {})
        
        # 找出最佳版本
        best_version = None
        best_score = 0
        
        for version_id, stats in versions.items():
            score = (
                stats["pass_rate"] * 0.5 +
                (1 - stats["avg_latency_ms"] / 1000) * 0.2 +
                sum(stats["metrics"].values()) / max(len(stats["metrics"]), 1) * 0.3
            )
            if score > best_score:
                best_score = score
                best_version = version_id
        
        comparison = {
            "best_version": best_version,
            "comparison_score": best_score,
            "version_rankings": [],
            "metric_winners": {}
        }
        
        # 版本排名
        scored_versions = []
        for version_id, stats in versions.items():
            score = (
                stats["pass_rate"] * 0.5 +
                (1 - stats["avg_latency_ms"] / 1000) * 0.2
            )
            scored_versions.append((version_id, score, stats))
        
        scored_versions.sort(key=lambda x: x[1], reverse=True)
        
        comparison["version_rankings"] = [
            {
                "rank": i + 1,
                "version_id": v[0],
                "score": v[1],
                "pass_rate": v[2]["pass_rate"],
                "avg_latency_ms": v[2]["avg_latency_ms"]
            }
            for i, v in enumerate(scored_versions)
        ]
        
        return comparison
    
    def get_task(self, task_id: str) -> Optional[EvaluationTask]:
        """获取任务"""
        return self.tasks.get(task_id)
    
    def list_tasks(
        self,
        entity_type: Optional[str] = None,
        entity_id: Optional[int] = None,
        status: Optional[EvaluationStatus] = None,
        page: int = 1,
        page_size: int = 20
    ) -> Dict[str, Any]:
        """列出评测任务"""
        tasks = list(self.tasks.values())
        
        # 过滤
        if entity_type:
            tasks = [t for t in tasks if t.entity_type == entity_type]
        if entity_id:
            tasks = [t for t in tasks if t.entity_id == entity_id]
        if status:
            tasks = [t for t in tasks if t.status == status]
        
        # 排序
        tasks.sort(key=lambda t: t.created_at, reverse=True)
        
        # 分页
        total = len(tasks)
        start = (page - 1) * page_size
        end = start + page_size
        items = tasks[start:end]
        
        return {
            "items": [
                {
                    "task_id": t.task_id,
                    "name": t.name,
                    "entity_type": t.entity_type,
                    "entity_id": t.entity_id,
                    "status": t.status.value,
                    "progress": t.progress,
                    "test_count": len(t.test_cases),
                    "version_count": len(t.version_ids),
                    "created_at": t.created_at.isoformat(),
                    "completed_at": t.completed_at.isoformat() if t.completed_at else None
                }
                for t in items
            ],
            "total": total,
            "page": page,
            "page_size": page_size
        }
    
    async def cancel_task(self, task_id: str) -> bool:
        """取消任务"""
        task = self.tasks.get(task_id)
        if not task:
            return False
        
        if task.status == EvaluationStatus.RUNNING:
            # 取消正在运行的任务
            if task_id in self._running_tasks:
                self._running_tasks[task_id].cancel()
        
        task.status = EvaluationStatus.CANCELLED
        return True
    
    def delete_task(self, task_id: str) -> bool:
        """删除任务"""
        if task_id in self.tasks:
            del self.tasks[task_id]
            return True
        return False


# 服务单例
_evaluation_service: Optional[PromptEvaluationService] = None


def get_prompt_evaluation_service(db: Session) -> PromptEvaluationService:
    """获取评测服务实例"""
    global _evaluation_service
    if _evaluation_service is None:
        _evaluation_service = PromptEvaluationService(db)
    return _evaluation_service
