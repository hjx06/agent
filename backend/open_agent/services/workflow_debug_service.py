"""Workflow Debug Service - Node-level debugging and breakpoint execution.

Features:
- Step-by-step node execution
- Breakpoint support
- Variable inspection
- Execution tracing
- State snapshots
"""

from typing import Dict, Any, List, Optional, Callable, AsyncGenerator
from datetime import datetime
from dataclasses import dataclass, field
from enum import Enum
import asyncio
import json
import logging

logger = logging.getLogger(__name__)


class BreakpointType(str, Enum):
    """Breakpoint types"""
    BEFORE_NODE = "before_node"
    AFTER_NODE = "after_node"
    ON_CONDITION = "on_condition"
    ON_ERROR = "on_error"
    ON_VARIABLE = "on_variable"


class DebugAction(str, Enum):
    """Debug control actions"""
    CONTINUE = "continue"
    STEP_INTO = "step_into"
    STEP_OVER = "step_over"
    STEP_OUT = "step_out"
    PAUSE = "pause"
    STOP = "stop"


@dataclass
class Breakpoint:
    """Represents a debugging breakpoint."""
    id: str
    node_id: str
    breakpoint_type: BreakpointType
    condition: Optional[str] = None
    hit_count: int = 0
    max_hits: Optional[int] = None
    enabled: bool = True
    
    def should_break(self, context: Dict[str, Any]) -> bool:
        """Check if breakpoint should trigger."""
        if not self.enabled:
            return False
        
        if self.max_hits and self.hit_count >= self.max_hits:
            return False
        
        if self.condition:
            try:
                # Evaluate condition safely
                return eval(self.condition, {"__builtins__": {}}, context)
            except:
                return False
        
        return True


@dataclass
class DebugFrame:
    """Represents a single frame in the debug stack."""
    node_id: str
    node_name: str
    node_type: str
    variables: Dict[str, Any]
    timestamp: datetime
    duration_ms: Optional[float] = None
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


@dataclass
class DebugSession:
    """Active debugging session."""
    session_id: str
    workflow_id: int
    user_id: int
    started_at: datetime
    breakpoints: Dict[str, Breakpoint] = field(default_factory=dict)
    call_stack: List[DebugFrame] = field(default_factory=list)
    variables: Dict[str, Any] = field(default_factory=dict)
    state_snapshots: List[Dict[str, Any]] = field(default_factory=list)
    current_node: Optional[str] = None
    is_paused: bool = False
    pending_action: Optional[DebugAction] = None


