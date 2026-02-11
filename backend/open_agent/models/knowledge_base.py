"""Knowledge base models."""

from sqlalchemy import Column, String, Integer, ForeignKey, Text, Boolean, JSON, Float
from sqlalchemy.orm import relationship

from ..db.base import BaseModel


class KnowledgeBase(BaseModel):
    """Knowledge base model."""
    
    __tablename__ = "knowledge_bases"
    
    name = Column(String(100), unique=False, index=True, nullable=False)
    description = Column(Text, nullable=True)
    embedding_model = Column(String(100), nullable=False, default="sentence-transformers/all-MiniLM-L6-v2")
    chunk_size = Column(Integer, nullable=False, default=1000)
    chunk_overlap = Column(Integer, nullable=False, default=200)
    is_active = Column(Boolean, default=True, nullable=False)
    
    # Vector database settings
    vector_db_type = Column(String(50), nullable=False, default="chroma")
    collection_name = Column(String(100), nullable=True)  # For vector DB collection
    
    # Relationships removed to eliminate foreign key constraints
    
    def __repr__(self):
        return f"<KnowledgeBase(id={self.id}, name='{self.name}')>"
    
    @property
    def document_count(self):
        """Get the number of documents in this knowledge base."""
        return len(self.documents)
    
    @property
    def active_document_count(self):
        """Get the number of active documents in this knowledge base."""
        return len([doc for doc in self.documents if doc.is_processed])


class Document(BaseModel):
    """Document model."""
    
    __tablename__ = "documents"
    
    knowledge_base_id = Column(Integer, nullable=False)  # Removed ForeignKey("knowledge_bases.id")
    filename = Column(String(255), nullable=False)
    original_filename = Column(String(255), nullable=False)
    file_path = Column(String(500), nullable=False)
    file_size = Column(Integer, nullable=False)  # in bytes
    file_type = Column(String(50), nullable=False)  # .pdf, .txt, .docx, etc.
    mime_type = Column(String(100), nullable=True)
    
    # Processing status
    is_processed = Column(Boolean, default=False, nullable=False)
    processing_error = Column(Text, nullable=True)
    
    # Content and metadata
    content = Column(Text, nullable=True)  # Extracted text content
    doc_metadata = Column(JSON, nullable=True)  # Additional metadata
    
    # Chunking information
    chunk_count = Column(Integer, default=0, nullable=False)
    
    # Embedding information
    embedding_model = Column(String(100), nullable=True)
    vector_ids = Column(JSON, nullable=True)  # Store vector database IDs for chunks
    
    # Relationships removed to eliminate foreign key constraints
    
    def __repr__(self):
        return f"<Document(id={self.id}, filename='{self.filename}', kb_id={self.knowledge_base_id})>"
    
    @property
    def file_size_mb(self):
        """Get file size in MB."""
        return round(self.file_size / (1024 * 1024), 2)
    
    @property
    def is_text_file(self):
        """Check if document is a text file."""
        return self.file_type.lower() in ['.txt', '.md', '.csv']
    
    @property
    def is_pdf_file(self):
        """Check if document is a PDF file."""
        return self.file_type.lower() == '.pdf'
    
    @property
    def is_office_file(self):
        """Check if document is an Office file."""
        return self.file_type.lower() in ['.docx', '.xlsx', '.pptx']


class KnowledgeChunk(BaseModel):
    """Knowledge chunk model for RAG.
    
    存储文档分块后的内容和向量嵌入信息。
    """
    
    __tablename__ = "knowledge_chunks"
    
    # 关联信息
    knowledge_base_id = Column(Integer, nullable=False, index=True)
    document_id = Column(Integer, nullable=False, index=True)
    
    # 分块内容
    content = Column(Text, nullable=False)
    content_hash = Column(String(64), nullable=False, index=True)  # SHA-256 hash
    
    # 分块元数据
    chunk_index = Column(Integer, nullable=False)  # 分块序号
    chunk_size = Column(Integer, nullable=False)  # 字符数
    start_position = Column(Integer, nullable=True)  # 在原文中的起始位置
    end_position = Column(Integer, nullable=True)  # 在原文中的结束位置
    
    # 分块策略信息
    chunk_strategy = Column(String(50), nullable=True)  # recursive, character, token, semantic
    overlap = Column(Integer, default=0)  # 重叠字符数
    
    # 嵌入向量信息
    embedding_model = Column(String(100), nullable=True)
    embedding_dimension = Column(Integer, nullable=True)
    vector_id = Column(String(100), nullable=True, index=True)  # 向量数据库中的 ID
    
    # 元数据
    chunk_metadata = Column(JSON, nullable=True)  # 额外的分块元数据
    
    # 状态
    is_active = Column(Boolean, default=True, nullable=False)
    
    def __repr__(self):
        return f"<KnowledgeChunk(id={self.id}, doc_id={self.document_id}, index={self.chunk_index})>"
    
    def to_dict(self):
        """转换为字典"""
        return {
            "id": self.id,
            "knowledge_base_id": self.knowledge_base_id,
            "document_id": self.document_id,
            "content": self.content,
            "chunk_index": self.chunk_index,
            "chunk_size": self.chunk_size,
            "chunk_strategy": self.chunk_strategy,
            "vector_id": self.vector_id,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class ConversationStarter(BaseModel):
    """Conversation starter configuration model.
    
    存储 Agent 的开场白和推荐问题配置。
    """
    
    __tablename__ = "conversation_starters"
    
    id = Column(Integer, primary_key=True, index=True)
    # 关联 Agent
    agent_config_id = Column(Integer, nullable=False, index=True, unique=True)
    
    # 开场白配置
    opening_message = Column(Text, nullable=True)
    opening_style = Column(String(50), default="friendly")  # friendly, professional, casual, formal
    
    # 推荐问题
    suggested_questions = Column(JSON, nullable=True)  # List[Dict]
    
    # 上下文变量（用于动态生成）
    context_variables = Column(JSON, nullable=True)  # Dict[str, Any]
    
    # 场景标签
    scene_tags = Column(JSON, nullable=True)  # List[str]
    
    # 智能生成设置
    auto_generate = Column(Boolean, default=False)
    generation_prompt = Column(Text, nullable=True)
    
    # 状态
    is_active = Column(Boolean, default=True, nullable=False)
    
    def __repr__(self):
        return f"<ConversationStarter(id={self.id}, agent_id={self.agent_config_id})>"
    
    def to_dict(self):
        """转换为字典"""
        return {
            "id": self.id,
            "agent_config_id": self.agent_config_id,
            "opening_message": self.opening_message,
            "opening_style": self.opening_style,
            "suggested_questions": self.suggested_questions or [],
            "context_variables": self.context_variables or {},
            "scene_tags": self.scene_tags or [],
            "auto_generate": self.auto_generate,
            "generation_prompt": self.generation_prompt,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }