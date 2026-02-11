"""Version Manager Service - Agent version control and rollback.

Features:
- Multi-version management
- Quick version switching
- Rollback capability
- Version comparison
"""

from typing import Dict, Any, List, Optional
from datetime import datetime
from sqlalchemy.orm import Session
import json
import logging

logger = logging.getLogger(__name__)


class VersionManagerService:
    """Service for managing agent versions."""
    
    def __init__(self, db: Session):
        self.db = db
    
    async def create_version(
        self,
        agent_id: int,
        version_label: Optional[str] = None,
        change_log: Optional[str] = None,
        user_id: Optional[int] = None,
        auto_publish: bool = False
    ) -> Dict[str, Any]:
        """Create a new version of agent configuration.
        
        Args:
            agent_id: Agent configuration ID
            version_label: Human-readable version label
            change_log: Description of changes
            user_id: User creating the version
            auto_publish: Whether to publish immediately
            
        Returns:
            Created version info
        """
        from ..models.agent_config import AgentConfig
        from ..models.agent_extended import AgentVersion
        
        # Get current agent config
        agent = self.db.query(AgentConfig).filter(AgentConfig.id == agent_id).first()
        if not agent:
            raise ValueError(f"Agent {agent_id} not found")
        
        # Get next version number
        latest_version = self.db.query(AgentVersion).filter(
            AgentVersion.agent_id == agent_id
        ).order_by(AgentVersion.version.desc()).first()
        
        next_version = (latest_version.version + 1) if latest_version else 1
        
        # Create snapshot of current config
        snapshot = agent.to_dict()
        del snapshot['id']
        del snapshot['created_at']
        del snapshot['updated_at']
        
        # Create version record
        version = AgentVersion(
            agent_id=agent_id,
            version=next_version,
            version_label=version_label or f"v{next_version}.0.0",
            snapshot=snapshot,
            change_log=change_log,
            is_published=auto_publish,
            created_by=user_id
        )
        
        self.db.add(version)
        
        # Update agent version
        agent.version = next_version
        if version_label:
            agent.version_label = version_label
        
        self.db.commit()
        self.db.refresh(version)
        
        logger.info(f"Created version {next_version} for agent {agent_id}")
        
        return version.to_dict()
    
    async def get_versions(
        self,
        agent_id: int,
        page: int = 1,
        page_size: int = 20
    ) -> Dict[str, Any]:
        """Get version history for an agent.
        
        Args:
            agent_id: Agent ID
            page: Page number
            page_size: Items per page
            
        Returns:
            Paginated version list
        """
        from ..models.agent_extended import AgentVersion
        
        query = self.db.query(AgentVersion).filter(
            AgentVersion.agent_id == agent_id
        ).order_by(AgentVersion.version.desc())
        
        total = query.count()
        versions = query.offset((page - 1) * page_size).limit(page_size).all()
        
        return {
            "items": [v.to_dict() for v in versions],
            "total": total,
            "page": page,
            "page_size": page_size
        }
    
    async def get_version(self, version_id: int) -> Dict[str, Any]:
        """Get specific version details."""
        from ..models.agent_extended import AgentVersion
        
        version = self.db.query(AgentVersion).filter(
            AgentVersion.id == version_id
        ).first()
        
        if not version:
            raise ValueError(f"Version {version_id} not found")
        
        return version.to_dict()
    
    async def rollback_to_version(
        self,
        agent_id: int,
        target_version: int,
        create_backup: bool = True,
        user_id: Optional[int] = None,
        reason: Optional[str] = None
    ) -> Dict[str, Any]:
        """Rollback agent to a previous version.
        
        Args:
            agent_id: Agent ID
            target_version: Version number to rollback to
            create_backup: Create backup before rollback
            user_id: User performing rollback
            reason: Reason for rollback
            
        Returns:
            Rollback result
        """
        from ..models.agent_config import AgentConfig
        from ..models.agent_extended import AgentVersion
        
        # Get target version
        target = self.db.query(AgentVersion).filter(
            AgentVersion.agent_id == agent_id,
            AgentVersion.version == target_version
        ).first()
        
        if not target:
            raise ValueError(f"Version {target_version} not found for agent {agent_id}")
        
        # Get current agent
        agent = self.db.query(AgentConfig).filter(AgentConfig.id == agent_id).first()
        if not agent:
            raise ValueError(f"Agent {agent_id} not found")
        
        # Create backup if requested
        backup_version = None
        if create_backup:
            backup_version = await self.create_version(
                agent_id=agent_id,
                version_label=f"backup-before-rollback-to-v{target_version}",
                change_log=f"Automatic backup before rollback to version {target_version}. Reason: {reason}",
                user_id=user_id
            )
        
        # Apply snapshot to agent
        snapshot = target.snapshot
        
        for key, value in snapshot.items():
            if hasattr(agent, key):
                setattr(agent, key, value)
        
        agent.version = target_version
        agent.version_label = target.version_label
        
        self.db.commit()
        
        logger.info(f"Rolled back agent {agent_id} to version {target_version}")
        
        return {
            "success": True,
            "agent_id": agent_id,
            "rolled_back_to": target_version,
            "backup_version": backup_version,
            "reason": reason
        }
    
    async def compare_versions(
        self,
        agent_id: int,
        version_a: int,
        version_b: int
    ) -> Dict[str, Any]:
        """Compare two versions of an agent.
        
        Args:
            agent_id: Agent ID
            version_a: First version number
            version_b: Second version number
            
        Returns:
            Comparison result with differences
        """
        from ..models.agent_extended import AgentVersion
        
        v_a = self.db.query(AgentVersion).filter(
            AgentVersion.agent_id == agent_id,
            AgentVersion.version == version_a
        ).first()
        
        v_b = self.db.query(AgentVersion).filter(
            AgentVersion.agent_id == agent_id,
            AgentVersion.version == version_b
        ).first()
        
        if not v_a or not v_b:
            raise ValueError("One or both versions not found")
        
        snapshot_a = v_a.snapshot
        snapshot_b = v_b.snapshot
        
        # Find differences
        differences = []
        all_keys = set(snapshot_a.keys()) | set(snapshot_b.keys())
        
        for key in all_keys:
            val_a = snapshot_a.get(key)
            val_b = snapshot_b.get(key)
            
            if val_a != val_b:
                differences.append({
                    "field": key,
                    f"version_{version_a}": val_a,
                    f"version_{version_b}": val_b
                })
        
        return {
            "agent_id": agent_id,
            "version_a": {
                "version": version_a,
                "label": v_a.version_label,
                "created_at": v_a.created_at
            },
            "version_b": {
                "version": version_b,
                "label": v_b.version_label,
                "created_at": v_b.created_at
            },
            "differences": differences,
            "total_changes": len(differences)
        }
    
    async def publish_version(
        self,
        version_id: int,
        user_id: Optional[int] = None
    ) -> Dict[str, Any]:
        """Publish a version (mark as production-ready).
        
        Args:
            version_id: Version ID to publish
            user_id: User publishing
            
        Returns:
            Updated version info
        """
        from ..models.agent_extended import AgentVersion
        from ..models.agent_config import AgentConfig
        
        version = self.db.query(AgentVersion).filter(
            AgentVersion.id == version_id
        ).first()
        
        if not version:
            raise ValueError(f"Version {version_id} not found")
        
        # Unpublish other versions
        self.db.query(AgentVersion).filter(
            AgentVersion.agent_id == version.agent_id,
            AgentVersion.is_published == True
        ).update({"is_published": False})
        
        # Publish this version
        version.is_published = True
        
        # Update agent to use this version
        agent = self.db.query(AgentConfig).filter(
            AgentConfig.id == version.agent_id
        ).first()
        
        if agent:
            agent.is_published = True
            agent.version = version.version
            agent.version_label = version.version_label
        
        self.db.commit()
        
        logger.info(f"Published version {version_id}")
        
        return version.to_dict()


def get_version_manager(db: Session) -> VersionManagerService:
    """Factory function for version manager."""
    return VersionManagerService(db)
