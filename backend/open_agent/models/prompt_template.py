from sqlalchemy import Column, String, Text, Integer, JSON, ForeignKey
from ..db.base import BaseModel

class PromptTemplate(BaseModel):
    """提示词模板模型，支持版本控制和变量定义"""
    __tablename__ = "prompt_templates"

    name = Column(String(100), unique=True, index=True)
    content = Column(Text)
    version = Column(Integer, default=1)
    
    # 变量定义，如 [{"name": "context", "type": "string"}]
    variables = Column(JSON, default=[])
    
    # 标签/分类
    tags = Column(JSON, default=[])
    
    # 用于对比的历史版本 ID 或父 ID
    parent_id = Column(Integer, ForeignKey("prompt_templates.id"), nullable=True)
