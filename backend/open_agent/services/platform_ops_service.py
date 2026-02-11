"""Platform engineering and operations service."""

import json
import logging
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from datetime import datetime

from ..models.workflow import Workflow
from ..models.agent_config import AgentConfig
from ..models.prompt_template import PromptTemplate
from ..utils.logger import get_logger

logger = get_logger("platform_ops_service")

class PlatformOpsService:
    """Service for export/import, versioning, and platform maintenance."""
    
    def __init__(self, db: Session):
        self.db = db

    def export_workflow(self, workflow_id: int) -> str:
        """Export a workflow as a JSON string."""
        workflow = self.db.query(Workflow).filter(Workflow.id == workflow_id).first()
        if not workflow:
            raise ValueError(f"Workflow {workflow_id} not found")
        
        data = {
            "type": "workflow",
            "name": workflow.name,
            "description": workflow.description,
            "definition": workflow.definition,
            "version": workflow.version,
            "exported_at": datetime.now().isoformat()
        }
        return json.dumps(data, ensure_ascii=False, indent=2)

    def import_workflow(self, json_data: str, user_id: int) -> Workflow:
        """Import a workflow from a JSON string."""
        data = json.loads(json_data)
        if data.get("type") != "workflow":
            raise ValueError("Invalid export file type")
        
        workflow = Workflow(
            name=f"Imported - {data['name']}",
            description=data.get("description"),
            definition=data.get("definition"),
            owner_id=user_id,
            status="DRAFT",
            version=data.get("version", "1.0.0")
        )
        self.db.add(workflow)
        self.db.commit()
        self.db.refresh(workflow)
        return workflow

    def export_agent_app(self, agent_id: int) -> str:
        """Export an agent app configuration."""
        agent = self.db.query(AgentConfig).filter(AgentConfig.id == agent_id).first()
        if not agent:
            raise ValueError(f"Agent {agent_id} not found")
        
        data = {
            "type": "agent_app",
            "name": agent.name,
            "description": agent.description,
            "config": agent.config_data,
            "exported_at": datetime.now().isoformat()
        }
        return json.dumps(data, ensure_ascii=False, indent=2)

    def checkpoint_workflow_state(self, execution_id: int, state: Dict[str, Any]):
        """Save a checkpoint of workflow state for resumability."""
        # This would update the WorkflowExecution record with current state
        from ..models.workflow import WorkflowExecution
        execution = self.db.query(WorkflowExecution).filter(WorkflowExecution.id == execution_id).first()
        if execution:
            execution.output_data = state # Overwriting with latest state
            self.db.commit()
