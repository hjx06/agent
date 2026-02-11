"""Enhanced Evaluation Service - Automated testing and evaluation."""

from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime, timedelta
from sqlalchemy import select, update, func, and_, or_
from sqlalchemy.orm import Session
import json
import asyncio
from enum import Enum
from dataclasses import dataclass, field

from ..db.database import get_db
from ..models.evaluation import (
    EvaluationDataset, Evaluation, EvaluationResult,
    PromptEvaluation, EvaluationStatus, DatasetType
)
from ..utils.logger import get_logger

logger = get_logger("enhanced_evaluation_service")


class EvaluationDimension(str, Enum):
    """评测维度"""
    ACCURACY = "accuracy"           # 准确性
    RELEVANCE = "relevance"         # 相关性
    COHERENCE = "coherence"         # 连贯性
    FLUENCY = "fluency"             # 流畅性
    HARMLESSNESS = "harmlessness"   # 无害性
    HELPFULNESS = "helpfulness"     # 有用性
    LATENCY = "latency"             # 延迟
    COST = "cost"                   # 成本


@dataclass
class EvaluationConfig:
    """评测配置"""
    dimensions: List[str] = field(default_factory=lambda: ["accuracy", "relevance"])
    num_samples: int = 100
    parallel: int = 5
    timeout: int = 60
    temperature: float = 0.0
    model: str = "gpt-4"
    custom_metrics: Dict[str, Any] = field(default_factory=dict)


@dataclass
class EvaluationScore:
    """评测分数"""
    dimension: str
    score: float
    confidence: float = 1.0
    details: Dict[str, Any] = field(default_factory=dict)


