"""Orchestration models."""

from sqlalchemy import Column, String, Text, Integer, JSON, Enum, ForeignKey
from sqlalchemy.orm import relationship
from typing import Any, Dict
import enum

from ..db.base import BaseModel


class OrchestrationStatus(enum.Enum):
    DRAFT = "DRAFT"
    ACTIVE = "ACTIVE"
    ARCHIVED = "ARCHIVED"


class ExecutionStatus(enum.Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class Orchestration(BaseModel):
    """Orchestration model stores node/connection definitions."""

    __tablename__ = "orchestrations"

    name = Column(String(150), nullable=False, comment="编排名称")
    description = Column(Text, nullable=True, comment="描述")
    mode = Column(String(50), default="supervisor", nullable=False, comment="模式")
    definition = Column(JSON, nullable=False, comment="节点与连接定义")
    config = Column(JSON, nullable=True, comment="运行配置")
    status = Column(Enum(OrchestrationStatus), default=OrchestrationStatus.DRAFT, nullable=False)
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    executions = relationship("OrchestrationExecution", back_populates="orchestration", cascade="all, delete-orphan")

    def to_dict(self) -> Dict[str, Any]:
        data = super().to_dict()
        data.update({
            "name": self.name,
            "description": self.description,
            "mode": self.mode,
            "definition": self.definition,
            "config": self.config,
            "status": self.status.value,
            "owner_id": self.owner_id,
        })
        return data


class OrchestrationExecution(BaseModel):
    """Execution history for orchestrations."""

    __tablename__ = "orchestration_executions"

    orchestration_id = Column(Integer, ForeignKey("orchestrations.id"), nullable=False)
    execution_id = Column(String(100), nullable=False, comment="外部执行ID")
    input_data = Column(JSON, nullable=True)
    output_data = Column(JSON, nullable=True)
    status = Column(Enum(ExecutionStatus), default=ExecutionStatus.PENDING, nullable=False)
    started_at = Column(String(50), nullable=True)
    finished_at = Column(String(50), nullable=True)
    error_message = Column(Text, nullable=True)

    orchestration = relationship("Orchestration", back_populates="executions")

    def to_dict(self) -> Dict[str, Any]:
        data = super().to_dict()
        data.update({
            "orchestration_id": self.orchestration_id,
            "execution_id": self.execution_id,
            "input_data": self.input_data,
            "output_data": self.output_data,
            "status": self.status.value,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "error_message": self.error_message,
        })
        return data
