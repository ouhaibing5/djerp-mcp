# 鼎尖销售线索分析 — MCP + Skill

按周期拉取鼎尖 **SaaS 销售线索（商机）** 与跟进记录，从销售管理视角分析未转化原因。

鉴权与 [`dj-website-qa`](../dj-website-qa) 相同：第三方 `djthirdsign` 签名，**不用 Cookie**。

## 目录

```text
dj-lead-analysis/
├── connector-meta.json
├── mcp.json
├── token-schema.json
├── icon.svg
├── skills/dj-lead-analysis/SKILL.md
├── scripts/pack-connector.sh
└── dj-lead-analysis-mcp/          # Python MCP
```

## 前置：注册 SubMenu

第三方网关要求 SubMenu 已注册，否则 `resultType=904`：

| link | serviceName（可省略） |
| --- | --- |
| `projectm/projectCustomer/listData` | `projectCustomerService` |
| `projectm/pmCustomerFollow/listData` | `pmCustomerFollowService` |

可用 ops-config 脚本：`ops-config/temp/run-dj-lead-analysis-ops.js`（需先「同意」再执行）。

## Cursor 本地配置示例

```json
{
  "mcpServers": {
    "dj_lead_analysis": {
      "command": "python",
      "args": ["-m", "dj_lead_analysis_mcp"],
      "cwd": "/绝对路径/mcp/dj-lead-analysis/dj-lead-analysis-mcp",
      "env": {
        "ERP_BASE_URL": "https://www.dingjianyun.com/dingjianerp/",
        "ERP_SECRET": "your_person_api_secret",
        "ERP_CU_ID": "000000000000000000000000000000F",
        "ERP_USER_ID": "your-user-id",
        "ERP_DC": "dataSource_dingjian*DJSF",
        "ERP_AUTH_MODE": "personKey"
      }
    }
  }
}
```
