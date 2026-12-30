# 已废弃：npx / Node 包装方案

本目录保留仅作历史参考，**请勿再 npm publish**。

当前推荐：

1. 将 `../erp-property-mcp` 发布到 **PyPI**（包名 `erp-property-mcp`）
2. WorkBuddy / Cursor 使用 **`uvx erp-property-mcp`** 启动（见上级 `mcp.json`）

这样只需 **uv（含 Python 管理）**，不再依赖 Node + Python 双环境。
