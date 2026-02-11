"""Iterator and Human Review Nodes - Simplified import references."""

from .loop_node import IteratorNode as IteratorNodeBase, LoopNode
from .subworkflow_node import HumanReviewNode as HumanReviewNodeBase, AgentNode as AgentNodeBase

# Re-export for cleaner imports
class IteratorNode(IteratorNodeBase):
    """迭代器节点"""
    pass

class HumanReviewNode(HumanReviewNodeBase):
    """人工审核节点"""
    pass

class AgentNode(AgentNodeBase):
    """智能体引用节点"""
    pass
