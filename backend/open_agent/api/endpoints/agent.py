"""Agent configuration and management endpoints."""

from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status, Query, UploadFile, File
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
import os

from ...db.database import get_db
from ...services.agent_config import AgentConfigService
from ...services.migration import MigrationService
from ...services.auth import AuthService
from ...models.user import User
from ...utils.logger import get_logger

logger = get_logger("agent_api")

router = APIRouter(prefix="/agents", tags=["agents"])

@router.post("/", response_model=Dict[str, Any])
async def create_agent(
    config_data: Dict[str, Any],
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """(5) Create a new agent configuration."""
    service = AgentConfigService(db)
    config = service.create_config(config_data)
    return config.to_dict()

@router.get("/", response_model=List[Dict[str, Any]])
async def list_agents(
    search: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """(5) List latest versions of agent configurations with search."""
    service = AgentConfigService(db)
    configs = service.list_configs(search=search)
    return [c.to_dict() for c in configs]

@router.post("/{agent_id}/optimize", response_model=Dict[str, Any])
async def optimize_agent_instruction(
    agent_id: int,
    user_context: Dict[str, str],
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """(1) Optimize agent instructions based on input content."""
    service = AgentConfigService(db)
    optimized_text = await service.optimize_instruction(agent_id, user_context.get("context", ""))
    return {"optimized_prompt": optimized_text}

@router.post("/{agent_id}/copy", response_model=Dict[str, Any])
async def duplicate_agent(
    agent_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """(5) Duplicate/Copy an existing agent."""
    service = AgentConfigService(db)
    new_config = service.duplicate_config(agent_id)
    return new_config.to_dict()

@router.post("/{agent_id}/versions", response_model=Dict[str, Any])
async def create_agent_version(
    agent_id: int,
    config_data: Dict[str, Any],
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """(8) Create a new version of the agent."""
    service = AgentConfigService(db)
    new_version = service.create_new_version(agent_id, config_data)
    return new_version.to_dict()

@router.post("/{agent_id}/rollback/{version_num}", response_model=Dict[str, Any])
async def rollback_agent_version(
    agent_id: int,
    version_num: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """(8) Rollback agent to a specific version."""
    service = AgentConfigService(db)
    rolled_back = service.rollback_version(agent_id, version_num)
    return rolled_back.to_dict()

@router.post("/export", response_class=FileResponse)
async def export_agents(
    agent_ids: List[int],
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """(10) Export selected agents and assets."""
    service = MigrationService(db)
    # Ensure export directory exists
    export_dir = os.path.join(os.getcwd(), "data", "exports")
    os.makedirs(export_dir, exist_ok=True)
    
    zip_path = service.export_assets(agent_ids, export_dir)
    return FileResponse(zip_path, filename=os.path.basename(zip_path))

@router.post("/import", response_model=Dict[str, Any])
async def import_agents(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """(10) Import agents and assets from zip."""
    service = MigrationService(db)
    # Save uploaded file temporarily
    temp_path = f"temp_import_{current_user.id}.zip"
    with open(temp_path, "wb") as f:
        f.write(await file.read())
        
    try:
        results = await service.import_assets(temp_path)
        return results
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)

@router.get("/{agent_id}/debug", response_model=Dict[str, Any])
async def debug_agent(
    agent_id: int,
    query: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """(4) Preview and debug agent with detailed trace."""
    from ...services.agent.langgraph_agent_service import get_langgraph_agent_service
    # We pass the db session so it can load the specific config
    agent_service = get_langgraph_agent_service(db)
    # In a real debug scenario, we would return the full execution history/trace
    result = await agent_service.chat(query)
    return {
        "agent_id": agent_id,
        "query": query,
        "response": result.get("response"),
        "success": result.get("success"),
        "trace": result.get("intermediate_steps") # LangGraph intermediate steps
    }


