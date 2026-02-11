"""Workflow Memory - Persistent memory for workflow execution."""

from typing import Dict, Any, List, Optional
from datetime import datetime
import json
import hashlib


class WorkflowMemory:
    """工作流记忆管理 - 支持工作流记忆能力"""
    
    def __init__(self, db_session=None):
        self.db_session = db_session
        self._memory_cache: Dict[str, Dict[str, Any]] = {}
    
    async def save_memory(self, workflow_id: int, thread_id: str, 
                          memory_data: Dict[str, Any]) -> bool:
        """保存工作流记忆"""
        memory_key = f"{workflow_id}:{thread_id}"
        
        # 添加时间戳
        memory_data["_saved_at"] = datetime.now().isoformat()
        memory_data["_workflow_id"] = workflow_id
        memory_data["_thread_id"] = thread_id
        
        # 保存到缓存
        self._memory_cache[memory_key] = memory_data
        
        # 持久化到数据库
        if self.db_session:
            try:
                from ...models.workflow import WorkflowExecution
                
                # 更新或创建记忆记录
                execution = self.db_session.query(WorkflowExecution).filter(
                    WorkflowExecution.workflow_id == workflow_id,
                    WorkflowExecution.id == int(thread_id) if thread_id.isdigit() else None
                ).first()
                
                if execution:
                    execution.memory_data = memory_data
                    self.db_session.commit()
                    
            except Exception as e:
                pass
        
        return True
    
    async def load_memory(self, workflow_id: int, thread_id: str) -> Optional[Dict[str, Any]]:
        """加载工作流记忆"""
        memory_key = f"{workflow_id}:{thread_id}"
        
        # 先检查缓存
        if memory_key in self._memory_cache:
            return self._memory_cache[memory_key]
        
        # 从数据库加载
        if self.db_session:
            try:
                from ...models.workflow import WorkflowExecution
                
                execution = self.db_session.query(WorkflowExecution).filter(
                    WorkflowExecution.workflow_id == workflow_id,
                    WorkflowExecution.id == int(thread_id) if thread_id.isdigit() else None
                ).first()
                
                if execution and hasattr(execution, 'memory_data'):
                    memory_data = execution.memory_data
                    if memory_data:
                        self._memory_cache[memory_key] = memory_data
                        return memory_data
                        
            except Exception:
                pass
        
        return None
    
    async def clear_memory(self, workflow_id: int, thread_id: str) -> bool:
        """清除工作流记忆"""
        memory_key = f"{workflow_id}:{thread_id}"
        
        if memory_key in self._memory_cache:
            del self._memory_cache[memory_key]
        
        if self.db_session:
            try:
                from ...models.workflow import WorkflowExecution
                
                execution = self.db_session.query(WorkflowExecution).filter(
                    WorkflowExecution.workflow_id == workflow_id,
                    WorkflowExecution.id == int(thread_id) if thread_id.isdigit() else None
                ).first()
                
                if execution and hasattr(execution, 'memory_data'):
                    execution.memory_data = None
                    self.db_session.commit()
                    
            except Exception:
                pass
        
        return True
    
    async def get_conversation_history(self, workflow_id: int, thread_id: str,
                                        limit: int = 10) -> List[Dict[str, Any]]:
        """获取对话历史"""
        memory = await self.load_memory(workflow_id, thread_id)
        
        if memory:
            history = memory.get("conversation_history", [])
            return history[-limit:] if len(history) > limit else history
        
        return []
    
    async def add_to_conversation_history(self, workflow_id: int, thread_id: str,
                                           message: Dict[str, Any]) -> None:
        """添加消息到对话历史"""
        memory = await self.load_memory(workflow_id, thread_id) or {}
        
        if "conversation_history" not in memory:
            memory["conversation_history"] = []
        
        message["timestamp"] = datetime.now().isoformat()
        memory["conversation_history"].append(message)
        
        # 限制历史长度
        max_history = 100
        if len(memory["conversation_history"]) > max_history:
            memory["conversation_history"] = memory["conversation_history"][-max_history:]
        
        await self.save_memory(workflow_id, thread_id, memory)
    
    async def get_variable_history(self, workflow_id: int, thread_id: str,
                                    variable_name: str) -> List[Dict[str, Any]]:
        """获取变量历史值"""
        memory = await self.load_memory(workflow_id, thread_id)
        
        if memory:
            var_history = memory.get("variable_history", {})
            return var_history.get(variable_name, [])
        
        return []
    
    async def track_variable(self, workflow_id: int, thread_id: str,
                              variable_name: str, value: Any) -> None:
        """追踪变量变化"""
        memory = await self.load_memory(workflow_id, thread_id) or {}
        
        if "variable_history" not in memory:
            memory["variable_history"] = {}
        
        if variable_name not in memory["variable_history"]:
            memory["variable_history"][variable_name] = []
        
        memory["variable_history"][variable_name].append({
            "value": value,
            "timestamp": datetime.now().isoformat()
        })
        
        await self.save_memory(workflow_id, thread_id, memory)


