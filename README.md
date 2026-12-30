# 鼎尖 ERP MCP

房产 Skills 与鼎尖 ERP MCP 应用。

## 目录

- `mcp/erp-mcp`：通话质检 + 业务动作积分，Streamable HTTP
- `mcp/erp-call-qc-mcp`：通话质检 MCP
- `mcp/erp-integral-mcp`：业务动作积分 MCP
- `mcp/erp-property-mcp`：房源查询 MCP
- `mcp/skills`：配套 Skill

## 本地启动合并 MCP

```bash
cd mcp/erp-mcp
python3 -m venv .venv && source .venv/bin/activate
pip install -e ../erp-call-qc-mcp -e ../erp-integral-mcp -e ".[dev]"
cp -n .env.example .env
python -m erp_mcp
```

默认地址：`http://127.0.0.1:8765/mcp`

Cursor 配置：

```json
{
  "mcpServers": {
    "erp": {
      "url": "http://127.0.0.1:8765/mcp",
      "timeout": 180000
    }
  }
}
```

凭证写在服务端 `.env`，不要提交真实密钥。
