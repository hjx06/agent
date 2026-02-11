"""Workflow nodes module - LangGraph node implementations.

Based on LangGraph best practices from skills:
- langgraph: StateGraph, reducers, conditional routing
- langgraph-agents: Multi-agent coordination, supervisor pattern
- langgraph-workflows: Node types, workflow patterns

Node types supported:
- LLM Node: Large model processing
- Intent Node: Intent classification (95%+ accuracy)
- Knowledge Node: RAG retrieval
- Questioner Node: Human-in-the-loop interaction
- Code Node: Python code execution
- Plugin Node: HTTP API integration
- MCP Node: MCP service calls
- Condition Node: Branching logic
- Loop Node: Iteration control
- Aggregator Node: Variable aggregation
- Parallel Node: Parallel execution
- SubWorkflow Node: Nested workflows
- Memory Node: Conversation memory
- Guardrail Node: Parameter extraction & validation
"""

from .base import BaseNode, NodeResult, NodeContext
from .llm_node import LLMNode
from .intent_node import IntentClassificationNode
from .knowledge_node import KnowledgeRetrievalNode
from .questioner_node import QuestionerNode
from .code_node import CodeExecutionNode
from .plugin_node import PluginNode
from .mcp_node import MCPNode
from .condition_node import ConditionNode
from .loop_node import LoopNode
from .aggregator_node import AggregatorNode
from .parallel_node import ParallelNode
from .subworkflow_node import SubWorkflowNode
from .memory_node import MemoryNode
from .guardrail_node import GuardrailNode

__all__ = [
    'BaseNode',
    'NodeResult',
    'NodeContext',
    'LLMNode',
    'IntentClassificationNode',
    'KnowledgeRetrievalNode',
    'QuestionerNode',
    'CodeExecutionNode',
    'PluginNode',
    'MCPNode',
    'ConditionNode',
    'LoopNode',
    'AggregatorNode',
    'ParallelNode',
    'SubWorkflowNode',
    'MemoryNode',
    'GuardrailNode',
]
