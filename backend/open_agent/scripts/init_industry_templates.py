"""Initialize industry templates for the platform."""

from sqlalchemy.orm import Session
from ..db.database import get_db_session
from ..models.workflow import Workflow, WorkflowStatus
from ..models.agent_config import AgentConfig
from ..models.prompt_template import PromptTemplate

def init_industry_templates():
    db = get_db_session()
    try:
        # 1. 客服应答模板 (Customer Support)
        if not db.query(Workflow).filter(Workflow.name == "电商智能客服模板").first():
            support_wf = Workflow(
                name="电商智能客服模板",
                description="包含意图识别、知识库检索和个性化回答的电商客服工作流",
                status=WorkflowStatus.PUBLISHED,
                owner_id=1,
                definition={
                    "nodes": [
                        {"id": "start", "type": "start", "position": {"x": 0, "y": 0}},
                        {"id": "intent_1", "type": "intent", "config": {"categories": ["咨询", "投诉", "退货"]}, "position": {"x": 100, "y": 0}},
                        {"id": "kb_1", "type": "knowledge", "config": {"knowledge_base_id": 1}, "position": {"x": 200, "y": -50}},
                        {"id": "llm_1", "type": "llm", "config": {"prompt": "基于上下文回答用户: {context_kb_1}"}, "position": {"x": 300, "y": 0}},
                        {"id": "end", "type": "end", "position": {"x": 400, "y": 0}}
                    ],
                    "connections": [
                        {"from": "start", "to": "intent_1"},
                        {"from": "intent_1", "to": "kb_1", "condition": "variables['intent'] == '咨询'"},
                        {"from": "kb_1", "to": "llm_1"},
                        {"from": "llm_1", "to": "end"}
                    ]
                }
            )
            db.add(support_wf)

        # 2. 研发协同模板 (R&D Copilot)
        if not db.query(AgentConfig).filter(AgentConfig.name == "研发助手模板").first():
            rd_agent = AgentConfig(
                name="研发助手模板",
                description="适配研发代码审查、技术文档查询的 AI 助手",
                config_data={
                    "model_name": "gpt-4o",
                    "temperature": 0.2,
                    "system_message": "你是一个资深研发专家，擅长代码审查和架构设计。",
                    "enabled_tools": ["search", "calculator", "file_processor"]
                },
                is_active=True,
                user_id=1
            )
            db.add(rd_agent)

        db.commit()
    except Exception as e:
        db.rollback()
        print(f"Failed to init templates: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    init_industry_templates()


def get_predefined_templates() -> list:
    """返回可被调用或展示的行业模板元数据（不依赖数据库）。用于 API 展示与前端预览。"""
    return [
        {
            "id": "ecom_support",
            "name": "电商智能客服模板",
            "description": "包含意图识别、知识库检索和个性化回答的电商客服工作流",
            "preview": {
                "nodes": ["start", "intent", "knowledge", "llm", "end"]
            }
        },
        {
            "id": "rd_assistant",
            "name": "研发助手模板",
            "description": "适配研发代码审查、技术文档查询的 AI 助手",
            "preview": {
                "capabilities": ["code_review", "doc_search", "qa"]
            }
        }
    ]
