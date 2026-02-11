"""Parallel Executor - Parallel branch execution for workflows."""

from typing import Dict, Any, List, Optional, Callable
from datetime import datetime
import asyncio
from dataclasses import dataclass, field

from .base import NodeContext, NodeResult, NodeStatus, WorkflowState
from ...utils.logger import get_logger

logger = get_logger("parallel_executor")


@dataclass
class BranchResult:
    """分支执行结果"""
    branch_id: str
    success: bool
    output: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None
    duration_ms: float = 0
    status: str = "completed"


class ParallelExecutor:
    """并行执行器 - 支持多分支并行执行"""
    
    def __init__(self, max_parallel: int = 10, timeout: int = 300):
        self.max_parallel = max_parallel
        self.timeout = timeout
    
    async def execute_parallel_branches(
        self,
        branches: List[Dict[str, Any]],
        state: WorkflowState,
        node_executor: Callable
    ) -> Dict[str, BranchResult]:
        """并行执行多个分支"""
        results: Dict[str, BranchResult] = {}
        
        # 创建信号量限制并行数
        semaphore = asyncio.Semaphore(self.max_parallel)
        
        async def execute_branch(branch: Dict[str, Any]) -> BranchResult:
            branch_id = branch.get("id", str(hash(str(branch))))
            
            async with semaphore:
                start_time = datetime.now()
                
                try:
                    # 创建分支状态副本
                    branch_state = self._clone_state(state)
                    
                    # 设置分支特定变量
                    branch_input = branch.get("input", {})
                    branch_state["variables"].update(branch_input)
                    
                    # 执行分支节点
                    nodes = branch.get("nodes", [])
                    
                    for node in nodes:
                        result = await node_executor(node, branch_state)
                        
                        if isinstance(result, NodeResult):
                            if not result.success:
                                return BranchResult(
                                    branch_id=branch_id,
                                    success=False,
                                    error=result.error,
                                    status="failed"
                                )
                            
                            # 更新分支状态
                            if result.output:
                                branch_state["variables"].update(result.output)
                    
                    end_time = datetime.now()
                    duration = (end_time - start_time).total_seconds() * 1000
                    
                    return BranchResult(
                        branch_id=branch_id,
                        success=True,
                        output=branch_state.get("variables", {}),
                        duration_ms=duration
                    )
                    
                except asyncio.TimeoutError:
                    return BranchResult(
                        branch_id=branch_id,
                        success=False,
                        error=f"Branch timeout after {self.timeout}s",
                        status="timeout"
                    )
                except Exception as e:
                    logger.error(f"Branch {branch_id} execution error: {str(e)}")
                    return BranchResult(
                        branch_id=branch_id,
                        success=False,
                        error=str(e),
                        status="error"
                    )
        
        # 并行执行所有分支
        tasks = [
            asyncio.wait_for(execute_branch(branch), timeout=self.timeout)
            for branch in branches
        ]
        
        try:
            branch_results = await asyncio.gather(*tasks, return_exceptions=True)
            
            for i, result in enumerate(branch_results):
                branch_id = branches[i].get("id", str(i))
                
                if isinstance(result, Exception):
                    results[branch_id] = BranchResult(
                        branch_id=branch_id,
                        success=False,
                        error=str(result),
                        status="exception"
                    )
                else:
                    results[branch_id] = result
                    
        except Exception as e:
            logger.error(f"Parallel execution error: {str(e)}")
        
        return results
    
    async def execute_map(
        self,
        items: List[Any],
        mapper_func: Callable,
        state: WorkflowState,
        item_var: str = "item",
        index_var: str = "index"
    ) -> List[Any]:
        """并行Map操作"""
        semaphore = asyncio.Semaphore(self.max_parallel)
        
        async def process_item(index: int, item: Any) -> Any:
            async with semaphore:
                # 创建项目状态
                item_state = self._clone_state(state)
                item_state["variables"][item_var] = item
                item_state["variables"][index_var] = index
                
                try:
                    result = await mapper_func(item_state)
                    return result
                except Exception as e:
                    logger.error(f"Map item {index} error: {str(e)}")
                    return {"error": str(e), "index": index}
        
        tasks = [
            asyncio.wait_for(process_item(i, item), timeout=self.timeout)
            for i, item in enumerate(items)
        ]
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        return [
            r if not isinstance(r, Exception) else {"error": str(r)}
            for r in results
        ]
    
    async def execute_reduce(
        self,
        items: List[Any],
        reducer_func: Callable,
        initial_value: Any = None
    ) -> Any:
        """顺序Reduce操作"""
        accumulator = initial_value
        
        for item in items:
            try:
                accumulator = await reducer_func(accumulator, item)
            except Exception as e:
                logger.error(f"Reduce error: {str(e)}")
                raise
        
        return accumulator
    
    async def execute_race(
        self,
        branches: List[Dict[str, Any]],
        state: WorkflowState,
        node_executor: Callable
    ) -> Optional[BranchResult]:
        """竞争执行 - 返回第一个完成的分支结果"""
        
        async def execute_branch(branch: Dict[str, Any]) -> BranchResult:
            branch_id = branch.get("id", str(hash(str(branch))))
            start_time = datetime.now()
            
            try:
                branch_state = self._clone_state(state)
                branch_input = branch.get("input", {})
                branch_state["variables"].update(branch_input)
                
                nodes = branch.get("nodes", [])
                
                for node in nodes:
                    result = await node_executor(node, branch_state)
                    
                    if isinstance(result, NodeResult) and not result.success:
                        raise Exception(result.error)
                    
                    if result.output:
                        branch_state["variables"].update(result.output)
                
                end_time = datetime.now()
                duration = (end_time - start_time).total_seconds() * 1000
                
                return BranchResult(
                    branch_id=branch_id,
                    success=True,
                    output=branch_state.get("variables", {}),
                    duration_ms=duration
                )
                
            except Exception as e:
                return BranchResult(
                    branch_id=branch_id,
                    success=False,
                    error=str(e),
                    status="failed"
                )
        
        # 创建任务
        tasks = [execute_branch(branch) for branch in branches]
        
        # 等待第一个成功的结果
        done, pending = await asyncio.wait(
            tasks,
            return_when=asyncio.FIRST_COMPLETED
        )
        
        # 取消其他任务
        for task in pending:
            task.cancel()
        
        # 返回第一个完成的结果
        for task in done:
            result = task.result()
            if result.success:
                return result
        
        # 如果没有成功的，返回第一个结果
        return done.pop().result() if done else None
    
    async def execute_with_fallback(
        self,
        primary: Dict[str, Any],
        fallbacks: List[Dict[str, Any]],
        state: WorkflowState,
        node_executor: Callable
    ) -> BranchResult:
        """带回退的执行"""
        
        async def try_execute(branch: Dict[str, Any]) -> BranchResult:
            branch_id = branch.get("id", "primary")
            start_time = datetime.now()
            
            try:
                branch_state = self._clone_state(state)
                nodes = branch.get("nodes", [])
                
                for node in nodes:
                    result = await node_executor(node, branch_state)
                    
                    if isinstance(result, NodeResult) and not result.success:
                        raise Exception(result.error)
                    
                    if result.output:
                        branch_state["variables"].update(result.output)
                
                end_time = datetime.now()
                
                return BranchResult(
                    branch_id=branch_id,
                    success=True,
                    output=branch_state.get("variables", {}),
                    duration_ms=(end_time - start_time).total_seconds() * 1000
                )
                
            except Exception as e:
                return BranchResult(
                    branch_id=branch_id,
                    success=False,
                    error=str(e)
                )
        
        # 尝试主分支
        result = await try_execute(primary)
        if result.success:
            return result
        
        # 尝试回退分支
        for fallback in fallbacks:
            logger.info(f"Primary failed, trying fallback: {fallback.get('id', 'unknown')}")
            result = await try_execute(fallback)
            if result.success:
                return result
        
        # 所有都失败
        return result
    
    def _clone_state(self, state: WorkflowState) -> WorkflowState:
        """克隆状态"""
        import copy
        
        return {
            "messages": list(state.get("messages", [])),
            "variables": copy.deepcopy(state.get("variables", {})),
            "current_node": state.get("current_node", ""),
            "history": list(state.get("history", [])),
            "status": state.get("status", "running"),
            "memory": copy.deepcopy(state.get("memory", {})),
            "debug_info": list(state.get("debug_info", [])),
            "iteration_data": copy.deepcopy(state.get("iteration_data", {})),
            "waiting_for_input": state.get("waiting_for_input", False),
            "input_request": state.get("input_request")
        }


