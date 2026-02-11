"""Memory Node - Workflow memory management.

Features:
- Conversation-level memory
- Persistent memory
- Auto-summarization
- Context variable management
"""

from typing import Dict, Any, List, Optional
from datetime import datetime
import json
import logging

from .base import BaseNode, NodeResult, NodeContext, NodeStatus

logger = logging.getLogger(__name__)


class MemoryNode(BaseNode):
    """Memory node for conversation and persistent memory.
    
    Config options:
        memory_type: 'conversation', 'persistent', 'summary'
        operation: 'save', 'load', 'clear', 'summarize'
        key: Memory key/namespace
        value_variable: Variable containing value to save
        output_variable: Variable name for loaded value
        ttl_seconds: Time-to-live for memory (persistent)
        max_items: Maximum items to keep (conversation)
        auto_summarize: Auto-summarize when limit reached
    """
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """Execute memory operation."""
        config = {**self.config, **context.config}
        
        memory_type = config.get("memory_type", "conversation")
        operation = config.get("operation", "load")
        key = config.get("key", "default")
        
        # Resolve key if it's a template
        key = context.resolve_template(key)
        
        try:
            if operation == "save":
                return await self._save_memory(context, config, memory_type, key)
            elif operation == "load":
                return await self._load_memory(context, config, memory_type, key)
            elif operation == "clear":
                return await self._clear_memory(context, config, memory_type, key)
            elif operation == "summarize":
                return await self._summarize_memory(context, config, memory_type, key)
            else:
                return NodeResult(
                    success=False,
                    status=NodeStatus.FAILED,
                    error=f"Unknown memory operation: {operation}"
                )
                
        except Exception as e:
            logger.error(f"Memory node error: {str(e)}")
            return NodeResult(
                success=False,
                status=NodeStatus.FAILED,
                error=str(e)
            )
    
    async def _save_memory(
        self,
        context: NodeContext,
        config: Dict[str, Any],
        memory_type: str,
        key: str
    ) -> NodeResult:
        """Save value to memory."""
        value_var = config.get("value_variable", "input")
        value = context.get_variable(value_var)
        
        if value is None:
            return NodeResult(
                success=False,
                status=NodeStatus.FAILED,
                error=f"Value variable '{value_var}' is empty"
            )
        
        # Build memory entry
        entry = {
            "value": value,
            "timestamp": datetime.now().isoformat(),
            "workflow_id": context.workflow_id,
            "node_id": context.node_id
        }
        
        if memory_type == "conversation":
            # Append to conversation memory
            memory_key = f"_memory_conv_{key}"
            existing = context.get_variable(memory_key, [])
            
            max_items = config.get("max_items", 100)
            auto_summarize = config.get("auto_summarize", False)
            
            if len(existing) >= max_items:
                if auto_summarize:
                    # Summarize old entries
                    summary = await self._create_summary(existing[:max_items//2])
                    existing = [{"type": "summary", "value": summary}] + existing[max_items//2:]
                else:
                    existing = existing[-(max_items-1):]
            
            existing.append(entry)
            
            return NodeResult(
                success=True,
                variables={memory_key: existing},
                metadata={"memory_type": memory_type, "operation": "save", "key": key}
            )
            
        elif memory_type == "persistent":
            # Save to persistent storage
            from ...models.workflow import Workflow
            
            memory_key = f"_memory_persist_{key}"
            ttl = config.get("ttl_seconds")
            
            # Store in context (in production, use Redis or DB)
            return NodeResult(
                success=True,
                variables={
                    memory_key: {
                        **entry,
                        "expires_at": (
                            datetime.now().timestamp() + ttl
                            if ttl else None
                        )
                    }
                },
                metadata={"memory_type": memory_type, "operation": "save", "key": key}
            )
            
        elif memory_type == "summary":
            # Create and save summary
            items = context.get_variable(value_var, [])
            summary = await self._create_summary(items)
            
            memory_key = f"_memory_summary_{key}"
            return NodeResult(
                success=True,
                variables={memory_key: summary},
                metadata={"memory_type": memory_type, "operation": "save", "key": key}
            )
        
        return NodeResult(success=True, variables={})
    
    async def _load_memory(
        self,
        context: NodeContext,
        config: Dict[str, Any],
        memory_type: str,
        key: str
    ) -> NodeResult:
        """Load value from memory."""
        output_var = config.get("output_variable", f"memory_{key}")
        
        if memory_type == "conversation":
            memory_key = f"_memory_conv_{key}"
        elif memory_type == "persistent":
            memory_key = f"_memory_persist_{key}"
        elif memory_type == "summary":
            memory_key = f"_memory_summary_{key}"
        else:
            memory_key = f"_memory_{key}"
        
        value = context.get_variable(memory_key)
        
        # Check TTL for persistent memory
        if memory_type == "persistent" and isinstance(value, dict):
            expires_at = value.get("expires_at")
            if expires_at and datetime.now().timestamp() > expires_at:
                value = None  # Expired
        
        return NodeResult(
            success=True,
            variables={
                output_var: value.get("value") if isinstance(value, dict) else value,
                f"{output_var}_raw": value,
                f"{output_var}_exists": value is not None
            },
            metadata={"memory_type": memory_type, "operation": "load", "key": key}
        )
    
    async def _clear_memory(
        self,
        context: NodeContext,
        config: Dict[str, Any],
        memory_type: str,
        key: str
    ) -> NodeResult:
        """Clear memory."""
        if memory_type == "conversation":
            memory_key = f"_memory_conv_{key}"
        elif memory_type == "persistent":
            memory_key = f"_memory_persist_{key}"
        elif memory_type == "summary":
            memory_key = f"_memory_summary_{key}"
        else:
            memory_key = f"_memory_{key}"
        
        return NodeResult(
            success=True,
            variables={memory_key: None},
            metadata={"memory_type": memory_type, "operation": "clear", "key": key}
        )
    
    async def _summarize_memory(
        self,
        context: NodeContext,
        config: Dict[str, Any],
        memory_type: str,
        key: str
    ) -> NodeResult:
        """Summarize memory contents."""
        memory_key = f"_memory_conv_{key}"
        items = context.get_variable(memory_key, [])
        
        if not items:
            return NodeResult(
                success=True,
                variables={f"_memory_summary_{key}": "No conversation history."},
                metadata={"memory_type": memory_type, "operation": "summarize", "key": key}
            )
        
        summary = await self._create_summary(items)
        
        return NodeResult(
            success=True,
            variables={
                f"_memory_summary_{key}": summary,
                f"_memory_conv_{key}": []  # Clear after summarizing
            },
            metadata={
                "memory_type": memory_type,
                "operation": "summarize",
                "key": key,
                "items_summarized": len(items)
            }
        )
    
    async def _create_summary(self, items: List[Dict[str, Any]]) -> str:
        """Create summary of memory items using LLM."""
        from langchain_openai import ChatOpenAI
        from langchain_core.messages import HumanMessage
        from ...core.config import settings
        
        llm_config = settings.llm.get_current_config()
        
        llm = ChatOpenAI(
            model=llm_config.get("model", "gpt-4"),
            api_key=llm_config.get("api_key"),
            base_url=llm_config.get("base_url"),
            temperature=0.3
        )
        
        # Format items for summarization
        items_text = "\n".join([
            f"[{item.get('timestamp', 'N/A')}] {json.dumps(item.get('value', ''), ensure_ascii=False)}"
            for item in items if isinstance(item, dict)
        ])
        
        prompt = f"""请将以下对话/记录内容总结为简洁的摘要，保留关键信息：

{items_text}

请用中文回复摘要："""
        
        response = await llm.ainvoke([HumanMessage(content=prompt)])
        return response.content
    
    def validate_config(self) -> List[str]:
        errors = []
        operation = self.config.get("operation", "load")
        
        if operation == "save" and not self.config.get("value_variable"):
            errors.append("Value variable is required for save operation")
        
        return errors
