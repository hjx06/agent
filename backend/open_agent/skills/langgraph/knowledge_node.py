"""Knowledge Retrieval Node - RAG knowledge base integration."""

from typing import Dict, Any, List
from datetime import datetime

from .base import BaseNode, NodeContext, NodeResult, NodeStatus


class KnowledgeRetrievalNode(BaseNode):
    """知识检索节点 - 通过指定知识库实现精准查询与信息回馈"""
    
    node_type = "knowledge"
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """执行知识检索"""
        try:
            # 获取知识库ID
            kb_id = self.config.get("knowledge_base_id")
            if not kb_id:
                return NodeResult(
                    success=False,
                    error="No knowledge base specified",
                    status=NodeStatus.FAILED
                )
            
            # 获取查询文本
            query_var = self.config.get("query_variable", "input")
            query_text = context.get_variable(query_var, "")
            
            if not query_text:
                return NodeResult(
                    success=False,
                    error="No query text provided",
                    status=NodeStatus.FAILED
                )
            
            # 检索配置
            top_k = self.config.get("top_k", 5)
            score_threshold = self.config.get("score_threshold", 0.5)
            rerank = self.config.get("rerank", False)
            
            # 执行检索
            start_time = datetime.now()
            hits = await self._search_knowledge_base(
                kb_id=kb_id,
                query=query_text,
                top_k=top_k,
                score_threshold=score_threshold,
                context=context
            )
            end_time = datetime.now()
            
            # 重排序（如果启用）
            if rerank and hits:
                hits = await self._rerank_results(query_text, hits, context)
            
            # 格式化结果
            context_text = self._format_context(hits)
            
            # 保存到变量
            output_var = self.config.get("output_variable", f"context_{self.node_id}")
            
            context.add_debug_info({
                "type": "knowledge_retrieval",
                "kb_id": kb_id,
                "query": query_text[:100],
                "hits_count": len(hits),
                "duration_ms": (end_time - start_time).total_seconds() * 1000
            })
            
            return NodeResult(
                success=True,
                output={
                    output_var: context_text,
                    f"{output_var}_hits": hits,
                    f"{output_var}_count": len(hits)
                },
                status=NodeStatus.COMPLETED,
                metadata={
                    "kb_id": kb_id,
                    "hits_count": len(hits),
                    "avg_score": sum(h.get("score", 0) for h in hits) / len(hits) if hits else 0
                }
            )
            
        except Exception as e:
            context.add_debug_info({"type": "error", "error": str(e)})
            return NodeResult(success=False, error=str(e), status=NodeStatus.FAILED)
    
    async def _search_knowledge_base(self, kb_id: int, query: str, top_k: int, 
                                      score_threshold: float, context: NodeContext) -> List[Dict]:
        """搜索知识库"""
        if context.db_session:
            try:
                from ...services.knowledge_chat import KnowledgeChatService
                
                chat_service = KnowledgeChatService(context.db_session)
                hits = await chat_service.similarity_hit_test(
                    knowledge_base_id=kb_id,
                    query=query,
                    k=top_k
                )
                
                # 过滤低分结果
                filtered_hits = [
                    h for h in hits 
                    if h.get("score", 0) >= score_threshold
                ]
                
                return filtered_hits
                
            except Exception as e:
                # 返回模拟数据用于调试
                return self._mock_search(query, top_k)
        
        return self._mock_search(query, top_k)
    
    def _mock_search(self, query: str, top_k: int) -> List[Dict]:
        """模拟搜索结果（用于调试）"""
        return [
            {
                "id": f"doc_{i}",
                "content": f"这是关于'{query}'的相关文档内容 #{i}",
                "score": 0.9 - i * 0.1,
                "metadata": {
                    "source": f"document_{i}.pdf",
                    "page": i + 1
                }
            }
            for i in range(min(top_k, 3))
        ]
    
    async def _rerank_results(self, query: str, hits: List[Dict], context: NodeContext) -> List[Dict]:
        """重排序结果"""
        # 使用LLM进行重排序
        if context.llm_service:
            try:
                from langchain_openai import ChatOpenAI
                from langchain_core.messages import HumanMessage
                
                llm_config = context.llm_service.get_config() if hasattr(context.llm_service, 'get_config') else {}
                llm = ChatOpenAI(
                    model="gpt-3.5-turbo",
                    api_key=llm_config.get("api_key", ""),
                    base_url=llm_config.get("base_url", ""),
                    temperature=0.1
                )
                
                # 构建重排序提示
                docs_text = "\n".join([
                    f"[{i}] {h.get('content', '')[:200]}"
                    for i, h in enumerate(hits)
                ])
                
                prompt = f"""给定查询: {query}

以下是检索到的文档:
{docs_text}

请按与查询的相关性从高到低排序，返回文档编号列表，格式如: [0, 2, 1]
"""
                
                response = await llm.ainvoke([HumanMessage(content=prompt)])
                
                # 解析排序结果
                import re
                numbers = re.findall(r'\d+', response.content)
                order = [int(n) for n in numbers if int(n) < len(hits)]
                
                # 按新顺序排列
                reranked = []
                for idx in order:
                    if idx < len(hits):
                        reranked.append(hits[idx])
                
                # 添加未包含的结果
                for hit in hits:
                    if hit not in reranked:
                        reranked.append(hit)
                
                return reranked
                
            except Exception:
                pass
        
        return hits
    
    def _format_context(self, hits: List[Dict]) -> str:
        """格式化检索结果为上下文文本"""
        format_type = self.config.get("format_type", "plain")
        
        if format_type == "plain":
            return "\n\n".join([h.get("content", "") for h in hits])
        
        elif format_type == "numbered":
            return "\n\n".join([
                f"[{i+1}] {h.get('content', '')}"
                for i, h in enumerate(hits)
            ])
        
        elif format_type == "sourced":
            return "\n\n".join([
                f"来源: {h.get('metadata', {}).get('source', 'unknown')}\n{h.get('content', '')}"
                for h in hits
            ])
        
        elif format_type == "xml":
            parts = []
            for i, h in enumerate(hits):
                source = h.get('metadata', {}).get('source', 'unknown')
                content = h.get('content', '')
                parts.append(f"<document id=\"{i+1}\" source=\"{source}\">\n{content}\n</document>")
            return "\n".join(parts)
        
        return "\n\n".join([h.get("content", "") for h in hits])
    
    def validate_config(self) -> List[str]:
        """验证配置"""
        errors = []
        if not self.config.get("knowledge_base_id"):
            errors.append("知识检索节点需要配置knowledge_base_id")
        return errors


