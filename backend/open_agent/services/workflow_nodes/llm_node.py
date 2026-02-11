"""LLM Node - Large Language Model processing node.

Supports:
- Multiple model providers
- Temperature and parameter control
- Streaming responses
- Structured output
"""

from typing import Dict, Any, List, Optional
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
import json
import logging

from .base import BaseNode, NodeResult, NodeContext, NodeStatus

logger = logging.getLogger(__name__)


class LLMNode(BaseNode):
    """LLM processing node for workflow.
    
    Config options:
        model: Model name or config ID
        prompt: Prompt template with variable placeholders
        system_prompt: Optional system message
        temperature: Generation temperature (0-2)
        max_tokens: Maximum output tokens
        output_variable: Variable name for output
        structured_output: Optional JSON schema for structured output
    """
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """Execute LLM inference."""
        config = {**self.config, **context.config}
        
        # Get prompt and resolve variables
        prompt_template = config.get("prompt", "{input}")
        prompt = context.resolve_template(prompt_template)
        
        system_prompt = config.get("system_prompt", "")
        if system_prompt:
            system_prompt = context.resolve_template(system_prompt)
        
        # Get LLM configuration
        from ...core.config import settings
        llm_config = settings.llm.get_current_config()
        
        model = config.get("model", llm_config.get("model", "gpt-4"))
        temperature = config.get("temperature", llm_config.get("temperature", 0.7))
        max_tokens = config.get("max_tokens", 2048)
        
        # Create LLM instance
        llm = ChatOpenAI(
            model=model,
            api_key=llm_config.get("api_key"),
            base_url=llm_config.get("base_url"),
            temperature=temperature,
            max_tokens=max_tokens
        )
        
        # Build messages
        messages = []
        if system_prompt:
            messages.append(SystemMessage(content=system_prompt))
        messages.append(HumanMessage(content=prompt))
        
        # Execute inference
        try:
            response = await llm.ainvoke(messages)
            output_content = response.content
            
            # Handle structured output if schema provided
            structured_schema = config.get("structured_output")
            if structured_schema:
                try:
                    output_content = json.loads(output_content)
                except json.JSONDecodeError:
                    # Try to extract JSON from response
                    import re
                    json_match = re.search(r'\{[\s\S]*\}', output_content)
                    if json_match:
                        output_content = json.loads(json_match.group())
            
            # Output variable
            output_var = config.get("output_variable", f"llm_output_{context.node_id}")
            
            return NodeResult(
                success=True,
                variables={output_var: output_content},
                messages=[response],
                metadata={
                    "model": model,
                    "prompt_tokens": len(prompt) // 4,  # Approximate
                    "output_tokens": len(str(output_content)) // 4
                }
            )
            
        except Exception as e:
            logger.error(f"LLM node error: {str(e)}")
            return NodeResult(
                success=False,
                status=NodeStatus.FAILED,
                error=str(e)
            )
    
    def validate_config(self) -> List[str]:
        errors = []
        if not self.config.get("prompt"):
            errors.append("Prompt template is required")
        return errors
    
    def get_required_inputs(self) -> List[str]:
        # Extract variable names from prompt template
        prompt = self.config.get("prompt", "")
        import re
        return re.findall(r'\{(\w+)\}', prompt)
