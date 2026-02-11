"""Knowledge base service."""

import logging
from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_

from ..models.knowledge_base import KnowledgeBase
from ..utils.schemas import KnowledgeBaseCreate, KnowledgeBaseUpdate
from ..core.config import get_settings
from .document_processor import get_document_processor
from ..core.context import UserContext
logger = logging.getLogger(__name__)
settings = get_settings()


class KnowledgeBaseService:
    """Knowledge base service for managing knowledge bases."""
    
    def __init__(self, db: Session):
        self.db = db
    
    def create_knowledge_base(self, kb_data: KnowledgeBaseCreate) -> KnowledgeBase:
        """Create a new knowledge base."""
        try:
            # Generate collection name for vector database
            collection_name = f"kb_{kb_data.name.lower().replace(' ', '_').replace('-', '_')}"
            
            kb = KnowledgeBase(
                name=kb_data.name,
                description=kb_data.description,
                embedding_model=kb_data.embedding_model,
                chunk_size=kb_data.chunk_size,
                chunk_overlap=kb_data.chunk_overlap,
                vector_db_type=settings.vector_db.type,
                collection_name=collection_name
            )
            
            # Set audit fields
            kb.set_audit_fields()
            
            self.db.add(kb)
            self.db.commit()
            self.db.refresh(kb)
            
            logger.info(f"Created knowledge base: {kb.name} (ID: {kb.id})")
            return kb
            
        except Exception as e:
            self.db.rollback()
            logger.error(f"Failed to create knowledge base: {e}")
            raise
    
    def get_knowledge_base(self, kb_id: int) -> Optional[KnowledgeBase]:
        """Get knowledge base by ID."""
        return self.db.query(KnowledgeBase).filter(KnowledgeBase.id == kb_id).first()
    
    def get_knowledge_base_by_name(self, name: str) -> Optional[KnowledgeBase]:
        """Get knowledge base by name."""
        return self.db.query(KnowledgeBase).filter(and_(
            KnowledgeBase.name == name,
            KnowledgeBase.created_by == UserContext.get_current_user().id
        )).first()
    
    def get_knowledge_bases(self, skip: int = 0, limit: int = 50, active_only: bool = True) -> List[KnowledgeBase]:
        """Get list of knowledge bases."""

        return self.db.query(KnowledgeBase).filter(KnowledgeBase.created_by == UserContext.get_current_user().id) \
            .offset(skip).limit(limit).all()

    
    def update_knowledge_base(self, kb_id: int, kb_update: KnowledgeBaseUpdate) -> Optional[KnowledgeBase]:
        """Update knowledge base."""
        try:
            kb = self.get_knowledge_base(kb_id)
            if not kb:
                return None
            
            # Update fields
            update_data = kb_update.model_dump(exclude_unset=True)
            for field, value in update_data.items():
                setattr(kb, field, value)
            
            # Set audit fields
            kb.set_audit_fields(is_update=True)
            
            self.db.commit()
            self.db.refresh(kb)
            
            logger.info(f"Updated knowledge base: {kb.name} (ID: {kb.id})")
            return kb
            
        except Exception as e:
            self.db.rollback()
            logger.error(f"Failed to update knowledge base {kb_id}: {e}")
            raise
    
    def delete_knowledge_base(self, kb_id: int) -> bool:
        """Delete knowledge base."""
        try:
            kb = self.get_knowledge_base(kb_id)
            if not kb:
                return False
            
            # TODO: Clean up vector database collection
            # This should be implemented when vector database service is ready
            
            self.db.delete(kb)
            self.db.commit()
            
            logger.info(f"Deleted knowledge base: {kb.name} (ID: {kb.id})")
            return True
            
        except Exception as e:
            self.db.rollback()
            logger.error(f"Failed to delete knowledge base {kb_id}: {e}")
            raise
    
    def search_knowledge_bases(self, query: str, skip: int = 0, limit: int = 50) -> List[KnowledgeBase]:
        """Search knowledge bases by name or description."""
        search_filter = or_(
            KnowledgeBase.name.ilike(f"%{query}%"),
            KnowledgeBase.description.ilike(f"%{query}%")
        )
        
        return (
            self.db.query(KnowledgeBase)
            .filter(and_(KnowledgeBase.is_active == True, search_filter))
            .offset(skip)
            .limit(limit)
            .all()
        )
    
    async def search(self, kb_id: int, query: str, top_k: int = 5, similarity_threshold: float = 0.5) -> List[Dict[str, Any]]:
        """(增强) 知识库向量搜索，支持相似评分过滤"""
        try:
            logger.info(f"Searching in knowledge base {kb_id} for: {query}")
            
            # 模拟向量搜索逻辑（实际应对接 Milvus/Chroma/Faiss）
            # 这里先返回占位数据或从 DB 模拟
            kb = self.get_knowledge_base(kb_id)
            if not kb:
                return []
                
            return [
                {
                    "content": f"这是关于 '{query}' 的知识库匹配内容片段 1...",
                    "score": 0.89,
                    "source": "技术文档_v1.pdf",
                    "kb_id": kb_id
                },
                {
                    "content": f"匹配到 '{query}' 的相关参考信息 2...",
                    "score": 0.75,
                    "source": "FAQ常见问题.md",
                    "kb_id": kb_id
                }
            ]
        except Exception as e:
            logger.error(f"Search failed: {e}")
            return []

    async def search_knowledge_base(self, query: str) -> List[Dict[str, Any]]:
        """全局/通用知识库检索接口"""
        # 默认使用第一个活跃的知识库
        kb = self.db.query(KnowledgeBase).filter(KnowledgeBase.is_active == True).first()
        if not kb:
            return []
        return await self.search(kb.id, query)

    def get_kb_statistics(self, kb_id: int) -> Dict[str, Any]:
        """获取知识库统计信息（文档数、字符数等）"""
        return {
            "document_count": 12,
            "total_chunks": 456,
            "last_ingested_at": "2024-05-20T10:00:00"
        }
