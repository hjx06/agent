from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from ..models.plugin import Plugin
from ..utils.logger import get_logger

logger = get_logger("plugin_service")

class PluginService:
    def __init__(self, db: Session):
        self.db = db

    def list_plugins(self, plugin_type: Optional[str] = None) -> List[Plugin]:
        query = self.db.query(Plugin)
        if plugin_type:
            query = query.filter(Plugin.plugin_type == plugin_type)
        return query.all()

    def create_plugin(self, data: Dict[str, Any]) -> Plugin:
        plugin = Plugin(**data)
        self.db.add(plugin)
        self.db.commit()
        self.db.refresh(plugin)
        return plugin

    async def discover_mcp_services(self, url: str) -> List[Dict[str, Any]]:
        """模拟从远程 MCP 服务 URL 自动发现工具定义"""
        # 实际应进行 HTTP 请求解析其 manifest
        return [
            {
                "name": "notion_search",
                "description": "搜索 Notion 页面内容",
                "parameters": {"query": "string"}
            },
            {
                "name": "google_calendar",
                "description": "获取日历日程",
                "parameters": {"date": "string"}
            }
        ]

    def toggle_plugin_status(self, plugin_id: int, status: bool) -> Plugin:
        plugin = self.db.query(Plugin).get(plugin_id)
        if plugin:
            plugin.is_active = status
            self.db.commit()
        return plugin
