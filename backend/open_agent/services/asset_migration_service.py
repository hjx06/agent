"""Asset Migration Service - Platform-level asset import/export.

Features:
- Minute-level asset import/export
- One-click migration of agents, workflows, plugins, knowledge bases
- Cross-environment isolation
- Automatic configuration validation
"""

from typing import Dict, Any, List, Optional
from datetime import datetime
from sqlalchemy.orm import Session
import json
import zipfile
import os
import tempfile
import shutil
import logging

logger = logging.getLogger(__name__)


class AssetMigrationService:
    """Service for platform-level asset migration."""
    
    ASSET_TYPES = ['agent', 'workflow', 'plugin', 'prompt', 'knowledge_base', 'template']
    
    def __init__(self, db: Session):
        self.db = db
        self.export_dir = tempfile.mkdtemp(prefix="asset_export_")
    
    async def export_assets(
        self,
        asset_ids: Dict[str, List[int]],
        export_name: str,
        user_id: Optional[int] = None,
        include_dependencies: bool = True
    ) -> Dict[str, Any]:
        """Export assets to a migration package.
        
        Args:
            asset_ids: Dict mapping asset types to lists of IDs
                e.g., {"agent": [1, 2], "workflow": [3]}
            export_name: Name for the export package
            user_id: User performing export
            include_dependencies: Include dependent assets
            
        Returns:
            Export result with package info
        """
        from ..models.agent_extended import AssetMigration, MigrationStatus
        
        start_time = datetime.now()
        
        # Create migration record
        migration = AssetMigration(
            name=export_name,
            description=f"Export of {sum(len(ids) for ids in asset_ids.values())} assets",
            migration_type="export",
            status=MigrationStatus.EXPORTING,
            assets=asset_ids,
            source_env=os.environ.get("ENV", "development"),
            executed_by=user_id
        )
        self.db.add(migration)
        self.db.commit()
        
        try:
            # Collect all assets
            export_data = {
                "metadata": {
                    "name": export_name,
                    "created_at": datetime.now().isoformat(),
                    "version": "1.0",
                    "source_env": os.environ.get("ENV", "development")
                },
                "assets": {}
            }
            
            validation_errors = []
            
            # Export each asset type
            for asset_type, ids in asset_ids.items():
                if asset_type not in self.ASSET_TYPES:
                    continue
                
                export_data["assets"][asset_type] = []
                
                for asset_id in ids:
                    try:
                        asset_data = await self._export_single_asset(
                            asset_type, asset_id, include_dependencies
                        )
                        export_data["assets"][asset_type].append(asset_data)
                    except Exception as e:
                        validation_errors.append({
                            "type": asset_type,
                            "id": asset_id,
                            "error": str(e)
                        })
            
            # Create zip package
            package_path = os.path.join(
                self.export_dir,
                f"{export_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip"
            )
            
            with zipfile.ZipFile(package_path, 'w', zipfile.ZIP_DEFLATED) as zf:
                # Add manifest
                zf.writestr(
                    "manifest.json",
                    json.dumps(export_data, ensure_ascii=False, indent=2)
                )
                
                # Add any associated files (documents, etc.)
                for asset_type, assets in export_data["assets"].items():
                    for asset in assets:
                        if "files" in asset:
                            for file_info in asset["files"]:
                                if os.path.exists(file_info["path"]):
                                    zf.write(
                                        file_info["path"],
                                        f"files/{asset_type}/{file_info['name']}"
                                    )
            
            # Update migration record
            package_size = os.path.getsize(package_path)
            
            migration.status = MigrationStatus.EXPORTED
            migration.package_path = package_path
            migration.package_size = package_size
            migration.result = {
                "exported_count": sum(len(a) for a in export_data["assets"].values()),
                "validation_errors": validation_errors,
                "duration_seconds": (datetime.now() - start_time).total_seconds()
            }
            
            self.db.commit()
            
            logger.info(f"Exported {migration.result['exported_count']} assets to {package_path}")
            
            return {
                "success": True,
                "migration_id": migration.id,
                "package_path": package_path,
                "package_size": package_size,
                "exported_count": migration.result["exported_count"],
                "validation_errors": validation_errors,
                "duration_seconds": migration.result["duration_seconds"]
            }
            
        except Exception as e:
            migration.status = MigrationStatus.FAILED
            migration.error_message = str(e)
            self.db.commit()
            
            logger.error(f"Export failed: {e}")
            raise
    
    async def import_assets(
        self,
        package_path: str,
        target_env: str = None,
        user_id: Optional[int] = None,
        conflict_strategy: str = "skip",  # skip, replace, rename
        validate_only: bool = False
    ) -> Dict[str, Any]:
        """Import assets from a migration package.
        
        Args:
            package_path: Path to import package
            target_env: Target environment
            user_id: User performing import
            conflict_strategy: How to handle conflicts
            validate_only: Only validate, don't actually import
            
        Returns:
            Import result
        """
        from ..models.agent_extended import AssetMigration, MigrationStatus
        
        start_time = datetime.now()
        
        # Create migration record
        migration = AssetMigration(
            name=f"Import from {os.path.basename(package_path)}",
            migration_type="import",
            status=MigrationStatus.IMPORTING,
            target_env=target_env or os.environ.get("ENV", "development"),
            executed_by=user_id
        )
        self.db.add(migration)
        self.db.commit()
        
        try:
            # Extract and parse package
            with zipfile.ZipFile(package_path, 'r') as zf:
                manifest_data = json.loads(zf.read("manifest.json"))
            
            migration.assets = manifest_data.get("assets", {})
            
            # Validate assets
            validation_results = await self._validate_import(manifest_data, conflict_strategy)
            
            if validate_only:
                migration.status = MigrationStatus.COMPLETED
                migration.result = {
                    "validation_only": True,
                    "validation_results": validation_results
                }
                self.db.commit()
                
                return {
                    "success": True,
                    "validation_only": True,
                    "validation_results": validation_results
                }
            
            # Check for blocking errors
            blocking_errors = [
                v for v in validation_results 
                if v.get("status") == "error" and v.get("blocking")
            ]
            
            if blocking_errors:
                migration.status = MigrationStatus.FAILED
                migration.error_message = f"{len(blocking_errors)} blocking validation errors"
                migration.result = {"validation_results": validation_results}
                self.db.commit()
                
                return {
                    "success": False,
                    "error": "Blocking validation errors",
                    "validation_results": validation_results
                }
            
            # Import assets
            import_results = []
            
            with zipfile.ZipFile(package_path, 'r') as zf:
                for asset_type, assets in manifest_data.get("assets", {}).items():
                    for asset_data in assets:
                        try:
                            result = await self._import_single_asset(
                                asset_type, asset_data, conflict_strategy, zf, user_id
                            )
                            import_results.append({
                                "type": asset_type,
                                "original_id": asset_data.get("id"),
                                "new_id": result.get("id"),
                                "status": "success"
                            })
                        except Exception as e:
                            import_results.append({
                                "type": asset_type,
                                "original_id": asset_data.get("id"),
                                "status": "error",
                                "error": str(e)
                            })
            
            # Update migration record
            success_count = len([r for r in import_results if r["status"] == "success"])
            
            migration.status = MigrationStatus.COMPLETED
            migration.result = {
                "imported_count": success_count,
                "total_count": len(import_results),
                "import_results": import_results,
                "duration_seconds": (datetime.now() - start_time).total_seconds()
            }
            
            self.db.commit()
            
            logger.info(f"Imported {success_count} assets")
            
            return {
                "success": True,
                "migration_id": migration.id,
                "imported_count": success_count,
                "total_count": len(import_results),
                "import_results": import_results,
                "duration_seconds": migration.result["duration_seconds"]
            }
            
        except Exception as e:
            migration.status = MigrationStatus.FAILED
            migration.error_message = str(e)
            self.db.commit()
            
            logger.error(f"Import failed: {e}")
            raise
    
    async def _export_single_asset(
        self,
        asset_type: str,
        asset_id: int,
        include_dependencies: bool
    ) -> Dict[str, Any]:
        """Export a single asset."""
        
        if asset_type == "agent":
            from ..models.agent_config import AgentConfig
            asset = self.db.query(AgentConfig).filter(AgentConfig.id == asset_id).first()
            if not asset:
                raise ValueError(f"Agent {asset_id} not found")
            
            data = asset.to_dict()
            
            # Include knowledge base dependencies
            if include_dependencies and data.get("knowledge_base_ids"):
                data["dependencies"] = {
                    "knowledge_bases": data["knowledge_base_ids"]
                }
            
            return data
            
        elif asset_type == "workflow":
            from ..models.workflow import Workflow
            asset = self.db.query(Workflow).filter(Workflow.id == asset_id).first()
            if not asset:
                raise ValueError(f"Workflow {asset_id} not found")
            
            return asset.to_dict()
            
        elif asset_type == "plugin":
            from ..models.plugin_extended import PluginExtended
            asset = self.db.query(PluginExtended).filter(PluginExtended.id == asset_id).first()
            if not asset:
                raise ValueError(f"Plugin {asset_id} not found")
            
            return asset.to_dict()
            
        elif asset_type == "prompt":
            from ..models.prompt_extended import PromptTemplateExtended
            asset = self.db.query(PromptTemplateExtended).filter(
                PromptTemplateExtended.id == asset_id
            ).first()
            if not asset:
                raise ValueError(f"Prompt {asset_id} not found")
            
            return asset.to_dict()
            
        elif asset_type == "knowledge_base":
            from ..models.knowledge_base import KnowledgeBase
            asset = self.db.query(KnowledgeBase).filter(KnowledgeBase.id == asset_id).first()
            if not asset:
                raise ValueError(f"Knowledge base {asset_id} not found")
            
            data = asset.to_dict()
            data["files"] = []  # Placeholder for document files
            
            return data
            
        elif asset_type == "template":
            from ..models.industry_template import IndustryTemplate
            asset = self.db.query(IndustryTemplate).filter(IndustryTemplate.id == asset_id).first()
            if not asset:
                raise ValueError(f"Template {asset_id} not found")
            
            return asset.to_dict()
        
        raise ValueError(f"Unknown asset type: {asset_type}")
    
    async def _validate_import(
        self,
        manifest_data: Dict[str, Any],
        conflict_strategy: str
    ) -> List[Dict[str, Any]]:
        """Validate import data."""
        results = []
        
        for asset_type, assets in manifest_data.get("assets", {}).items():
            for asset_data in assets:
                validation = {
                    "type": asset_type,
                    "id": asset_data.get("id"),
                    "name": asset_data.get("name"),
                    "status": "ok",
                    "warnings": [],
                    "errors": []
                }
                
                # Check for conflicts
                existing = await self._check_conflict(asset_type, asset_data)
                if existing:
                    if conflict_strategy == "skip":
                        validation["status"] = "warning"
                        validation["warnings"].append(f"Asset already exists, will be skipped")
                    elif conflict_strategy == "replace":
                        validation["status"] = "warning"
                        validation["warnings"].append(f"Asset already exists, will be replaced")
                    elif conflict_strategy == "rename":
                        validation["status"] = "warning"
                        validation["warnings"].append(f"Asset already exists, will be renamed")
                
                # Validate dependencies
                dependencies = asset_data.get("dependencies", {})
                for dep_type, dep_ids in dependencies.items():
                    for dep_id in dep_ids:
                        if not await self._check_dependency_exists(dep_type, dep_id):
                            validation["status"] = "warning"
                            validation["warnings"].append(
                                f"Dependency {dep_type}:{dep_id} not found"
                            )
                
                results.append(validation)
        
        return results
    
    async def _check_conflict(
        self,
        asset_type: str,
        asset_data: Dict[str, Any]
    ) -> Optional[Any]:
        """Check if asset already exists."""
        name = asset_data.get("name")
        
        if asset_type == "agent":
            from ..models.agent_config import AgentConfig
            return self.db.query(AgentConfig).filter(AgentConfig.name == name).first()
        elif asset_type == "workflow":
            from ..models.workflow import Workflow
            return self.db.query(Workflow).filter(Workflow.name == name).first()
        elif asset_type == "plugin":
            from ..models.plugin_extended import PluginExtended
            return self.db.query(PluginExtended).filter(PluginExtended.name == name).first()
        
        return None
    
    async def _check_dependency_exists(
        self,
        dep_type: str,
        dep_id: int
    ) -> bool:
        """Check if dependency exists."""
        if dep_type == "knowledge_bases":
            from ..models.knowledge_base import KnowledgeBase
            return self.db.query(KnowledgeBase).filter(KnowledgeBase.id == dep_id).first() is not None
        return True
    
    async def _import_single_asset(
        self,
        asset_type: str,
        asset_data: Dict[str, Any],
        conflict_strategy: str,
        zip_file: zipfile.ZipFile,
        user_id: Optional[int]
    ) -> Dict[str, Any]:
        """Import a single asset."""
        
        # Check for existing
        existing = await self._check_conflict(asset_type, asset_data)
        
        if existing:
            if conflict_strategy == "skip":
                return {"id": existing.id, "action": "skipped"}
            elif conflict_strategy == "rename":
                asset_data["name"] = f"{asset_data['name']}_imported_{datetime.now().strftime('%Y%m%d')}"
        
        # Remove fields that shouldn't be copied
        for field in ['id', 'created_at', 'updated_at']:
            asset_data.pop(field, None)
        
        # Create new asset
        if asset_type == "agent":
            from ..models.agent_config import AgentConfig
            
            if existing and conflict_strategy == "replace":
                for key, value in asset_data.items():
                    if hasattr(existing, key):
                        setattr(existing, key, value)
                self.db.commit()
                return {"id": existing.id, "action": "replaced"}
            
            new_asset = AgentConfig(**asset_data)
            self.db.add(new_asset)
            self.db.commit()
            return {"id": new_asset.id, "action": "created"}
            
        elif asset_type == "workflow":
            from ..models.workflow import Workflow
            
            if existing and conflict_strategy == "replace":
                for key, value in asset_data.items():
                    if hasattr(existing, key):
                        setattr(existing, key, value)
                self.db.commit()
                return {"id": existing.id, "action": "replaced"}
            
            asset_data["owner_id"] = user_id
            new_asset = Workflow(**asset_data)
            self.db.add(new_asset)
            self.db.commit()
            return {"id": new_asset.id, "action": "created"}
        
        raise ValueError(f"Unknown asset type: {asset_type}")
    
    def cleanup(self):
        """Clean up temporary files."""
        if os.path.exists(self.export_dir):
            shutil.rmtree(self.export_dir)


def get_asset_migration_service(db: Session) -> AssetMigrationService:
    """Factory function for asset migration service."""
    return AssetMigrationService(db)
