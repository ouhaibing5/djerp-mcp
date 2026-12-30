# erp-mcp

鼎尖 ERP 合并 MCP。对外用 **Streamable HTTP**。通话质检、积分和成交报告直接调用 SaaS 接口；房源查询同步到服务端 SQLite 缓存后再检索。

当前包含：

| 分组 | Tool | ERP API / 数据 |
| --- | --- | --- |
| 通话质检 | `search_call_records` | `basedata/phoneManager/getCheckRecordListData` |
| 通话质检 | `scan_call_violations` | 同上 |
| 积分 | `search_persons` | `basedata/person/dataPickerData` |
| 积分 | `list_integral_jobsets` | `settlement/integralDetail/getIntegralConditon` |
| 积分 | `query_integral_stats` | `settlement/integralDetail/integralCountData` |
| 房源 | `sync_erp_listings` | 在售 `listIndexData` + 近 3 年成交 `getDealList` |
| 房源 | `get_erp_listing_sync_status` | 服务端缓存同步日志 |
| 房源 | `search_erp_listings` | 服务端在售缓存 |
| 房源 | `get_erp_listing_status_counts` | `broker/roomListing/listStatus` |
| 房源 | `get_erp_listing_images` | `broker/listingImage/getRoomImg` |
| 房源 | `search_erp_deals` | 服务端成交缓存 |
| 成交 | `search_erp_deal_reports` | `trade/dealReport/getDealBillData` |

技能仍按场景分开：`erp-call-qc`、`erp-integral-stats`、`erp-property-query`、`erp-deal-stats`。

## 目录

```text
src/erp_mcp/
  server.py          # 注册全部 tools
  transport.py       # HTTP / stdio、请求头、缓存清理
  config.py          # 共用凭证
  erp/               # 共用签名和 SaaS 客户端
  call_qc/           # 通话质检
  integral/          # 积分
  property/          # 房源同步、缓存、查询
  deal/              # 成交报告查询
skills/
tests/
data/listings.db     # 房源/成交缓存，不提交
```

## 本地运行

```bash
cd mcp/erp-mcp
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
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

凭证放在服务端 `.env`。如果请求带了 `X-ERP-BASE-URL`、`X-ERP-SECRET`、`X-ERP-CU-ID`、`X-ERP-USER-ID`、`X-ERP-DC`，则按该请求的租户调用 ERP。人员密钥鉴权再带 `X-ERP-CLIENT-ID: PERSONKEY`，服务端会转成 ERP 请求头 `thirdClientId`。

房源缓存默认保留 2 天（`CACHE_KEEP_DAYS`），服务启动、同步完成和每小时会清理过期快照。

WorkBuddy 本地连接器可用 `MCP_TRANSPORT=stdio`。等有公网 HTTPS 地址后，再把连接器改成 `streamableHttp`。

连接器打包：

```bash
./scripts/pack-connector.sh
```