class ConversationMemory:
    """对话记忆 - 管理多轮对话上下文"""
    
    def __init__(self, max_turns: int = 10, max_tokens: int = 4000):
        self.max_turns = max_turns
        self.max_tokens = max_tokens
        self._conversations: Dict[str, List[Dict]] = {}
    
    def add_message(self, session_id: str, role: str, content: str) -> None:
        """添加消息"""
        if session_id not in self._conversations:
            self._conversations[session_id] = []
        
        self._conversations[session_id].append({
            "role": role,
            "content": content,
            "timestamp": datetime.now().isoformat()
        })
        
        # 限制对话轮数
        if len(self._conversations[session_id]) > self.max_turns * 2:
            self._conversations[session_id] = self._conversations[session_id][-(self.max_turns * 2):]
    
    def get_messages(self, session_id: str) -> List[Dict]:
        """获取消息"""
        return self._conversations.get(session_id, [])
    
    def get_context(self, session_id: str) -> str:
        """获取对话上下文"""
        messages = self.get_messages(session_id)
        
        context_parts = []
        for msg in messages:
            role_label = "用户" if msg["role"] == "user" else "助手"
            context_parts.append(f"{role_label}: {msg['content']}")
        
        return "\n".join(context_parts)
    
    def clear(self, session_id: str) -> None:
        """清除对话"""
        if session_id in self._conversations:
            del self._conversations[session_id]
    
    def summarize(self, session_id: str, summary: str) -> None:
        """总结并压缩对话历史"""
        if session_id in self._conversations:
            # 保留总结和最近几轮
            recent = self._conversations[session_id][-4:]
            self._conversations[session_id] = [
                {"role": "system", "content": f"对话总结: {summary}", "timestamp": datetime.now().isoformat()}
            ] + recent


class EntityMemory:
    """实体记忆 - 记忆和管理提到的实体"""
    
    def __init__(self):
        self._entities: Dict[str, Dict[str, Any]] = {}
    
    def add_entity(self, session_id: str, entity_type: str, 
                   entity_value: str, metadata: Dict = None) -> None:
        """添加实体"""
        if session_id not in self._entities:
            self._entities[session_id] = {}
        
        entity_key = f"{entity_type}:{entity_value}"
        self._entities[session_id][entity_key] = {
            "type": entity_type,
            "value": entity_value,
            "metadata": metadata or {},
            "mentions": self._entities[session_id].get(entity_key, {}).get("mentions", 0) + 1,
            "last_mentioned": datetime.now().isoformat()
        }
    
    def get_entities(self, session_id: str, entity_type: str = None) -> List[Dict]:
        """获取实体"""
        if session_id not in self._entities:
            return []
        
        entities = list(self._entities[session_id].values())
        
        if entity_type:
            entities = [e for e in entities if e["type"] == entity_type]
        
        return sorted(entities, key=lambda x: x["mentions"], reverse=True)
    
    def get_most_mentioned(self, session_id: str, top_n: int = 5) -> List[Dict]:
        """获取最常提到的实体"""
        entities = self.get_entities(session_id)
        return entities[:top_n]
    
    def clear(self, session_id: str) -> None:
        """清除实体"""
        if session_id in self._entities:
            del self._entities[session_id]


class CacheMemory:
    """缓存记忆 - 用于缓存计算结果"""
    
    def __init__(self, max_size: int = 1000, ttl_seconds: int = 3600):
        self.max_size = max_size
        self.ttl_seconds = ttl_seconds
        self._cache: Dict[str, Dict[str, Any]] = {}
    
    def _generate_key(self, *args, **kwargs) -> str:
        """生成缓存键"""
        key_data = json.dumps({"args": args, "kwargs": kwargs}, sort_keys=True)
        return hashlib.md5(key_data.encode()).hexdigest()
    
    def get(self, key: str) -> Optional[Any]:
        """获取缓存"""
        if key in self._cache:
            entry = self._cache[key]
            
            # 检查是否过期
            created_at = datetime.fromisoformat(entry["created_at"])
            age = (datetime.now() - created_at).total_seconds()
            
            if age < self.ttl_seconds:
                return entry["value"]
            else:
                del self._cache[key]
        
        return None
    
    def set(self, key: str, value: Any) -> None:
        """设置缓存"""
        # 检查大小限制
        if len(self._cache) >= self.max_size:
            # 删除最旧的条目
            oldest_key = min(self._cache.keys(), 
                           key=lambda k: self._cache[k]["created_at"])
            del self._cache[oldest_key]
        
        self._cache[key] = {
            "value": value,
            "created_at": datetime.now().isoformat()
        }
    
    def invalidate(self, key: str) -> None:
        """使缓存失效"""
        if key in self._cache:
            del self._cache[key]
    
    def clear(self) -> None:
        """清除所有缓存"""
        self._cache.clear()
