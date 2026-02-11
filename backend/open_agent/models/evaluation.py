"""Evaluation models for automated testing."""

from sqlalchemy import Column, String, Text, Integer, JSON, Float, ForeignKey, Boolean, Enum
from sqlalchemy.orm import relationship
import enum

from ..db.base import BaseModel


class EvaluationStatus(enum.Enum):
    """评测状态枚举"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class DatasetType(enum.Enum):
    """数据集类型"""
    QA = "qa"                    # 问答对
    CONVERSATION = "conversation"  # 多轮对话
    CLASSIFICATION = "classification"  # 分类任务
    GENERATION = "generation"    # 生成任务
    CUSTOM = "custom"            # 自定义


class EvaluationDataset(BaseModel):
    """评测数据集模型"""
    
    __tablename__ = "evaluation_datasets"
    
    name = Column(String(100), nullable=False, index=True, comment="数据集名称")
    description = Column(Text, nullable=True, comment="数据集描述")
    dataset_type = Column(Enum(DatasetType), default=DatasetType.QA, comment="数据集类型")
    
    # 数据集内容 (JSON数组格式)
    data = Column(JSON, nullable=False, default=list, comment="评测数据")
    
    # 评测维度配置
    dimensions = Column(JSON, default=[
        {"name": "accuracy", "weight": 0.4, "description": "准确性"},
        {"name": "relevance", "weight": 0.3, "description": "相关性"},
        {"name": "completeness", "weight": 0.3, "description": "完整性"}
    ], comment="评测维度")
    
    # 统计信息
    item_count = Column(Integer, default=0, comment="数据条数")
    
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=False, comment="所有者ID")
    
    # 关系
    evaluations = relationship("Evaluation", back_populates="dataset", cascade="all, delete-orphan")
    
    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "dataset_type": self.dataset_type.value if self.dataset_type else None,
            "data": self.data,
            "dimensions": self.dimensions,
            "item_count": self.item_count,
            "owner_id": self.owner_id,
            "created_at": self.created_at,
            "updated_at": self.updated_at
        }


class Evaluation(BaseModel):
    """评测任务模型"""
    
    __tablename__ = "evaluations"
    
    name = Column(String(100), nullable=False, index=True, comment="评测名称")
    description = Column(Text, nullable=True, comment="评测描述")
    
    # 关联信息
    dataset_id = Column(Integer, ForeignKey("evaluation_datasets.id"), nullable=False, comment="数据集ID")
    agent_id = Column(Integer, ForeignKey("agent_configs.id"), nullable=True, comment="被评测的Agent ID")
    workflow_id = Column(Integer, ForeignKey("workflows.id"), nullable=True, comment="被评测的工作流ID")
    
    # 评测状态
    status = Column(Enum(EvaluationStatus), default=EvaluationStatus.PENDING, comment="评测状态")
    
    # 评测结果
    results = Column(JSON, default=list, comment="评测结果详情")
    summary = Column(JSON, default={}, comment="评测摘要")
    
    # 评测分数
    overall_score = Column(Float, nullable=True, comment="综合评分")
    dimension_scores = Column(JSON, default={}, comment="各维度评分")
    
    # 执行信息
    total_items = Column(Integer, default=0, comment="总评测条数")
    completed_items = Column(Integer, default=0, comment="已完成条数")
    failed_items = Column(Integer, default=0, comment="失败条数")
    
    # 评测配置
    config = Column(JSON, default={}, comment="评测配置")
    
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=False, comment="所有者ID")
    
    # 关系
    dataset = relationship("EvaluationDataset", back_populates="evaluations")
    
    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "dataset_id": self.dataset_id,
            "agent_id": self.agent_id,
            "workflow_id": self.workflow_id,
            "status": self.status.value if self.status else None,
            "results": self.results,
            "summary": self.summary,
            "overall_score": self.overall_score,
            "dimension_scores": self.dimension_scores,
            "total_items": self.total_items,
            "completed_items": self.completed_items,
            "failed_items": self.failed_items,
            "config": self.config,
            "owner_id": self.owner_id,
            "created_at": self.created_at,
            "updated_at": self.updated_at
        }


class EvaluationResult(BaseModel):
    """单条评测结果明细模型"""
    
    __tablename__ = "evaluation_results"
    
    evaluation_id = Column(Integer, ForeignKey("evaluations.id"), nullable=False, comment="评测任务ID")
    item_index = Column(Integer, nullable=False, comment="数据条目索引")
    
    # 输入和输出快照
    input_data = Column(JSON, nullable=False, comment="输入数据")
    output_text = Column(Text, nullable=True, comment="模型输出文本")
    expected_output = Column(Text, nullable=True, comment="期望输出")
    
    # 评分结果
    score = Column(Float, default=0.0, comment="得分")
    dimension_scores = Column(JSON, default={}, comment="分维度得分")
    reasoning = Column(Text, nullable=True, comment="评分原因/解析过程")
    
    # 执行状态
    success = Column(Boolean, default=True, comment="是否评测成功")
    error_message = Column(Text, nullable=True, comment="错误信息")
    
    # 性能指标
    latency_ms = Column(Float, nullable=True, comment="耗时(ms)")
    tokens_used = Column(Integer, nullable=True, comment="使用的Token数")
    
    def to_dict(self):
        return {
            "id": self.id,
            "evaluation_id": self.evaluation_id,
            "item_index": self.item_index,
            "input_data": self.input_data,
            "output_text": self.output_text,
            "expected_output": self.expected_output,
            "score": self.score,
            "dimension_scores": self.dimension_scores,
            "reasoning": self.reasoning,
            "success": self.success,
            "error_message": self.error_message,
            "latency_ms": self.latency_ms,
            "tokens_used": self.tokens_used,
            "created_at": self.created_at
        }


class PromptEvaluation(BaseModel):
    """提示词评测模型"""
    
    __tablename__ = "prompt_evaluations"
    
    name = Column(String(100), nullable=False, comment="评测名称")
    
    # 候选提示词列表
    prompt_ids = Column(JSON, nullable=False, default=list, comment="候选提示词ID列表")
    
    # 评测用例
    test_cases = Column(JSON, nullable=False, default=list, comment="评测用例")
    
    # 评测结果
    results = Column(JSON, default=list, comment="评测结果")
    winner_id = Column(Integer, nullable=True, comment="最佳提示词ID")
    
    status = Column(Enum(EvaluationStatus), default=EvaluationStatus.PENDING, comment="评测状态")
    
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=False, comment="所有者ID")
    
    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "prompt_ids": self.prompt_ids,
            "test_cases": self.test_cases,
            "results": self.results,
            "winner_id": self.winner_id,
            "status": self.status.value if self.status else None,
            "owner_id": self.owner_id,
            "created_at": self.created_at,
            "updated_at": self.updated_at
        }


class EvaluationMetric(BaseModel):
    """评测指标定义"""
    
    __tablename__ = "evaluation_metrics"
    
    name = Column(String(100), nullable=False, comment="指标名称")
    description = Column(Text, nullable=True, comment="指标描述")
    
    # 指标类型和计算方式
    metric_type = Column(String(50), nullable=False, comment="指标类型")
    calculation_method = Column(String(50), nullable=True, comment="计算方法")
    
    # 权重和范围
    weight = Column(Float, default=1.0, comment="权重")
    min_value = Column(Float, default=0.0, comment="最小值")
    max_value = Column(Float, default=100.0, comment="最大值")
    
    # 配置
    config = Column(JSON, default={}, comment="指标配置")
    
    # 所有者
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=True, comment="所有者ID")
    
    is_builtin = Column(Boolean, default=False, comment="是否内置指标")
    
    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "metric_type": self.metric_type,
            "calculation_method": self.calculation_method,
            "weight": self.weight,
            "min_value": self.min_value,
            "max_value": self.max_value,
            "config": self.config,
            "owner_id": self.owner_id,
            "is_builtin": self.is_builtin,
            "created_at": self.created_at,
            "updated_at": self.updated_at
        }
