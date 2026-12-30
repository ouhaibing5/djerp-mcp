# 八达通慢 SQL — MCP + Skill

按日期范围查询 **八达通** 模块慢 SQL。

鉴权与 [`dj-website-qa`](../dj-website-qa) / [`dj-lead-analysis`](../dj-lead-analysis) 相同：第三方 `djthirdsign` 签名，**不用 Cookie**。

## 开放接口

| Tool | 第三方 link（InfoAPI 三段） | 页面原路径 |
| --- | --- | --- |
| `list_module_slow_sql` | `projectm/rdsSlowSql/moduleSqlList` | `projectm/monitor/rds/moduleSqlList` |

Service：`rdsSlowSqlService#moduleSqlList`（寻风 projectm）。默认 RDS：`pc-wz9hxihhigk2erpqp`。

日期：工具默认 `inclusive_end=true`，传入 `end_day=D` 时自动把 `queryEndDate` 设为 `D+1`。

## 目录

```text
bdt-slow-sql/
├── connector-meta.json
├── mcp.json
├── token-schema.json
├── icon.svg
├── skills/bdt-slow-sql/SKILL.md
├── scripts/pack-connector.sh
└── bdt-slow-sql-mcp/          # Python MCP
```

## Cursor 本地配置示例

```json
{
  "mcpServers": {
    "bdt_slow_sql": {
      "command": "python",
      "args": ["-m", "bdt_slow_sql_mcp"],
      "cwd": "/绝对路径/mcp/bdt-slow-sql/bdt-slow-sql-mcp",
      "env": {
        "ERP_BASE_URL": "https://www.dingjianyun.com/dingjianerp/",
        "ERP_SECRET": "your_person_api_secret",
        "ERP_CU_ID": "000000000000000000000000000000F",
        "ERP_USER_ID": "your-user-id",
        "ERP_DC": "dataSource_dingjian*DJSF",
        "ERP_AUTH_MODE": "personKey",
        "BDT_RDS_ID": "pc-wz9hxihhigk2erpqp"
      }
    }
  }
}
```
