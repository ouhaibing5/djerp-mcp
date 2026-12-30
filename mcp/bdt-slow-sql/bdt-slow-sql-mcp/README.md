# bdt-slow-sql-mcp

按日期范围查询 **八达通** RDS 模块慢 SQL（鼎尖 `projectm/rdsSlowSql/moduleSqlList`）。

鉴权与 `dj-website-qa-mcp` / `dj-lead-analysis-mcp` 相同：**第三方 SHA1 签名**（`djthirdsign`），**不使用**浏览器 Cookie。

## 接口

| Tool | API path |
| --- | --- |
| `list_module_slow_sql` | `projectm/rdsSlowSql/moduleSqlList` |

默认 `BDT_RDS_ID=pc-wz9hxihhigk2erpqp`（八达通）。

## 本地开发

```bash
cd bdt-slow-sql-mcp
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp -n .env.example .env
# 编辑 .env：ERP_*（可与 dj-lead-analysis 相同凭证）
pytest
python -m bdt_slow_sql_mcp
```

## 鉴权说明

- `ERP_AUTH_MODE=personKey`：人员 API 密钥（鼎尖集团 DJSF 常用）
- `ERP_AUTH_MODE=tenant`：加盟客户 `thirdSecret`
- `ERP_BODY_FORMAT=json`（默认）：InfoAPI JSON body
