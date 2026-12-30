# MCP — 鼎尖 ERP

- `erp-mcp/`：通话质检 + 业务动作积分，Streamable HTTP，见 [erp-mcp/README.md](erp-mcp/README.md)
- `erp-property-mcp/`：房源查询

以下为房源 MCP（Cursor + WorkBuddy / uvx）说明。

本目录支持：

1. **本地开发**：直接运行 Python 包 `erp-property-mcp/`
2. **推荐分发**：发布到 **PyPI**，用 **`uvx erp-property-mcp`** 启动（无需 Node）
3. **WorkBuddy 连接器**：按 [MCP + Skill 规范](https://open.workbuddy.cn/docs/connector#mcp-skill-%E6%8E%A5%E5%85%A5) 上传

## 目录结构

```text
mcp/
├── connector-meta.json      # WorkBuddy 元信息
├── mcp.json                 # stdio + uvx 启动
├── token-schema.json        # 用户自填 ERP 凭证
├── icon.svg
├── skills/erp-property-query/SKILL.md
├── erp-mcp/                 # 通话质检 + 积分，Streamable HTTP
├── erp-property-mcp/        # 房源 Python MCP（发布到 PyPI）
├── scripts/pack-connector.sh
└── npx-package/             # 已废弃（历史 npx 方案，勿再发布）
```

## 本地开发

```bash
cd erp-property-mcp
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp -n .env.example .env
# 编辑 .env
python -m erp_property_mcp
```

## 发布到 PyPI（推荐）

```bash
cd erp-property-mcp
python3 -m pip install -U build twine
python3 -m build
# 测试：python3 -m twine upload --repository testpypi dist/*
python3 -m twine upload dist/*
```

安装 [uv](https://docs.astral.sh/uv/) 后验证：

```bash
uvx erp-property-mcp
# 或指定版本
uvx erp-property-mcp@1.0.0
```

需环境变量：`ERP_BASE_URL` / `ERP_SECRET` / `ERP_CU_ID` / `ERP_USER_ID` / `ERP_DC`。

### Cursor 配置示例

```json
{
  "mcpServers": {
    "erp_property": {
      "command": "uvx",
      "args": ["erp-property-mcp"],
      "env": {
        "ERP_BASE_URL": "https://p.dingjianyun.com/dingjian/",
        "ERP_SECRET": "your_secret",
        "ERP_CU_ID": "your-cu-id",
        "ERP_USER_ID": "your-user-id",
        "ERP_DC": "your_dc"
      }
    }
  }
}
```

## 上传 WorkBuddy

1. 先把 `erp-property-mcp` **发布到 PyPI**（`mcp.json` 使用 `uvx erp-property-mcp`）
2. 运行环境需已安装 **uv**（提供 `uvx` 命令）
3. 打包并提交：

```bash
./scripts/pack-connector.sh
# 产出 dist/erp-property-connector.zip
```

`auth_mode: token`：用户安装后填写 ERP 凭证，注入为环境变量。  
同步类工具可能较慢，`timeout` 已设为 120s。

## 鉴权

鼎尖第三方 SHA1 签名（`djthirdsign`），无需 Bearer Token。详见 [`erp-property-mcp/README.md`](erp-property-mcp/README.md)。