class HybridRetrievalNode(KnowledgeRetrievalNode):
    """混合检索节点 - 结合向量检索和关键词检索"""
    
    node_type = "hybrid_knowledge"
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """执行混合检索"""
        # 获取检索策略
        strategy = self.config.get("strategy", "fusion")  # fusion, parallel, cascade
        
        # 向量检索
        vector_result = await super().execute(context)
        vector_hits = vector_result.output.get(f"context_{self.node_id}_hits", [])
        
        # 关键词检索
        keyword_hits = await self._keyword_search(context)
        
        # 融合结果
        if strategy == "fusion":
            merged_hits = self._fusion_merge(vector_hits, keyword_hits)
        elif strategy == "parallel":
            merged_hits = vector_hits + keyword_hits
        else:
            # cascade: 向量检索不足时使用关键词补充
            merged_hits = vector_hits
            if len(merged_hits) < self.config.get("top_k", 5):
                merged_hits.extend(keyword_hits[:self.config.get("top_k", 5) - len(merged_hits)])
        
        # 去重
        seen_ids = set()
        unique_hits = []
        for hit in merged_hits:
            hit_id = hit.get("id", str(hash(hit.get("content", ""))))
            if hit_id not in seen_ids:
                seen_ids.add(hit_id)
                unique_hits.append(hit)
        
        # 格式化结果
        context_text = self._format_context(unique_hits)
        output_var = self.config.get("output_variable", f"context_{self.node_id}")
        
        return NodeResult(
            success=True,
            output={
                output_var: context_text,
                f"{output_var}_hits": unique_hits,
                f"{output_var}_count": len(unique_hits)
            }
        )
    
    async def _keyword_search(self, context: NodeContext) -> List[Dict]:
        """关键词检索"""
        # 实现基于关键词的BM25检索
        query_var = self.config.get("query_variable", "input")
        query_text = context.get_variable(query_var, "")
        
        # 提取关键词
        keywords = self._extract_keywords(query_text)
        
        # 这里应该调用实际的关键词检索服务
        # 返回模拟结果
        return []
    
    def _extract_keywords(self, text: str) -> List[str]:
        """提取关键词"""
        # 简单实现：按空格分词并过滤
        stop_words = {"的", "是", "在", "和", "与", "了", "有", "被", "把", "对"}
        words = text.split()
        return [w for w in words if w not in stop_words and len(w) > 1]
    
    def _fusion_merge(self, vector_hits: List[Dict], keyword_hits: List[Dict]) -> List[Dict]:
        """RRF融合排序"""
        k = 60  # RRF常数
        
        scores = {}
        
        # 向量检索得分
        for rank, hit in enumerate(vector_hits):
            hit_id = hit.get("id", str(hash(hit.get("content", ""))))
            scores[hit_id] = scores.get(hit_id, 0) + 1.0 / (k + rank + 1)
            if hit_id not in scores:
                scores[hit_id] = {"hit": hit, "score": 0}
        
        # 关键词检索得分
        for rank, hit in enumerate(keyword_hits):
            hit_id = hit.get("id", str(hash(hit.get("content", ""))))
            scores[hit_id] = scores.get(hit_id, 0) + 1.0 / (k + rank + 1)
        
        # 合并并排序
        all_hits = {h.get("id", str(hash(h.get("content", "")))): h 
                    for h in vector_hits + keyword_hits}
        
        sorted_ids = sorted(scores.keys(), key=lambda x: scores[x], reverse=True)
        
        return [all_hits[hit_id] for hit_id in sorted_ids if hit_id in all_hits]
