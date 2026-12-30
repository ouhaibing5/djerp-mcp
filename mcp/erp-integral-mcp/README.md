# erp-integral-mcp

鼎尖 ERP **业务动作积分**统计 MCP：第三方 SHA1 签名鉴权，查询积分项清单，并按**日历日**或**积分项**汇总每位员工的作业积分。

## 接口

| Tool | ERP API | 说明 |
| --- | --- | --- |
| `search_persons` | `basedata/person/dataPickerData` | 姓名/工号 → personId（F7） |
| `list_integral_jobsets` | `settlement/integralDetail/getIntegralConditon` | 积分项（jobSet）清单 |
| `query_integral_stats` | `settlement/integralDetail/integralCountData` | 人员积分；支持 `personId`；`group_by=week` |

`columnType`：

- `INTEGRALDATE`：按日，`scoreN` = 当月第 N 日积分
- `INTEGRALJOBSET`：按积分项，字段名为积分项 `id`，需结合 `jobSetList` 解读

## 环境变量

与 `erp-property-mcp` 相同：

```bash
ERP_BASE_URL=https://your-host/dingjian/
ERP_SECRET=...
ERP_CU_ID=...
ERP_USER_ID=...
ERP_DC=...
```

## 本地运行

```bash
cd mcp/erp-integral-mcp
cp .env.example .env   # 填入凭证
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
MCP_TRANSPORT=stdio erp-integral-mcp  # 本地 stdio
erp-integral-mcp                      # Streamable HTTP，默认 http://127.0.0.1:8766/mcp
```

合并后的 Cursor / SaaS 入口见 `mcp/erp-mcp`，一个 Streamable HTTP 地址同时提供通话质检和积分工具。

## uvx / WorkBuddy

模板见 `mcp.install.json`（占位符）与 `mcp.cursor.json`（可直接合并进 Cursor `~/.cursor/mcp.json`）：

```json
{
  "mcpServers": {
    "erp_integral": {
      "command": "uvx",
      "args": ["erp-integral-mcp@1.2.0"],
      "env": {
        "ERP_BASE_URL": "https://p.dingjianyun.com/dingjian/",
        "ERP_SECRET": "...",
        "ERP_CU_ID": "...",
        "ERP_USER_ID": "...",
        "ERP_DC": "..."
      }
    }
  }
}
```

连接器打包：

```bash
./scripts/pack-connector.sh
```

## Skill

业务作业 SOP 见 `skills/erp-integral-stats/SKILL.md`（仓库同步副本：`mcp/skills/erp-integral-stats/SKILL.md`）。
