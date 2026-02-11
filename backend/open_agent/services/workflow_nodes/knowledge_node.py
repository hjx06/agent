"""Knowledge Retrieval Node - RAG-based knowledge base query.

Features:
- Multiple knowledge bases support
- Configurable similarity threshold
- Document hit testing
- Multiple chunking strategies
"""

from typing import Dict, Any, List, Optional
import logging

from .base import BaseNode, NodeResult, NodeContext, NodeStatus

logger = logging.getLogger(__name__)


class KnowledgeRetrievalNode(BaseNode):
    """Knowledge retrieval node for RAG.
    
    Config options:
        knowledge_base_id: ID of knowledge base to query
        query_variable: Variable containing search query
        top_k: Number of results to return
        score_threshold: Minimum similarity score
        output_variable: Variable name for results
        include_metadata: Include document metadata
        rerank: Apply reranking
    """
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """Execute knowledge retrieval."""
        config = {**self.config, **context.config}
        
        # Get query
        query_var = config.get("query_variable", "input")
        query = context.get_variable(query_var, "")
        
        if not query:
            return NodeResult(
                success=False,
                status=NodeStatus.FAILED,
                error=f"Query variable '{query_var}' is empty"
            )
        
        kb_id = config.get("knowledge_base_id")
        if not kb_id:
            return NodeResult(
                success=False,
                status=NodeStatus.FAILED,
                error="Knowledge base ID is required"
            )
        
        top_k = config.get("top_k", 5)
        score_threshold = config.get("score_threshold", 0.5)
        include_metadata = config.get("include_metadata", True)
        rerank = config.get("rerank", False)
        
        try:
            # Import knowledge chat service
            from ..knowledge_chat import KnowledgeChatService
            
            kb_service = KnowledgeChatService(context.db_session)
            
            # Perform similarity search
            hits = await kb_service.similarity_hit_test(
                knowledge_base_id=kb_id,
                query=query,
                k=top_k,
                score_threshold=score_threshold
            )
            
            # Apply reranking if enabled
            if rerank and len(hits) > 1:
                hits = await self._rerank_results(query, hits)
            
            # Format results
            formatted_hits = []
            context_text = ""
            
            for hit in hits:
                formatted_hit = {
                    "content": hit.get("content", ""),
                    "score": hit.get("score", 0),
                }
                
                if include_metadata:
                    formatted_hit["metadata"] = hit.get("metadata", {})
                    formatted_hit["document_id"] = hit.get("document_id")
                    formatted_hit["chunk_index"] = hit.get("chunk_index")
                
                formatted_hits.append(formatted_hit)
                context_text += hit.get("content", "") + "\n\n"
            
            output_var = config.get("output_variable", "knowledge_context")
            
            return NodeResult(
                success=True,
                variables={
                    output_var: context_text.strip(),
                    f"{output_var}_hits": formatted_hits,
                    f"{output_var}_count": len(formatted_hits)
                },
                metadata={
                    "knowledge_base_id": kb_id,
                    "query": query,
                    "hits_count": len(formatted_hits),
                    "top_score": hits[0].get("score", 0) if hits else 0
                }
            )
            
        except Exception as e:
            logger.error(f"Knowledge retrieval error: {str(e)}")
            return NodeResult(
                success=False,
                status=NodeStatus.FAILED,
                error=str(e)
            )
    
    async def _rerank_results(
        self, 
        query: str, 
        results: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Rerank results using LLM.
        
        Args:
            query: Original query
            results: List of search results
            
        Returns:
            Reranked results
        """
        from langchain_openai import ChatOpenAI
        from langchain_core.messages import HumanMessage
        from ...core.config import settings
        import json
        
        llm_config = settings.llm.get_current_config()
        
        llm = ChatOpenAI(
            model=llm_config.get("model", "gpt-4"),
            api_key=llm_config.get("api_key"),
            base_url=llm_config.get("base_url"),
            temperature=0.1
        )
        
        # Build reranking prompt
        docs_text = "\n\n".join([
            f"[Doc {i+1}]: {r['content'][:500]}"
            for i, r in enumerate(results)
        ])
        
        prompt = f"""根据查询相关性对以下文档重新排序。

查询: {query}

文档:
{docs_text}

请返回按相关性从高到低排序的文档编号列表（JSON格式）:
{{"ranking": [1, 3, 2, ...]}}
"""
        
        try:
            response = await llm.ainvoke([HumanMessage(content=prompt)])
            ranking_data = json.loads(response.content)
            ranking = ranking_data.get("ranking", list(range(1, len(results) + 1)))
            
            # Reorder results
            reranked = []
            for idx in ranking:
                if 1 <= idx <= len(results):
                    reranked.append(results[idx - 1])
            
            # Add any missing results
            for i, r in enumerate(results):
                if r not in reranked:
                    reranked.append(r)
            
            return reranked
            
        except Exception as e:
            logger.warning(f"Reranking failed, returning original order: {e}")
            return results
    
    def validate_config(self) -> List[str]:
        errors = []
        if not self.config.get("knowledge_base_id"):
            errors.append("Knowledge base ID is required")
        return errors


class KnowledgeHitTestService:
    """Service for knowledge base hit testing.
    
    Supports testing document retrieval quality.
    """
    
    def __init__(self, db_session=None):
        self.db = db_session
    
    async def run_hit_test(
        self,
        knowledge_base_id: int,
        test_queries: List[Dict[str, Any]],
        top_k: int = 5
    ) -> Dict[str, Any]:
        """Run hit test on knowledge base.
        
        Args:
            knowledge_base_id: Knowledge base ID
            test_queries: List of test queries with expected docs
            top_k: Number of results per query
            
        Returns:
            Hit test results with metrics
        """
        from ..knowledge_chat import KnowledgeChatService
        
        kb_service = KnowledgeChatService(self.db)
        
        results = []
        total_hits = 0
        total_expected = 0
        
        for test in test_queries:
            query = test.get("query", "")
            expected_docs = test.get("expected_docs", [])
            
            hits = await kb_service.similarity_hit_test(
                knowledge_base_id=knowledge_base_id,
                query=query,
                k=top_k
            )
            
            # Calculate metrics
            hit_doc_ids = [h.get("document_id") for h in hits]
            matched = [doc_id for doc_id in expected_docs if doc_id in hit_doc_ids]
            
            results.append({
                "query": query,
                "expected": expected_docs,
                "actual_hits": hit_doc_ids,
                "matched": matched,
                "precision": len(matched) / len(hits) if hits else 0,
                "recall": len(matched) / len(expected_docs) if expected_docs else 1
            })
            
            total_hits += len(matched)
            total_expected += len(expected_docs)
        
        return {
            "results": results,
            "overall_recall": total_hits / total_expected if total_expected > 0 else 0,
            "avg_precision": sum(r["precision"] for r in results) / len(results) if results else 0,
            "test_count": len(test_queries)
        }
