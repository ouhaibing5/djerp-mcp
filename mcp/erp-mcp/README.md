# erp-mcp

鼎尖 ERP 合并 MCP。对外用 **Streamable HTTP**，工具直接调用 SaaS 接口，不落本地业务库。

当前包含：

| 分组 | Tool | ERP API |
| --- | --- | --- |
| 通话质检 | `search_call_records` | `basedata/phoneManager/getCheckRecordListData` |
| 通话质检 | `scan_call_violations` | 同上 |
| 积分 | `search_persons` | `basedata/person/dataPickerData` |
| 积分 | `list_integral_jobsets` | `settlement/integralDetail/getIntegralConditon` |
| 积分 | `query_integral_stats` | `settlement/integralDetail/integralCountData` |

技能仍按场景分开：`erp-call-qc`、`erp-integral-stats`。

## 本地运行

```bash
cd mcp/erp-mcp
python3 -m venv .venv && source .venv/bin/activate
pip install -e ../erp-call-qc-mcp -e ../erp-integral-mcp -e ".[dev]"
cp -n .env.example .env   # 或沿用旁边两个包已有的 .env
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

凭证放在服务端 `.env`。如果请求带了 `X-ERP-BASE-URL`、`X-ERP-SECRET`、`X-ERP-CU-ID`、`X-ERP-USER-ID`、`X-ERP-DC`，则按该请求的租户调用 ERP。

WorkBuddy 现有连接器仍可用 `MCP_TRANSPORT=stdio` 走本地进程。等有公网 HTTPS 地址后，再把连接器改成 `streamableHttp`。
