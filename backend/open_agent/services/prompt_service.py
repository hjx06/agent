"""Prompt management service."""

import logging
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from datetime import datetime

from ..models.llm_config import LLMConfig
from ..utils.logger import get_logger

logger = get_logger("prompt_service")

from ..models.prompt_template import PromptTemplate

class PromptService:
    """Service for managing prompts, templates, and evaluations."""
    
    def __init__(self, db: Session):
        self.db = db

    def get_prompt_templates(self, category: Optional[str] = None) -> List[PromptTemplate]:
        """Get all prompt templates from DB."""
        query = self.db.query(PromptTemplate)
        if category:
            # Assuming category is stored in tags for now
            query = query.filter(PromptTemplate.tags.contains([category]))
        return query.all()

    def create_prompt(self, name: str, content: str, variables: List[Dict] = None, tags: List[str] = None) -> PromptTemplate:
        """Create a new prompt template."""
        prompt = PromptTemplate(
            name=name,
            content=content,
            variables=variables or [],
            tags=tags or []
        )
        self.db.add(prompt)
        self.db.commit()
        self.db.refresh(prompt)
        return prompt

    def update_prompt(self, prompt_id: int, content: str) -> PromptTemplate:
        """Update prompt and increment version (basic versioning)."""
        prompt = self.db.query(PromptTemplate).filter(PromptTemplate.id == prompt_id).first()
        if prompt:
            # Create a clone as history if we wanted full versioning, 
            # but for now just increment version field and update content.
            prompt.version += 1
            prompt.content = content
            self.db.commit()
            self.db.refresh(prompt)
        return prompt

    async def compare_prompts(self, prompt_ids: List[int], input_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Compare multiple prompts by executing them with the same input."""
        results = []
        prompts = self.db.query(PromptTemplate).filter(PromptTemplate.id.in_(prompt_ids)).all()
        
        from .llm_service import LLMService
        llm_service = LLMService()
        
        for p in prompts:
            # Simple variable replacement
            content = p.content
            for k, v in input_data.items():
                content = content.replace(f"{{{k}}}", str(v))
            
            response = await llm_service.chat_completion(
                messages=[{"role": "user", "content": content}]
            )
            results.append({
                "prompt_id": p.id,
                "prompt_name": p.name,
                "content": content,
                "response": response.get("content"),
                "version": p.version
            })
        return results
