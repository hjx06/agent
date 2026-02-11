import os
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

import asyncio
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.open_agent.db.base import Base
import backend.open_agent.models  # ensure models are imported and registered

from backend.open_agent.services.enhanced_multi_agent_service import EnhancedMultiAgentService
import backend.open_agent.services.enhanced_multi_agent_service as svc_mod


class DummyOrchestrator:
    async def run(self, user_input, user_id=None, config=None):
        return {"final_answer": "ok", "status": "completed"}


def test_crud_and_execute():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine)
    db = SessionLocal()

    service = EnhancedMultiAgentService(db_session=db)

    # Create
    orch = asyncio.run(service.create_orchestration(
        name="test_orch",
        description="测试编排",
        mode="supervisor",
        nodes=[],
        connections=[],
        config={},
        user_id=1
    ))

    assert orch is not None
    assert orch.get("name") == "test_orch"
    orch_id = orch.get("id")
    assert orch_id is not None

    # List
    listed = asyncio.run(service.list_orchestrations(user_id=1))
    assert listed.get("total") == 1

    # Get
    fetched = asyncio.run(service.get_orchestration(orch_id))
    assert fetched.get("name") == "test_orch"

    # Update
    updated = asyncio.run(service.update_orchestration(orch_id, name="renamed"))
    assert updated.get("name") == "renamed"

    # Patch orchestrator to dummy for execution
    svc_mod.get_multi_agent_orchestrator = lambda agent_ids, pattern, db_session: DummyOrchestrator()

    # Execute
    res = asyncio.run(service.execute(orch_id, input_data="hello", context={}, user_id=1))
    assert res.get("success") is True
    exec_id = res.get("execution_id")
    assert exec_id is not None

    # List executions
    execs = asyncio.run(service.list_executions(orch_id))
    assert execs.get("total") >= 1

    # Get execution detail
    detail = asyncio.run(service.get_execution_detail(exec_id))
    assert detail is not None
    assert detail.get("execution_id") == exec_id

    # Stop execution
    stopped = asyncio.run(service.stop_execution(exec_id))
    assert stopped is True

    # Delete orchestration
    deleted = asyncio.run(service.delete_orchestration(orch_id))
    assert deleted is True

    db.close()
