# MCP — 鼎尖 ERP

- `erp-mcp/`：通话质检 + 业务动作积分 + 房源查询 + 成交报告，Streamable HTTP，见 [erp-mcp/README.md](erp-mcp/README.md)
- `skills/`：配套 Skill

## 目录结构

```text
mcp/
├── erp-mcp/                      # 合并 ERP MCP，Streamable HTTP
│   ├── src/erp_mcp/
│   ├── skills/
│   ├── mcp.json                  # WorkBuddy 本地 stdio 连接器
│   └── README.md
├── skills/
│   ├── erp-call-qc/SKILL.md
│   ├── erp-integral-stats/SKILL.md
│   ├── erp-property-query/SKILL.md
│   └── erp-deal-stats/SKILL.md
└── npx-package/                  # 已废弃（历史 npx 方案，勿再发布）
```

## 本地开发

```bash
cd erp-mcp
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp -n .env.example .env
# 编辑 .env
python -m erp_mcp
```

默认地址：`http://127.0.0.1:8765/mcp`

### Cursor 配置示例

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

需环境变量：`ERP_BASE_URL` / `ERP_SECRET` / `ERP_CU_ID` / `ERP_USER_ID` / `ERP_DC`，人员密钥再加 `ERP_CLIENT_ID=PERSONKEY`。多家公司共用时，也可在请求头带 `X-ERP-*`，含 `X-ERP-CLIENT-ID`。

## 上传 WorkBuddy

1. 先把 `erp-mcp` **发布到 PyPI**（`mcp.json` 使用 `uvx erp-mcp`）
2. 运行环境需已安装 **uv**（提供 `uvx` 命令）
3. 打包并提交：

```bash
cd erp-mcp
./scripts/pack-connector.sh
# 产出 dist/erp-connector.zip
```

`auth_mode: token`：用户安装后填写 ERP 凭证，注入为环境变量。  
同步类工具可能较慢，`timeout` 已设为 180s。

## 鉴权

鼎尖第三方 SHA1 签名（`djthirdsign`），无需 Bearer Token。详见 [`erp-mcp/README.md`](erp-mcp/README.md)。