class WorkflowDebugService:
    """Service for workflow debugging."""
    
    def __init__(self):
        self.sessions: Dict[str, DebugSession] = {}
        self._event_listeners: Dict[str, List[Callable]] = {}
    
    def create_session(
        self,
        workflow_id: int,
        user_id: int
    ) -> DebugSession:
        """Create a new debug session."""
        import uuid
        
        session_id = str(uuid.uuid4())
        session = DebugSession(
            session_id=session_id,
            workflow_id=workflow_id,
            user_id=user_id,
            started_at=datetime.now()
        )
        
        self.sessions[session_id] = session
        logger.info(f"Created debug session {session_id} for workflow {workflow_id}")
        
        return session
    
    def add_breakpoint(
        self,
        session_id: str,
        node_id: str,
        breakpoint_type: BreakpointType = BreakpointType.BEFORE_NODE,
        condition: str = None
    ) -> Breakpoint:
        """Add a breakpoint to the session."""
        import uuid
        
        session = self.sessions.get(session_id)
        if not session:
            raise ValueError(f"Session {session_id} not found")
        
        bp_id = str(uuid.uuid4())[:8]
        breakpoint = Breakpoint(
            id=bp_id,
            node_id=node_id,
            breakpoint_type=breakpoint_type,
            condition=condition
        )
        
        session.breakpoints[bp_id] = breakpoint
        logger.info(f"Added breakpoint {bp_id} at node {node_id}")
        
        return breakpoint
    
    def remove_breakpoint(self, session_id: str, breakpoint_id: str) -> bool:
        """Remove a breakpoint."""
        session = self.sessions.get(session_id)
        if session and breakpoint_id in session.breakpoints:
            del session.breakpoints[breakpoint_id]
            return True
        return False
    
    def toggle_breakpoint(self, session_id: str, breakpoint_id: str) -> bool:
        """Toggle a breakpoint's enabled state."""
        session = self.sessions.get(session_id)
        if session and breakpoint_id in session.breakpoints:
            bp = session.breakpoints[breakpoint_id]
            bp.enabled = not bp.enabled
            return bp.enabled
        return False
    
    async def run_with_debug(
        self,
        session_id: str,
        workflow_engine,
        input_data: Dict[str, Any]
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """Run workflow with debugging enabled.
        
        Yields debug events as they occur.
        """
        session = self.sessions.get(session_id)
        if not session:
            raise ValueError(f"Session {session_id} not found")
        
        session.variables = input_data.copy()
        
        # Set up debug hooks
        original_execute = workflow_engine.execute_node
        
        async def debug_execute(node, context):
            """Wrapped node execution with debug hooks."""
            node_id = node.id if hasattr(node, 'id') else str(node)
            node_name = node.name if hasattr(node, 'name') else "Unknown"
            node_type = node.type if hasattr(node, 'type') else "unknown"
            
            session.current_node = node_id
            
            # Check before-node breakpoints
            for bp in session.breakpoints.values():
                if (bp.node_id == node_id and 
                    bp.breakpoint_type == BreakpointType.BEFORE_NODE and
                    bp.should_break(session.variables)):
                    
                    bp.hit_count += 1
                    session.is_paused = True
                    
                    yield {
                        "type": "breakpoint_hit",
                        "breakpoint_id": bp.id,
                        "node_id": node_id,
                        "node_name": node_name,
                        "variables": session.variables,
                        "call_stack": [f.node_name for f in session.call_stack]
                    }
                    
                    # Wait for continue action
                    while session.is_paused and session.pending_action != DebugAction.STOP:
                        await asyncio.sleep(0.1)
                        if session.pending_action in [DebugAction.CONTINUE, DebugAction.STEP_INTO]:
                            session.is_paused = False
                            session.pending_action = None
                            break
            
            if session.pending_action == DebugAction.STOP:
                yield {"type": "stopped", "reason": "user_request"}
                return
            
            # Create debug frame
            frame = DebugFrame(
                node_id=node_id,
                node_name=node_name,
                node_type=node_type,
                variables=session.variables.copy(),
                timestamp=datetime.now()
            )
            session.call_stack.append(frame)
            
            yield {
                "type": "node_enter",
                "node_id": node_id,
                "node_name": node_name,
                "node_type": node_type,
                "variables": session.variables
            }
            
            # Execute node
            start_time = datetime.now()
            try:
                result = await original_execute(node, context)
                
                frame.duration_ms = (datetime.now() - start_time).total_seconds() * 1000
                frame.result = result
                
                # Update variables from result
                if isinstance(result, dict):
                    session.variables.update(result)
                
                yield {
                    "type": "node_complete",
                    "node_id": node_id,
                    "node_name": node_name,
                    "duration_ms": frame.duration_ms,
                    "result": result,
                    "variables": session.variables
                }
                
            except Exception as e:
                frame.error = str(e)
                
                # Check on-error breakpoints
                for bp in session.breakpoints.values():
                    if (bp.node_id == node_id and 
                        bp.breakpoint_type == BreakpointType.ON_ERROR):
                        
                        session.is_paused = True
                        yield {
                            "type": "error_breakpoint",
                            "breakpoint_id": bp.id,
                            "node_id": node_id,
                            "error": str(e),
                            "variables": session.variables
                        }
                        
                        while session.is_paused:
                            await asyncio.sleep(0.1)
                            if session.pending_action:
                                session.is_paused = False
                                break
                
                yield {
                    "type": "node_error",
                    "node_id": node_id,
                    "node_name": node_name,
                    "error": str(e)
                }
                raise
            
            finally:
                # Take state snapshot
                snapshot = {
                    "timestamp": datetime.now().isoformat(),
                    "node_id": node_id,
                    "variables": session.variables.copy(),
                    "call_stack_depth": len(session.call_stack)
                }
                session.state_snapshots.append(snapshot)
                
                # Pop frame after completion
                if session.call_stack:
                    session.call_stack.pop()
            
            # Check after-node breakpoints
            for bp in session.breakpoints.values():
                if (bp.node_id == node_id and 
                    bp.breakpoint_type == BreakpointType.AFTER_NODE and
                    bp.should_break(session.variables)):
                    
                    bp.hit_count += 1
                    session.is_paused = True
                    
                    yield {
                        "type": "breakpoint_hit",
                        "breakpoint_id": bp.id,
                        "node_id": node_id,
                        "position": "after",
                        "variables": session.variables
                    }
                    
                    while session.is_paused:
                        await asyncio.sleep(0.1)
                        if session.pending_action:
                            session.is_paused = False
                            break
            
            # Return the result (not yield, since it's already yielded above as node_complete)
            return
        
        # Replace execute method
        workflow_engine.execute_node = debug_execute
        
        try:
            # Run the workflow
            async for event in workflow_engine.run_debug(input_data):
                yield event
        finally:
            # Restore original method
            workflow_engine.execute_node = original_execute
    
    def send_action(self, session_id: str, action: DebugAction) -> bool:
        """Send a debug action to the session."""
        session = self.sessions.get(session_id)
        if session:
            session.pending_action = action
            if action == DebugAction.CONTINUE:
                session.is_paused = False
            return True
        return False
    
    def get_session_state(self, session_id: str) -> Dict[str, Any]:
        """Get current state of a debug session."""
        session = self.sessions.get(session_id)
        if not session:
            return None
        
        return {
            "session_id": session.session_id,
            "workflow_id": session.workflow_id,
            "started_at": session.started_at.isoformat(),
            "current_node": session.current_node,
            "is_paused": session.is_paused,
            "breakpoints": [
                {
                    "id": bp.id,
                    "node_id": bp.node_id,
                    "type": bp.breakpoint_type.value,
                    "condition": bp.condition,
                    "hit_count": bp.hit_count,
                    "enabled": bp.enabled
                }
                for bp in session.breakpoints.values()
            ],
            "call_stack": [
                {
                    "node_id": f.node_id,
                    "node_name": f.node_name,
                    "timestamp": f.timestamp.isoformat()
                }
                for f in session.call_stack
            ],
            "variables": session.variables,
            "snapshot_count": len(session.state_snapshots)
        }
    
    def get_variable(
        self,
        session_id: str,
        variable_name: str
    ) -> Optional[Any]:
        """Get a variable's current value."""
        session = self.sessions.get(session_id)
        if session:
            return session.variables.get(variable_name)
        return None
    
    def set_variable(
        self,
        session_id: str,
        variable_name: str,
        value: Any
    ) -> bool:
        """Set a variable's value during debugging."""
        session = self.sessions.get(session_id)
        if session:
            session.variables[variable_name] = value
            return True
        return False
    
    def get_snapshots(
        self,
        session_id: str,
        start_index: int = 0,
        count: int = 10
    ) -> List[Dict[str, Any]]:
        """Get state snapshots from the session."""
        session = self.sessions.get(session_id)
        if session:
            return session.state_snapshots[start_index:start_index + count]
        return []
    
    def end_session(self, session_id: str) -> Dict[str, Any]:
        """End a debug session and return summary."""
        session = self.sessions.pop(session_id, None)
        if not session:
            return None
        
        return {
            "session_id": session_id,
            "workflow_id": session.workflow_id,
            "duration_seconds": (datetime.now() - session.started_at).total_seconds(),
            "total_breakpoints": len(session.breakpoints),
            "total_snapshots": len(session.state_snapshots),
            "final_variables": session.variables
        }


# Singleton instance
_debug_service: Optional[WorkflowDebugService] = None


def get_workflow_debug_service() -> WorkflowDebugService:
    """Get the workflow debug service instance."""
    global _debug_service
    if _debug_service is None:
        _debug_service = WorkflowDebugService()
    return _debug_service
