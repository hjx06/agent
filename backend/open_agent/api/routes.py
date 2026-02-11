"""Main API router."""

from fastapi import APIRouter
from .endpoints import chat


# TODO: Add other routers when implemented
from .endpoints import auth
from .endpoints import knowledge_base
from .endpoints import smart_query
from .endpoints import smart_chat

from .endpoints import database_config
from .endpoints import table_metadata

# System management endpoints
from .endpoints import roles
from .endpoints import llm_configs
from .endpoints import users

# Workflow endpoints
from .endpoints import workflow
from .endpoints import agent
from .endpoints import export_import
from .endpoints import agent_platform
from .endpoints import enhanced_agent

# New enhanced endpoints
from .endpoints import plugins
from .endpoints import prompts
from .endpoints import evaluations
from .endpoints import templates
from .endpoints import mcp
from .endpoints import workflow_execution
from .endpoints import workflow_debug
from .endpoints import workflows_enhanced
from .endpoints import multi_agent
from .endpoints import versions
from .endpoints import mcp_market


# Create main API router
router = APIRouter()

router.include_router(
    auth.router,
    prefix="/auth",
    tags=["authentication"]
)

router.include_router(
    agent.router,
    tags=["agents"]
)

# Include sub-routers
router.include_router(
    chat.router,
    prefix="/chat",
    tags=["chat"]
)



router.include_router(
    knowledge_base.router,
    prefix="/knowledge-bases",
    tags=["knowledge-bases"]
)

router.include_router(
    smart_query.router,
    tags=["smart-query"]
)

router.include_router(
    smart_chat.router,
    tags=["smart-chat"]
)





router.include_router(
    database_config.router,
    tags=["database-config"]
)

router.include_router(
    table_metadata.router,
    tags=["table-metadata"]
)

# System management routers
router.include_router(
    roles.router,
    prefix="/admin",
    tags=["admin-roles"]
)

router.include_router(
    llm_configs.router,
    prefix="/admin",
    tags=["admin-llm-configs"]
)

router.include_router(
    users.router,
    prefix="/users",
    tags=["users"]
)

router.include_router(
    workflow.router,
    prefix="/workflows",
    tags=["workflows"]
)

router.include_router(
    export_import.router,
    prefix="/assets",
    tags=["asset-migration"]
)

router.include_router(
    agent_platform.router,
    prefix="/platform",
    tags=["agent-platform"]
)

router.include_router(
    enhanced_agent.router,
    tags=["enhanced-agents"]
)

# New enhanced routers
router.include_router(
    plugins.router,
    tags=["plugins"]
)

router.include_router(
    prompts.router,
    tags=["prompts"]
)

router.include_router(
    evaluations.router,
    tags=["evaluations"]
)

router.include_router(
    templates.router,
    tags=["templates"]
)

router.include_router(
    mcp.router,
    tags=["mcp"]
)

router.include_router(
    workflow_execution.router,
    tags=["workflow-execution"]
)

router.include_router(
    workflow_debug.router,
    tags=["workflow-debug"]
)

router.include_router(
    workflows_enhanced.router,
    tags=["workflows-enhanced"]
)

router.include_router(
    multi_agent.router,
    tags=["multi-agent"]
)

router.include_router(
    versions.router,
    tags=["versions"]
)

router.include_router(
    mcp_market.router,
    tags=["mcp-market"]
)


# Test endpoint
@router.get("/test")
async def test_endpoint():
    return {"message": "API test is working"}