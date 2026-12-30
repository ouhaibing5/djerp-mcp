# dj-lead-analysis-mcp

鼎尖软件 **SaaS 销售线索（商机）** 拉取 MCP：按周期查线索 + 按线索查跟进，供转化失败分析 Skill 使用。

鉴权与 `dj-website-qa-mcp` 相同：**第三方 SHA1 签名**（`djthirdsign`），**不使用**浏览器 Cookie。

## 接口

| Tool | API path |
| --- | --- |
| `list_leads` | `projectm/projectCustomer/listData` |
| `list_lead_follows` | `projectm/pmCustomerFollow/listData` |
| `fetch_leads_with_follows` | 上述两者组合 |

上述路径需在运营平台注册 SubMenu（`interfaceParam=MAP`，serviceName 可省略，按 entity+Service 解析）。

## 本地开发

```bash
cd dj-lead-analysis-mcp
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp -n .env.example .env
# 编辑 .env：ERP_* 与 ERP_AUTH_MODE
pytest
python -m dj_lead_analysis_mcp
```

## 鉴权说明

- `ERP_AUTH_MODE=personKey`：人员 API 密钥（鼎尖集团 DJSF 常用），请求头带 `thirdAuthMode=personKey`
- `ERP_AUTH_MODE=tenant`：加盟客户 `thirdSecret`（与官网问答 MCP 默认模式一致）