class ParallelBranchManager:
    """并行分支管理器 - 管理并行分支的状态和同步"""
    
    def __init__(self):
        self._branch_states: Dict[str, Dict[str, Any]] = {}
        self._sync_points: Dict[str, Dict[str, bool]] = {}
    
    def register_branches(self, execution_id: str, branch_ids: List[str]) -> None:
        """注册并行分支"""
        self._branch_states[execution_id] = {
            branch_id: {"status": "pending", "result": None}
            for branch_id in branch_ids
        }
        self._sync_points[execution_id] = {
            branch_id: False
            for branch_id in branch_ids
        }
    
    def update_branch_status(self, execution_id: str, branch_id: str,
                              status: str, result: Any = None) -> None:
        """更新分支状态"""
        if execution_id in self._branch_states:
            if branch_id in self._branch_states[execution_id]:
                self._branch_states[execution_id][branch_id] = {
                    "status": status,
                    "result": result,
                    "updated_at": datetime.now().isoformat()
                }
    
    def mark_sync_point(self, execution_id: str, branch_id: str) -> None:
        """标记同步点"""
        if execution_id in self._sync_points:
            self._sync_points[execution_id][branch_id] = True
    
    def all_branches_synced(self, execution_id: str) -> bool:
        """检查所有分支是否都到达同步点"""
        if execution_id in self._sync_points:
            return all(self._sync_points[execution_id].values())
        return False
    
    def get_branch_results(self, execution_id: str) -> Dict[str, Any]:
        """获取所有分支结果"""
        if execution_id in self._branch_states:
            return {
                branch_id: state["result"]
                for branch_id, state in self._branch_states[execution_id].items()
                if state["status"] == "completed"
            }
        return {}
    
    def cleanup(self, execution_id: str) -> None:
        """清理执行数据"""
        if execution_id in self._branch_states:
            del self._branch_states[execution_id]
        if execution_id in self._sync_points:
            del self._sync_points[execution_id]
