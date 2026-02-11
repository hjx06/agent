# MCP 快速参考卡

## 🚀 5分钟快速开始

### 步骤 1: 创建 LLM 节点
```
工作流编辑器 → 右键 → 添加节点 → LLM
```

### 步骤 2: 打开 MCP
```
属性面板 → 高级配置 ▼ → 启用MCP 🔘
```

### 步骤 3: 选择服务器和工具
```
MCP服务器 → 选择 (PostgreSQL, Tavily, etc)
启用的工具 → 选择工具
工具超时 → 设置时间 (默认30秒)
```

### 步骤 4: 保存 & 运行
```
保存 → 运行 → 完成！
```

---

## 📊 可用工具一览

| 服务器 | 工具 | 用途 |
|--------|------|------|
| **PostgreSQL** | postgres_query | 查询数据库 |
| | postgres_exec | 执行 SQL 命令 |
| **MySQL** | mysql_query | 查询 MySQL |
| | mysql_exec | 执行 MySQL 命令 |
| **SQLite** | sqlite_query | 查询 SQLite |
| | sqlite_exec | 执行 SQLite 命令 |
| **Tavily** | tavily_search | 网络搜索 |
| **文件系统** | fs_read | 读取文件 |
| | fs_write | 写入文件 |
| | fs_list | 列表目录 |
| **天气** | weather_get | 获取天气 |

---

## 💡 常见场景

### 场景 1: 数据库查询
```
✓ 启用MCP
✓ 选择: PostgreSQL
✓ 工具: postgres_query
✓ 提示词: "查询用户表中的活跃用户"
```

### 场景 2: 网络搜索
```
✓ 启用MCP
✓ 选择: Tavily
✓ 工具: tavily_search
✓ 提示词: "搜索最新 AI 新闻"
```

### 场景 3: 混合使用
```
✓ 启用MCP
✓ 选择: PostgreSQL + Tavily
✓ 工具: postgres_query + tavily_search
✓ 提示词: "查询用户数据，然后搜索相关新闻"
```

---

## 🔧 配置参考

### MCP 开关
- ⚪ 关闭 - 不使用 MCP 工具
- 🔘 打开 - 启用 MCP 功能

### 工具超时
- 最小: 5 秒
- 最大: 300 秒
- 推荐: 30 秒 (数据库), 60 秒 (网络搜索)

### 工具选择
- 可多选
- 后端会按优先级调用
- 工具返回结果后自动传递给 LLM

---

## ⚙️ 工作原理

```
工作流执行
  ↓
LLM 节点检查 mcp_enabled
  ↓
如果 TRUE → 构建工具列表
  ↓
LLM 模型接收工具定义
  ↓
模型决定是否使用工具
  ↓
使用工具 → 获取结果 → 继续处理
  ↓
返回最终响应
```

---

## ✅ 检查清单

启用 MCP 前，确认：
- [ ] MCP 开关已打开
- [ ] 至少选择一个服务器
- [ ] 至少选择一个工具
- [ ] 工具超时设置合理
- [ ] 提示词中提及使用工具

---

## 🐛 常见问题

**Q: MCP 工具没有执行？**
A: 检查是否打开了开关，选择了服务器和工具

**Q: 工具执行超时？**
A: 增加超时时间，检查网络连接

**Q: 想添加自定义工具？**
A: 联系系统管理员扩展 MCP 工具列表

---

## 📝 工作流定义示例

```json
{
  "mcp_enabled": true,
  "mcp_servers": ["postgresql", "tavily"],
  "mcp_tools": ["postgres_query", "tavily_search"],
  "mcp_timeout": 30
}
```

---

## 🎯 最佳实践

1. **合理选择工具** - 只选择需要的工具
2. **设置合适超时** - 避免过短或过长
3. **明确提示词** - 告诉 LLM 何时使用工具
4. **监控执行** - 查看工作流执行日志
5. **测试验证** - 先测试再生产使用

---

## 📞 获取帮助

- 查看完整文档: `MCP_USAGE_GUIDE.md`
- 查看源码: `backend/open_agent/services/workflow_engine.py`
- 查看执行日志: 工作流运行结果面板

