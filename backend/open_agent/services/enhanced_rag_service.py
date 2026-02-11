"""Enhanced RAG Knowledge Base Service using LangGraph.

原生 RAG 知识库增强服务：支持文档上传构建知识库、知识文档命中测试、
三种切片入库策略、多格式文档解析。
"""

import os
import json
import hashlib
from typing import Dict, Any, List, Optional, Annotated, TypedDict, AsyncGenerator
from datetime import datetime
from enum import Enum
from pydantic import BaseModel, Field
from langchain_core.messages import HumanMessage, AIMessage, BaseMessage
from langchain.chat_models import init_chat_model
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from sqlalchemy.orm import Session
from sqlalchemy import Column, Integer, String, Text, JSON, Boolean, Float, ForeignKey

from ..models.knowledge_base import KnowledgeChunk
from ..core.config import get_settings
from ..utils.logger import get_logger
from .document_processor import get_document_processor
from .embedding_factory import EmbeddingFactory
import numpy as np

logger = get_logger("rag_knowledge_service")


# ==================== 枚举定义 ====================

class ChunkStrategy(str, Enum):
    """切片策略"""
    RECURSIVE = "recursive"  # 递归字符切片（推荐）
    CHARACTER = "character"  # 简单字符切片
    TOKEN = "token"  # Token 切片
    SEMANTIC = "semantic"  # 语义切片（基于 LLM）


class DocumentFormat(str, Enum):
    """支持的文档格式"""
    PDF = "pdf"
    DOCX = "docx"
    TXT = "txt"
    MD = "md"
    PPTX = "pptx"
    XLSX = "xlsx"
    CSV = "csv"
    HTML = "html"
    JSON = "json"


class ChunkConfig(BaseModel):
    """切片配置"""
    strategy: ChunkStrategy = ChunkStrategy.RECURSIVE
    chunk_size: int = 1000
    chunk_overlap: int = 200
    separators: List[str] = Field(default_factory=lambda: ["\n\n", "\n", "。", "！", "？", " "])


class HitTestResult(BaseModel):
    """命中测试结果"""
    query: str
    total_hits: int
    hits: List[Dict[str, Any]]
    search_time_ms: float
    embedding_model: str


class DocumentParseResult(BaseModel):
    """文档解析结果"""
    document_id: int
    file_name: str
    file_type: str
    total_pages: Optional[int] = None
    total_chunks: int
    total_chars: int
    parse_time_ms: float
    strategy_used: ChunkStrategy
    preview_chunks: List[Dict[str, Any]] = Field(default_factory=list)


# ==================== 状态定义 ====================

class RAGPipelineState(TypedDict):
    """RAG 管道状态"""
    messages: Annotated[List[BaseMessage], add_messages]
    query: str
    knowledge_base_id: int
    retrieved_chunks: List[Dict[str, Any]]
    reranked_chunks: List[Dict[str, Any]]
    generated_answer: str
    sources: List[Dict[str, Any]]
    confidence_score: float


# ==================== 服务实现 ====================

