"""Migration service for importing/exporting agent assets."""

import os
import json
import zipfile
import shutil
import tempfile
from typing import List, Dict, Any, Optional
from datetime import datetime
from sqlalchemy.orm import Session
from .agent_config import AgentConfigService
from .knowledge_base import KnowledgeBaseService
from ..models.agent_config import AgentConfig
from ..models.knowledge_base import KnowledgeBase, Document
from ..utils.logger import get_logger

logger = get_logger("migration_service")

class MigrationService:
    """Service for agent asset migration (Import/Export)."""
    
    def __init__(self, db: Session):
        self.db = db
        self.agent_service = AgentConfigService(db)
        self.kb_service = KnowledgeBaseService(db)
        
    def export_assets(self, agent_ids: List[int], export_path: str) -> str:
        """Export agents, knowledge bases, and tools to a zip file."""
        temp_dir = tempfile.mkdtemp()
        try:
            data = {
                "version": "1.0",
                "timestamp": datetime.now().isoformat(),
                "agents": [],
                "knowledge_bases": []
            }
            
            # 1. Export Agent Configs
            for aid in agent_ids:
                agent = self.agent_service.get_config(aid)
                if agent:
                    data["agents"].append(agent.to_dict())
            
            # Write metadata
            with open(os.path.join(temp_dir, "metadata.json"), "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2, default=str)
                
            # Create zip
            zip_filename = f"agent_assets_{datetime.now().strftime('%Y%m%d%H%M%S')}.zip"
            zip_file_path = os.path.join(export_path, zip_filename)
            
            with zipfile.ZipFile(zip_file_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                for root, _, files in os.walk(temp_dir):
                    for file in files:
                        zipf.write(os.path.join(root, file), file)
                        
            return zip_file_path
        finally:
            shutil.rmtree(temp_dir)

    async def import_assets(self, zip_file_path: str) -> Dict[str, Any]:
        """Import assets from zip and validate configuration."""
        temp_dir = tempfile.mkdtemp()
        results = {"success": True, "created_agents": [], "errors": []}
        
        try:
            with zipfile.ZipFile(zip_file_path, 'r') as zipf:
                zipf.extractall(temp_dir)
                
            metadata_path = os.path.join(temp_dir, "metadata.json")
            if not os.path.exists(metadata_path):
                raise Exception("Missing metadata.json in asset package")
                
            with open(metadata_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                
            # Import Agents
            for agent_data in data.get("agents", []):
                try:
                    # Basic validation
                    if not agent_data.get("name") or not agent_data.get("agent_type"):
                        results["errors"].append(f"Invalid agent data: {agent_data.get('name')}")
                        continue
                        
                    # Create as new root agent
                    agent_data.pop("id", None)
                    agent_data["is_published"] = False
                    new_agent = self.agent_service.create_config(agent_data)
                    results["created_agents"].append(new_agent.name)
                except Exception as e:
                    results["errors"].append(f"Failed to import agent {agent_data.get('name')}: {str(e)}")
            
            return results
        finally:
            shutil.rmtree(temp_dir)