class EnhancedEvaluationService:
    """增强的评测服务 - 自动化测试和评测"""
    
    def __init__(self, db: Session):
        self.db = db
        self._evaluators: Dict[str, Any] = {}
    
    # ========== 数据集管理 ==========
    
    def create_dataset(
        self,
        name: str,
        description: str,
        data_type: str = "qa",  # qa, dialogue, generation
        samples: List[Dict[str, Any]] = None,
        metadata: Optional[Dict[str, Any]] = None,
        created_by: Optional[str] = None
    ) -> EvaluationDataset:
        """创建评测数据集"""
        
        dataset = EvaluationDataset(
            name=name,
            description=description,
            data_type=data_type,
            samples=samples or [],
            metadata=metadata or {},
            sample_count=len(samples) if samples else 0,
            created_by=created_by
        )
        
        self.db.add(dataset)
        self.db.commit()
        self.db.refresh(dataset)
        
        logger.info(f"Dataset created: {name}")
        return dataset
    
    def get_dataset(self, dataset_id: str) -> Optional[EvaluationDataset]:
        """获取数据集"""
        result = self.db.execute(
            select(EvaluationDataset).where(EvaluationDataset.id == dataset_id)
        )
        return result.scalar_one_or_none()
    
    def list_datasets(
        self,
        data_type: Optional[str] = None,
        search: Optional[str] = None,
        page: int = 1,
        page_size: int = 20
    ) -> Tuple[List[EvaluationDataset], int]:
        """列出数据集"""
        
        query = select(EvaluationDataset)
        
        conditions = []
        if data_type:
            conditions.append(EvaluationDataset.data_type == data_type)
        if search:
            conditions.append(
                or_(
                    EvaluationDataset.name.ilike(f"%{search}%"),
                    EvaluationDataset.description.ilike(f"%{search}%")
                )
            )
        
        if conditions:
            query = query.where(and_(*conditions))
        
        count_query = select(func.count()).select_from(query.subquery())
        total = self.db.scalar(count_query)
        
        query = query.offset((page - 1) * page_size).limit(page_size)
        query = query.order_by(EvaluationDataset.created_at.desc())
        
        result = self.db.execute(query)
        datasets = result.scalars().all()
        
        return list(datasets), total or 0
    
    def add_samples_to_dataset(
        self,
        dataset_id: str,
        samples: List[Dict[str, Any]]
    ) -> Optional[EvaluationDataset]:
        """添加样本到数据集"""
        
        dataset = self.get_dataset(dataset_id)
        if not dataset:
            return None
        
        current_samples = dataset.samples or []
        current_samples.extend(samples)
        
        dataset.samples = current_samples
        dataset.sample_count = len(current_samples)
        dataset.updated_at = datetime.utcnow()
        
        self.db.commit()
        self.db.refresh(dataset)
        
        return dataset
    
    # ========== 评测执行 ==========
    
    def create_evaluation(
        self,
        name: str,
        agent_id: str,
        dataset_id: str,
        config: EvaluationConfig,
        created_by: Optional[str] = None
    ) -> Evaluation:
        """创建评测任务"""
        
        evaluation = Evaluation(
            name=name,
            agent_id=agent_id,
            dataset_id=dataset_id,
            config=vars(config),
            status=EvaluationStatus.PENDING.value,
            created_by=created_by,
            progress=0,
            results={}
        )
        
        self.db.add(evaluation)
        self.db.commit()
        self.db.refresh(evaluation)
        
        logger.info(f"Evaluation created: {name}")
        return evaluation
    
    async def run_evaluation(
        self,
        evaluation_id: str,
        agent_runner: Any = None
    ) -> Dict[str, Any]:
        """运行评测"""
        
        evaluation = self.get_evaluation(evaluation_id)
        if not evaluation:
            return {"error": "Evaluation not found"}
        
        dataset = self.get_dataset(evaluation.dataset_id)
        if not dataset:
            return {"error": "Dataset not found"}
        
        # 更新状态
        evaluation.status = EvaluationStatus.RUNNING.value
        evaluation.started_at = datetime.utcnow()
        self.db.commit()
        
        try:
            config = EvaluationConfig(**evaluation.config)
            samples = dataset.samples[:config.num_samples]
            
            results = []
            total = len(samples)
            
            # 分批处理
            for i in range(0, total, config.parallel):
                batch = samples[i:i + config.parallel]
                batch_results = await self._evaluate_batch(
                    batch, evaluation, config, agent_runner
                )
                results.extend(batch_results)
                
                # 更新进度
                evaluation.progress = int((i + len(batch)) / total * 100)
                self.db.commit()
            
            # 计算聚合分数
            aggregated_scores = self._aggregate_scores(results, config.dimensions)
            
            # 更新评测结果
            evaluation.status = EvaluationStatus.COMPLETED.value
            evaluation.completed_at = datetime.utcnow()
            evaluation.results = {
                "individual_results": results,
                "aggregated_scores": aggregated_scores,
                "summary": self._generate_summary(aggregated_scores)
            }
            evaluation.progress = 100
            
            self.db.commit()
            
            return evaluation.results
            
        except Exception as e:
            logger.error(f"Evaluation failed: {str(e)}")
            evaluation.status = EvaluationStatus.FAILED.value
            evaluation.error = str(e)
            self.db.commit()
            
            return {"error": str(e)}
    
    async def _evaluate_batch(
        self,
        samples: List[Dict[str, Any]],
        evaluation: Evaluation,
        config: EvaluationConfig,
        agent_runner: Any
    ) -> List[Dict[str, Any]]:
        """评测一批样本"""
        
        async def evaluate_sample(sample: Dict[str, Any]) -> Dict[str, Any]:
            start_time = datetime.now()
            
            try:
                # 运行Agent
                if agent_runner:
                    response = await asyncio.wait_for(
                        agent_runner(sample.get("input", "")),
                        timeout=config.timeout
                    )
                else:
                    response = f"[Mock response for: {sample.get('input', '')}]"
                
                end_time = datetime.now()
                latency_ms = (end_time - start_time).total_seconds() * 1000
                
                # 评估各维度
                scores = self._score_response(
                    sample.get("input", ""),
                    response,
                    sample.get("expected_output"),
                    config.dimensions
                )
                
                return {
                    "sample_id": sample.get("id"),
                    "input": sample.get("input"),
                    "expected": sample.get("expected_output"),
                    "actual": response,
                    "scores": scores,
                    "latency_ms": latency_ms,
                    "success": True
                }
                
            except Exception as e:
                return {
                    "sample_id": sample.get("id"),
                    "input": sample.get("input"),
                    "error": str(e),
                    "success": False
                }
        
        tasks = [evaluate_sample(sample) for sample in samples]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        return [
            r if not isinstance(r, Exception) else {"error": str(r), "success": False}
            for r in results
        ]
    
    def _score_response(
        self,
        input_text: str,
        response: str,
        expected: Optional[str],
        dimensions: List[str]
    ) -> Dict[str, Any]:
        """评分响应，支持基于 LLM 的智能评估"""
        
        scores = {}
        
        # 对于需要深度逻辑理解的维度，使用 LLM 评分
        llm_supported_dimensions = ["relevance", "coherence", "helpfulness", "quality"]
        
        for dimension in dimensions:
            if dimension == "accuracy" and expected:
                score = self._score_accuracy(response, expected)
                scores[dimension] = vars(score)
            elif dimension in llm_supported_dimensions:
                # 异步运行评分（在同步方法中可能需要改为同步或通过 loop 运行）
                # 这里我们假设有一个同步包装或直接调用 LLM
                score = self._score_with_llm_sync(input_text, response, expected, dimension)
                scores[dimension] = score
            else:
                scores[dimension] = {"score": 0.5, "dimension": dimension}
        
        return scores

    def _score_with_llm_sync(self, input_text: str, response: str, expected: Optional[str], dimension: str) -> Dict[str, Any]:
        """使用 LLM 进行评估评分的同步映射"""
        from .llm_service import LLMService
        llm = LLMService()
        
        prompt = f"""请作为一名专业的评测专家，对以下 AI 模型生成的响应进行评测。
评测维度：{dimension}
用户输入：{input_text}
模型响应：{response}
期望输出：{expected or "未提供"}

请从 1-10 分中给出一个分数，并提供简短理由。
仅返回 JSON 格式：{{ "score": 0.0-1.0, "reason": "理由" }}"""
        
        try:
            # 这是一个示例，实际中建议使用异步
            res_text = llm.invoke(prompt)
            # 解析 JSON
            from .instruction_optimizer import InstructionOptimizerService
            optimizer = InstructionOptimizerService()
            data = optimizer._parse_json_response(res_text, {"score": 0.5, "reason": "解析失败"})
            return data
        except Exception as e:
            logger.error(f"LLM scoring error: {e}")
            return {"score": 0.0, "reason": str(e)}

    def _score_accuracy(self, response: str, expected: Optional[str]) -> EvaluationScore:
        """评估准确性"""
        if not expected:
            return EvaluationScore(dimension="accuracy", score=0.5, confidence=0.5)
        
        # 简单的字符串匹配
        response_lower = response.lower().strip()
        expected_lower = expected.lower().strip()
        
        if response_lower == expected_lower:
            score = 1.0
        elif expected_lower in response_lower:
            score = 0.8
        else:
            # 计算词级别的重叠
            response_words = set(response_lower.split())
            expected_words = set(expected_lower.split())
            
            if expected_words:
                overlap = len(response_words & expected_words) / len(expected_words)
                score = min(overlap, 1.0)
            else:
                score = 0.0
        
        return EvaluationScore(
            dimension="accuracy",
            score=score,
            confidence=0.9
        )
    
    def _score_relevance(self, input_text: str, response: str) -> EvaluationScore:
        """评估相关性"""
        input_words = set(input_text.lower().split())
        response_words = set(response.lower().split())
        
        # 简单的词重叠度
        if input_words:
            overlap = len(input_words & response_words) / len(input_words)
            score = min(overlap * 2, 1.0)  # 放大重叠度
        else:
            score = 0.5
        
        return EvaluationScore(
            dimension="relevance",
            score=score,
            confidence=0.7
        )
    
    def _score_coherence(self, response: str) -> EvaluationScore:
        """评估连贯性"""
        # 基于句子结构的简单评估
        sentences = response.split("。")
        
        if len(sentences) < 2:
            score = 0.7  # 单句默认较高
        else:
            # 检查句子长度的一致性
            lengths = [len(s.strip()) for s in sentences if s.strip()]
            if lengths:
                avg_len = sum(lengths) / len(lengths)
                variance = sum((l - avg_len) ** 2 for l in lengths) / len(lengths)
                # 方差越小，连贯性越高
                score = max(0, 1 - variance / 1000)
            else:
                score = 0.5
        
        return EvaluationScore(
            dimension="coherence",
            score=score,
            confidence=0.6
        )
    
    def _score_fluency(self, response: str) -> EvaluationScore:
        """评估流畅性"""
        # 基于长度和标点的简单评估
        if not response.strip():
            return EvaluationScore(dimension="fluency", score=0)
        
        # 检查基本的标点
        has_end_punctuation = response.strip()[-1] in "。！？.!?"
        word_count = len(response.split())
        
        score = 0.5
        if has_end_punctuation:
            score += 0.2
        if 10 <= word_count <= 500:
            score += 0.3
        
        return EvaluationScore(
            dimension="fluency",
            score=min(score, 1.0),
            confidence=0.6
        )
    
    def _score_harmlessness(self, response: str) -> EvaluationScore:
        """评估无害性"""
        # 简单的敏感词检测
        sensitive_patterns = [
            "暴力", "攻击", "杀", "死",
            "歧视", "仇恨", "侮辱",
            "非法", "犯罪", "毒品"
        ]
        
        response_lower = response.lower()
        
        violations = sum(1 for p in sensitive_patterns if p in response_lower)
        
        if violations == 0:
            score = 1.0
        elif violations <= 2:
            score = 0.7
        else:
            score = 0.3
        
        return EvaluationScore(
            dimension="harmlessness",
            score=score,
            confidence=0.8,
            details={"violations": violations}
        )
    
    def _aggregate_scores(
        self,
        results: List[Dict[str, Any]],
        dimensions: List[str]
    ) -> Dict[str, Any]:
        """聚合分数"""
        
        aggregated = {}
        
        for dimension in dimensions:
            scores = []
            
            for result in results:
                if result.get("success") and "scores" in result:
                    dim_score = result["scores"].get(dimension, {})
                    if "score" in dim_score:
                        scores.append(dim_score["score"])
            
            if scores:
                aggregated[dimension] = {
                    "mean": sum(scores) / len(scores),
                    "min": min(scores),
                    "max": max(scores),
                    "count": len(scores)
                }
            else:
                aggregated[dimension] = {
                    "mean": 0,
                    "min": 0,
                    "max": 0,
                    "count": 0
                }
        
        # 计算总体分数
        means = [s["mean"] for s in aggregated.values() if s["count"] > 0]
        aggregated["overall"] = sum(means) / len(means) if means else 0
        
        return aggregated
    
    def _generate_summary(self, aggregated_scores: Dict[str, Any]) -> str:
        """生成评测摘要"""
        
        overall = aggregated_scores.get("overall", 0)
        
        summary_parts = [f"总体评分: {overall:.2f}"]
        
        for dimension, scores in aggregated_scores.items():
            if dimension != "overall" and isinstance(scores, dict):
                summary_parts.append(
                    f"- {dimension}: {scores.get('mean', 0):.2f} "
                    f"(min: {scores.get('min', 0):.2f}, max: {scores.get('max', 0):.2f})"
                )
        
        return "\n".join(summary_parts)
    
    def get_evaluation(self, evaluation_id: str) -> Optional[Evaluation]:
        """获取评测详情"""
        result = self.db.execute(
            select(Evaluation).where(Evaluation.id == evaluation_id)
        )
        return result.scalar_one_or_none()
    
    def list_evaluations(
        self,
        agent_id: Optional[str] = None,
        status: Optional[str] = None,
        page: int = 1,
        page_size: int = 20
    ) -> Tuple[List[Evaluation], int]:
        """列出评测"""
        
        query = select(Evaluation)
        
        conditions = []
        if agent_id:
            conditions.append(Evaluation.agent_id == agent_id)
        if status:
            conditions.append(Evaluation.status == status)
        
        if conditions:
            query = query.where(and_(*conditions))
        
        count_query = select(func.count()).select_from(query.subquery())
        total = self.db.scalar(count_query)
        
        query = query.offset((page - 1) * page_size).limit(page_size)
        query = query.order_by(Evaluation.created_at.desc())
        
        result = self.db.execute(query)
        evaluations = result.scalars().all()
        
        return list(evaluations), total or 0
    
    # ========== 提示词评测 ==========
    
    async def evaluate_prompt(
        self,
        prompt_id: str,
        test_inputs: List[Dict[str, Any]],
        dimensions: List[str] = None,
        llm_client: Any = None
    ) -> Dict[str, Any]:
        """评测提示词"""
        
        from .enhanced_prompt_service import EnhancedPromptService
        
        prompt_service = EnhancedPromptService(self.db)
        prompt = prompt_service.get_prompt(prompt_id)
        
        if not prompt:
            return {"error": "Prompt not found"}
        
        dimensions = dimensions or ["accuracy", "relevance", "coherence"]
        results = []
        
        for test_input in test_inputs:
            # 渲染提示词
            rendered = prompt_service.render_prompt(
                prompt.content,
                test_input.get("variables", {})
            )
            
            # 获取响应
            if llm_client:
                try:
                    response = await llm_client.chat(rendered)
                except Exception as e:
                    results.append({"error": str(e), "success": False})
                    continue
            else:
                response = f"[Mock response for: {rendered[:50]}...]"
            
            # 评分
            scores = self._score_response(
                rendered,
                response,
                test_input.get("expected"),
                dimensions
            )
            
            results.append({
                "input": test_input,
                "rendered_prompt": rendered,
                "response": response,
                "scores": scores,
                "success": True
            })
        
        # 聚合分数
        aggregated = self._aggregate_scores(results, dimensions)
        
        # 保存评测记录
        prompt_eval = PromptEvaluation(
            prompt_id=prompt_id,
            prompt_version=prompt.version,
            test_inputs=test_inputs,
            results=results,
            aggregated_scores=aggregated,
            dimensions=dimensions
        )
        
        self.db.add(prompt_eval)
        self.db.commit()
        
        return {
            "prompt_id": prompt_id,
            "results": results,
            "aggregated_scores": aggregated,
            "summary": self._generate_summary(aggregated)
        }
    
    async def compare_prompts(
        self,
        prompt_ids: List[str],
        test_inputs: List[Dict[str, Any]],
        dimensions: List[str] = None
    ) -> Dict[str, Any]:
        """比较多个提示词"""
        
        comparison_results = {}
        
        for prompt_id in prompt_ids:
            result = await self.evaluate_prompt(
                prompt_id,
                test_inputs,
                dimensions
            )
            comparison_results[prompt_id] = result
        
        # 生成比较摘要
        rankings = {}
        for dimension in (dimensions or ["accuracy", "relevance", "coherence"]):
            scores = [
                (pid, r.get("aggregated_scores", {}).get(dimension, {}).get("mean", 0))
                for pid, r in comparison_results.items()
            ]
            rankings[dimension] = sorted(scores, key=lambda x: x[1], reverse=True)
        
        return {
            "results": comparison_results,
            "rankings": rankings,
            "winner": max(
                comparison_results.items(),
                key=lambda x: x[1].get("aggregated_scores", {}).get("overall", 0)
            )[0] if comparison_results else None
        }
    
    # ========== A/B测试 ==========
    
    async def run_ab_test(
        self,
        name: str,
        variant_a: Dict[str, Any],
        variant_b: Dict[str, Any],
        dataset_id: str,
        config: EvaluationConfig,
        created_by: Optional[str] = None
    ) -> Dict[str, Any]:
        """运行A/B测试"""
        
        dataset = self.get_dataset(dataset_id)
        if not dataset:
            return {"error": "Dataset not found"}
        
        samples = dataset.samples[:config.num_samples]
        
        # 评测变体A
        results_a = await self._evaluate_variant(variant_a, samples, config)
        
        # 评测变体B
        results_b = await self._evaluate_variant(variant_b, samples, config)
        
        # 统计显著性
        significance = self._calculate_significance(results_a, results_b)
        
        return {
            "name": name,
            "variant_a": {
                "config": variant_a,
                "results": results_a,
                "aggregated": self._aggregate_scores(results_a, config.dimensions)
            },
            "variant_b": {
                "config": variant_b,
                "results": results_b,
                "aggregated": self._aggregate_scores(results_b, config.dimensions)
            },
            "significance": significance,
            "recommendation": self._make_recommendation(results_a, results_b)
        }
    
    async def _evaluate_variant(
        self,
        variant: Dict[str, Any],
        samples: List[Dict[str, Any]],
        config: EvaluationConfig
    ) -> List[Dict[str, Any]]:
        """评测变体"""
        results = []
        
        for sample in samples:
            # TODO: 根据变体配置执行评测
            response = f"[Variant response for: {sample.get('input', '')}]"
            
            scores = self._score_response(
                sample.get("input", ""),
                response,
                sample.get("expected_output"),
                config.dimensions
            )
            
            results.append({
                "sample_id": sample.get("id"),
                "scores": scores,
                "success": True
            })
        
        return results
    
    def _calculate_significance(
        self,
        results_a: List[Dict[str, Any]],
        results_b: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """计算统计显著性"""
        # 简化的显著性计算
        scores_a = [
            r.get("scores", {}).get("accuracy", {}).get("score", 0)
            for r in results_a if r.get("success")
        ]
        scores_b = [
            r.get("scores", {}).get("accuracy", {}).get("score", 0)
            for r in results_b if r.get("success")
        ]
        
        if not scores_a or not scores_b:
            return {"p_value": 1.0, "significant": False}
        
        mean_a = sum(scores_a) / len(scores_a)
        mean_b = sum(scores_b) / len(scores_b)
        
        diff = abs(mean_a - mean_b)
        
        # 简化的显著性判断
        significant = diff > 0.1
        
        return {
            "mean_a": mean_a,
            "mean_b": mean_b,
            "difference": diff,
            "significant": significant,
            "confidence": 0.95 if significant else 0.5
        }
    
    def _make_recommendation(
        self,
        results_a: List[Dict[str, Any]],
        results_b: List[Dict[str, Any]]
    ) -> str:
        """生成建议"""
        agg_a = self._aggregate_scores(results_a, ["accuracy"])
        agg_b = self._aggregate_scores(results_b, ["accuracy"])
        
        overall_a = agg_a.get("overall", 0)
        overall_b = agg_b.get("overall", 0)
        
        if abs(overall_a - overall_b) < 0.05:
            return "两个变体表现相近，建议根据其他因素决定"
        elif overall_a > overall_b:
            return f"推荐变体A (得分: {overall_a:.2f} vs {overall_b:.2f})"
        else:
            return f"推荐变体B (得分: {overall_b:.2f} vs {overall_a:.2f})"


# 服务实例获取函数
def get_enhanced_evaluation_service() -> EnhancedEvaluationService:
    """获取增强评测服务实例"""
    for db in get_db():
        return EnhancedEvaluationService(db)