class EnhancedRAGService:
    """增强的 RAG 知识库服务
    
    功能：
    1. 多格式文档解析
    2. 三种切片策略
    3. 知识文档命中测试
    4. 语义搜索与重排序
    5. RAG 问答生成
    """
    
    def __init__(self, db: Session):
        self.db = db
        self.settings = get_settings()
        self.doc_processor = get_document_processor()
        self._init_model()
        self._build_rag_graph()
    
    def _init_model(self):
        """初始化 LLM"""
        llm_config = self.settings.llm.get_current_config()
        self.model = init_chat_model(
            model=llm_config['model'],
            model_provider='openai',
            temperature=0.3,
            max_tokens=2048,
            base_url=llm_config['base_url'],
            api_key=llm_config['api_key']
        )
    
    # ==================== 文档处理 ====================
    
    def get_supported_formats(self) -> List[Dict[str, Any]]:
        """获取支持的文档格式列表"""
        return [
            {"format": "pdf", "extension": ".pdf", "description": "PDF 文档", "max_size_mb": 50},
            {"format": "docx", "extension": ".docx", "description": "Word 文档", "max_size_mb": 30},
            {"format": "txt", "extension": ".txt", "description": "纯文本文件", "max_size_mb": 10},
            {"format": "md", "extension": ".md", "description": "Markdown 文档", "max_size_mb": 10},
            {"format": "pptx", "extension": ".pptx", "description": "PowerPoint 演示文稿", "max_size_mb": 50},
            {"format": "xlsx", "extension": ".xlsx", "description": "Excel 表格", "max_size_mb": 30},
            {"format": "csv", "extension": ".csv", "description": "CSV 数据文件", "max_size_mb": 20},
            {"format": "html", "extension": ".html", "description": "HTML 网页", "max_size_mb": 10},
            {"format": "json", "extension": ".json", "description": "JSON 数据文件", "max_size_mb": 20}
        ]
    
    async def parse_document(
        self,
        file_path: str,
        knowledge_base_id: Optional[int] = None,
        document_id: Optional[int] = None,
        chunk_strategy: Optional[str] = None,
        chunk_size: Optional[int] = None,
        chunk_overlap: Optional[int] = None,
        config: ChunkConfig = None
    ) -> DocumentParseResult:
        """解析文档并生成切片
        
        Args:
            file_path: 文件路径
            knowledge_base_id: 知识库 ID
            document_id: 文档 ID
            config: 切片配置
            
        Returns:
            解析结果
        """
        # Build effective chunk config from explicit params or provided config
        if config is None:
            strategy_enum = ChunkStrategy.RECURSIVE
            if chunk_strategy:
                try:
                    strategy_enum = ChunkStrategy(chunk_strategy)
                except Exception:
                    strategy_enum = ChunkStrategy.RECURSIVE

            config = ChunkConfig(
                strategy=strategy_enum,
                chunk_size=chunk_size or 1000,
                chunk_overlap=chunk_overlap or 200
            )
        else:
            # Allow overrides from explicit parameters
            if chunk_strategy:
                try:
                    config.strategy = ChunkStrategy(chunk_strategy)
                except Exception:
                    pass
            if chunk_size:
                config.chunk_size = chunk_size
            if chunk_overlap:
                config.chunk_overlap = chunk_overlap
        start_time = datetime.now()
        
        # 获取文件信息
        file_name = os.path.basename(file_path)
        file_ext = os.path.splitext(file_path)[1].lower().replace(".", "")
        
        try:
            # If caller didn't provide knowledge_base_id/document_id, raise error
            if knowledge_base_id is None or document_id is None:
                raise ValueError("knowledge_base_id and document_id are required for parse_document")
            # 根据策略选择处理方式
            if config.strategy == ChunkStrategy.SEMANTIC:
                chunks = await self._semantic_chunk(file_path, config)
            else:
                # 使用现有的文档处理器
                self.doc_processor.chunk_size = config.chunk_size
                self.doc_processor.chunk_overlap = config.chunk_overlap

                result = self.doc_processor.process_document(
                    document_id=document_id,
                    file_path=file_path,
                    knowledge_base_id=knowledge_base_id,
                    strategy=config.strategy.value
                )

                # DocumentProcessor writes chunk metadata to JSON and in-memory store.
                # Read back the chunks from processor for persisting to DB.
                chunks = self.doc_processor.get_document_chunks(knowledge_base_id, document_id)
            
            # 保存切片到数据库
            saved_chunks = []
            for idx, chunk in enumerate(chunks):
                content = chunk.get("content", "") if isinstance(chunk, dict) else str(chunk)
                content_hash = hashlib.md5(content.encode()).hexdigest()
                
                kb_chunk = KnowledgeChunk(
                    knowledge_base_id=knowledge_base_id,
                    document_id=document_id,
                    content=content,
                    content_hash=content_hash,
                    chunk_index=idx,
                    page_number=chunk.get("page_number") if isinstance(chunk, dict) else None,
                    char_count=len(content),
                    metadata=chunk.get("metadata", {}) if isinstance(chunk, dict) else {}
                )
                self.db.add(kb_chunk)
                saved_chunks.append({
                    "index": idx,
                    "content": content[:200] + "..." if len(content) > 200 else content,
                    "char_count": len(content)
                })
            
            self.db.commit()
            
            parse_time = (datetime.now() - start_time).total_seconds() * 1000
            total_chars = sum(len(c.get("content", "") if isinstance(c, dict) else str(c)) for c in chunks)
            
            return DocumentParseResult(
                document_id=document_id,
                file_name=file_name,
                file_type=file_ext,
                total_chunks=len(chunks),
                total_chars=total_chars,
                parse_time_ms=parse_time,
                strategy_used=config.strategy,
                preview_chunks=saved_chunks[:5]  # 预览前5个切片
            )
            
        except Exception as e:
            logger.error(f"Document parsing failed: {e}", exc_info=True)
            raise
    
    async def _semantic_chunk(self, file_path: str, config: ChunkConfig) -> List[Dict[str, Any]]:
        """基于语义的智能切片"""
        # 先用递归策略做初步切片
        documents = self.doc_processor.load_document(file_path)
        initial_chunks = self.doc_processor.split_documents(documents, strategy="recursive")

        # 尝试使用 embedding 聚类/相似度来合并句子以形成语义块
        try:
            embeddings_client = EmbeddingFactory.create_embeddings()
        except Exception as e:
            logger.warning(f"Failed to create embeddings client, falling back to recursive: {e}")
            return [
                {"content": getattr(c, 'page_content', '') or getattr(c, 'content', ''),
                 "metadata": getattr(c, 'metadata', {})}
                for c in initial_chunks
            ]

        semantic_chunks: List[Dict[str, Any]] = []

        for chunk in initial_chunks:
            content = getattr(chunk, 'page_content', '') or getattr(chunk, 'content', '')
            metadata = getattr(chunk, 'metadata', {})

            # 对短文本直接使用原始块
            if not content or len(content) < int(config.chunk_size * 0.5):
                semantic_chunks.append({"content": content, "metadata": metadata})
                continue

            # 将块拆成句子候选（简单按标点和换行拆分）
            import re
            sentences = [s.strip() for s in re.split(r"(?<=[。！？!?\.\n])\s*", content) if s.strip()]
            if len(sentences) <= 1:
                semantic_chunks.append({"content": content, "metadata": metadata})
                continue

            # 计算每句的 embedding（同步调用放到线程池中）
            try:
                loop = __import__('asyncio').get_event_loop()
                embed_fn = getattr(embeddings_client, 'aembed_documents', None)
                if embed_fn and getattr(embed_fn, '__call__', False):
                    sentence_embeddings = await embed_fn(sentences)
                else:
                    # 同步接口
                    sentence_embeddings = await loop.run_in_executor(None, embeddings_client.embed_documents, sentences)
            except Exception as e:
                logger.warning(f"Embedding generation failed for semantic chunking: {e}")
                semantic_chunks.append({"content": content, "metadata": metadata})
                continue

            # 使用贪心合并：对相邻句子采用与当前组语义质心相似度阈值判断是否合并
            def cosine(a, b):
                a = np.array(a, dtype=float)
                b = np.array(b, dtype=float)
                na = np.linalg.norm(a)
                nb = np.linalg.norm(b)
                if na == 0 or nb == 0:
                    return 0.0
                return float(np.dot(a, b) / (na * nb))

            threshold = 0.72
            current_sentences = []
            current_vectors = []
            current_len = 0

            for sent, vec in zip(sentences, sentence_embeddings):
                sent_len = len(sent)
                if not current_sentences:
                    current_sentences = [sent]
                    current_vectors = [vec]
                    current_len = sent_len
                    continue

                # 计算当前组的质心
                centroid = np.mean(np.array(current_vectors, dtype=float), axis=0)
                sim = cosine(vec, centroid)

                if sim >= threshold and (current_len + sent_len) <= int(config.chunk_size * 1.2):
                    current_sentences.append(sent)
                    current_vectors.append(vec)
                    current_len += sent_len
                else:
                    # 结束当前组，写入 semantic_chunks
                    semantic_chunks.append({"content": ''.join(current_sentences), "metadata": metadata})
                    current_sentences = [sent]
                    current_vectors = [vec]
                    current_len = sent_len

            # 写入最后一组
            if current_sentences:
                semantic_chunks.append({"content": ''.join(current_sentences), "metadata": metadata})

        return semantic_chunks
    
    # ==================== 命中测试 ====================
    
    async def hit_test(
        self,
        knowledge_base_id: int,
        query: str,
        top_k: int = 10,
        threshold: float = 0.5
    ) -> HitTestResult:
        """知识文档命中测试
        
        Args:
            knowledge_base_id: 知识库 ID
            query: 测试查询
            top_k: 返回数量
            threshold: 相似度阈值
            
        Returns:
            命中测试结果
        """
        start_time = datetime.now()
        
        # 获取知识库中的所有切片
        chunks = self.db.query(KnowledgeChunk).filter(
            KnowledgeChunk.knowledge_base_id == knowledge_base_id
        ).all()
        
        if not chunks:
            return HitTestResult(
                query=query,
                total_hits=0,
                hits=[],
                search_time_ms=0,
                embedding_model="none"
            )
        
        # 简单的关键词匹配 + 模拟语义搜索
        # 实际项目中应该使用向量数据库进行真正的语义搜索
        hits = []
        query_lower = query.lower()
        query_keywords = set(query_lower.split())
        
        for chunk in chunks:
            content_lower = chunk.content.lower()
            
            # 计算简单的匹配分数
            keyword_matches = sum(1 for kw in query_keywords if kw in content_lower)
            base_score = keyword_matches / len(query_keywords) if query_keywords else 0
            
            # 添加位置权重（关键词出现在开头得分更高）
            position_bonus = 0.1 if any(content_lower.startswith(kw) for kw in query_keywords) else 0
            
            score = min(base_score + position_bonus, 1.0)
            
            if score >= threshold:
                hits.append({
                    "chunk_id": chunk.id,
                    "content": chunk.content[:500] + "..." if len(chunk.content) > 500 else chunk.content,
                    "score": round(score, 4),
                    "page_number": chunk.page_number,
                    "document_id": chunk.document_id,
                    "char_count": chunk.char_count,
                    "metadata": chunk.metadata or {}
                })
        
        # 按分数排序
        hits.sort(key=lambda x: x["score"], reverse=True)
        hits = hits[:top_k]
        
        search_time = (datetime.now() - start_time).total_seconds() * 1000
        
        return HitTestResult(
            query=query,
            total_hits=len(hits),
            hits=hits,
            search_time_ms=search_time,
            embedding_model="keyword_match"  # 实际应返回使用的 embedding 模型
        )
    
    async def batch_hit_test(
        self,
        knowledge_base_id: int,
        queries: List[str],
        top_k: int = 5
    ) -> List[HitTestResult]:
        """批量命中测试"""
        results = []
        for query in queries:
            result = await self.hit_test(knowledge_base_id, query, top_k)
            results.append(result)
        return results
    
    # ==================== RAG 问答 ====================
    
    def _build_rag_graph(self):
        """构建 RAG 问答的 LangGraph 工作流"""
        
        def retrieve_chunks(state: RAGPipelineState) -> Dict[str, Any]:
            """检索相关文档块"""
            query = state.get("query", "")
            kb_id = state.get("knowledge_base_id")
            
            # 获取切片
            chunks = self.db.query(KnowledgeChunk).filter(
                KnowledgeChunk.knowledge_base_id == kb_id
            ).all()
            
            # 简单匹配（实际应使用向量搜索）
            query_lower = query.lower()
            scored_chunks = []
            
            for chunk in chunks:
                content_lower = chunk.content.lower()
                score = sum(1 for word in query_lower.split() if word in content_lower)
                if score > 0:
                    scored_chunks.append({
                        "id": chunk.id,
                        "content": chunk.content,
                        "score": score,
                        "document_id": chunk.document_id,
                        "page_number": chunk.page_number
                    })
            
            scored_chunks.sort(key=lambda x: x["score"], reverse=True)
            
            return {
                "retrieved_chunks": scored_chunks[:10],
                "messages": [AIMessage(content=f"检索到 {len(scored_chunks)} 个相关文档块")]
            }
        
        def rerank_chunks(state: RAGPipelineState) -> Dict[str, Any]:
            """重排序文档块"""
            chunks = state.get("retrieved_chunks", [])
            query = state.get("query", "")
            
            # 使用 LLM 进行重排序评分
            # 简化实现：直接使用原始分数
            reranked = chunks[:5]  # 取 top 5
            
            return {
                "reranked_chunks": reranked
            }
        
        def generate_answer(state: RAGPipelineState) -> Dict[str, Any]:
            """生成回答"""
            query = state.get("query", "")
            chunks = state.get("reranked_chunks", [])
            
            if not chunks:
                return {
                    "generated_answer": "抱歉，在知识库中未找到相关信息。",
                    "confidence_score": 0.0,
                    "sources": []
                }
            
            # 构建上下文
            context = "\n\n".join([
                f"[来源 {i+1}] {c['content'][:500]}"
                for i, c in enumerate(chunks)
            ])
            
            prompt = f"""基于以下知识库内容回答用户问题。
如果知识库中没有相关信息，请诚实说明。

知识库内容：
{context}

用户问题：{query}

请提供准确、专业的回答："""
            
            try:
                response = self.model.invoke([HumanMessage(content=prompt)])
                answer = response.content
                
                # 计算置信度（简化）
                confidence = min(len(chunks) / 5, 1.0) * 0.8
                
                sources = [
                    {"document_id": c.get("document_id"), "page_number": c.get("page_number")}
                    for c in chunks
                ]
                
                return {
                    "generated_answer": answer,
                    "confidence_score": confidence,
                    "sources": sources,
                    "messages": [AIMessage(content=answer)]
                }
                
            except Exception as e:
                logger.error(f"Answer generation failed: {e}")
                return {
                    "generated_answer": f"生成回答时出错: {str(e)}",
                    "confidence_score": 0.0,
                    "sources": []
                }
        
        # 构建图
        graph = StateGraph(RAGPipelineState)
        
        graph.add_node("retrieve", retrieve_chunks)
        graph.add_node("rerank", rerank_chunks)
        graph.add_node("generate", generate_answer)
        
        graph.add_edge(START, "retrieve")
        graph.add_edge("retrieve", "rerank")
        graph.add_edge("rerank", "generate")
        graph.add_edge("generate", END)
        
        self.rag_graph = graph.compile()
    
    async def rag_query(
        self,
        knowledge_base_id: int,
        query: str
    ) -> Dict[str, Any]:
        """执行 RAG 问答
        
        Args:
            knowledge_base_id: 知识库 ID
            query: 用户问题
            
        Returns:
            问答结果
        """
        initial_state = {
            "messages": [HumanMessage(content=query)],
            "query": query,
            "knowledge_base_id": knowledge_base_id,
            "retrieved_chunks": [],
            "reranked_chunks": [],
            "generated_answer": "",
            "sources": [],
            "confidence_score": 0.0
        }
        
        try:
            result = await self.rag_graph.ainvoke(initial_state)
            
            return {
                "success": True,
                "query": query,
                "answer": result.get("generated_answer", ""),
                "confidence": result.get("confidence_score", 0.0),
                "sources": result.get("sources", []),
                "chunks_used": len(result.get("reranked_chunks", []))
            }
        except Exception as e:
            logger.error(f"RAG query failed: {e}", exc_info=True)
            return {
                "success": False,
                "error": str(e),
                "query": query
            }
    
    async def rag_query_stream(
        self,
        knowledge_base_id: int,
        query: str
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """流式 RAG 问答"""
        try:
            yield {"type": "status", "message": "正在检索相关文档...", "done": False}
            
            # 检索
            chunks = self.db.query(KnowledgeChunk).filter(
                KnowledgeChunk.knowledge_base_id == knowledge_base_id
            ).all()
            
            query_lower = query.lower()
            scored_chunks = []
            
            for chunk in chunks:
                content_lower = chunk.content.lower()
                score = sum(1 for word in query_lower.split() if word in content_lower)
                if score > 0:
                    scored_chunks.append({
                        "content": chunk.content,
                        "score": score,
                        "document_id": chunk.document_id
                    })
            
            scored_chunks.sort(key=lambda x: x["score"], reverse=True)
            top_chunks = scored_chunks[:5]
            
            yield {
                "type": "retrieval", 
                "message": f"找到 {len(top_chunks)} 个相关文档块",
                "chunks": len(top_chunks),
                "done": False
            }
            
            if not top_chunks:
                yield {
                    "type": "response",
                    "content": "抱歉，在知识库中未找到相关信息。",
                    "done": True
                }
                return
            
            # 生成回答
            context = "\n\n".join([c['content'][:500] for c in top_chunks])
            prompt = f"""基于以下知识库内容回答用户问题：

{context}

问题：{query}

回答："""
            
            yield {"type": "status", "message": "正在生成回答...", "done": False}
            
            response = await self.model.ainvoke([HumanMessage(content=prompt)])
            
            yield {
                "type": "response",
                "content": response.content,
                "sources": [{"document_id": c.get("document_id")} for c in top_chunks],
                "done": True
            }
            
        except Exception as e:
            logger.error(f"RAG stream query failed: {e}")
            yield {
                "type": "error",
                "message": str(e),
                "done": True
            }
    
    # ==================== 切片管理 ====================
    
    def get_chunks(
        self,
        knowledge_base_id: int,
        document_id: Optional[int] = None,
        page: int = 1,
        page_size: int = 20
    ) -> Dict[str, Any]:
        """获取知识库切片列表"""
        query = self.db.query(KnowledgeChunk).filter(
            KnowledgeChunk.knowledge_base_id == knowledge_base_id
        )
        
        if document_id:
            query = query.filter(KnowledgeChunk.document_id == document_id)
        
        total = query.count()
        offset = (page - 1) * page_size
        
        chunks = query.offset(offset).limit(page_size).all()
        
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "items": [
                {
                    "id": c.id,
                    "content": c.content[:200] + "..." if len(c.content) > 200 else c.content,
                    "full_content": c.content,
                    "chunk_index": c.chunk_index,
                    "page_number": c.page_number,
                    "char_count": c.char_count,
                    "document_id": c.document_id
                }
                for c in chunks
            ]
        }
    
    def delete_chunk(self, chunk_id: int) -> bool:
        """删除单个切片"""
        chunk = self.db.query(KnowledgeChunk).filter(
            KnowledgeChunk.id == chunk_id
        ).first()
        
        if chunk:
            self.db.delete(chunk)
            self.db.commit()
            return True
        return False
    
    def update_chunk(self, chunk_id: int, content: str) -> Optional[KnowledgeChunk]:
        """更新切片内容"""
        chunk = self.db.query(KnowledgeChunk).filter(
            KnowledgeChunk.id == chunk_id
        ).first()
        
        if chunk:
            chunk.content = content
            chunk.content_hash = hashlib.md5(content.encode()).hexdigest()
            chunk.char_count = len(content)
            self.db.commit()
            self.db.refresh(chunk)
            return chunk
        return None
    
    def get_chunk_statistics(self, knowledge_base_id: int) -> Dict[str, Any]:
        """获取切片统计信息"""
        from sqlalchemy import func
        
        stats = self.db.query(
            func.count(KnowledgeChunk.id).label("total_chunks"),
            func.sum(KnowledgeChunk.char_count).label("total_chars"),
            func.avg(KnowledgeChunk.char_count).label("avg_chunk_size"),
            func.max(KnowledgeChunk.char_count).label("max_chunk_size"),
            func.min(KnowledgeChunk.char_count).label("min_chunk_size")
        ).filter(
            KnowledgeChunk.knowledge_base_id == knowledge_base_id
        ).first()
        
        return {
            "total_chunks": stats[0] or 0,
            "total_chars": stats[1] or 0,
            "avg_chunk_size": round(stats[2] or 0, 2),
            "max_chunk_size": stats[3] or 0,
            "min_chunk_size": stats[4] or 0
        }


def get_enhanced_rag_service(db: Session, agent_id: Optional[int] = None) -> EnhancedRAGService:
    """获取增强 RAG 服务实例"""
    _ = agent_id
    return EnhancedRAGService(db)
