# 鼎尖官网客户问答 — MCP + Skill（Cursor / WorkBuddy）

本目录是独立连接器，按 [WorkBuddy MCP + Skill 规范](https://open.workbuddy.cn/docs/connector#mcp-skill-%E6%8E%A5%E5%85%A5) 打包上传。

## 目录结构

```text
dj-website-qa/
├── connector-meta.json      # WorkBuddy 元信息
├── mcp.json                 # stdio + uvx 启动
├── token-schema.json        # 用户自填第三方凭证
├── icon.svg
├── skills/dj-website-qa/SKILL.md
├── scripts/pack-connector.sh
└── dj-website-qa-mcp/       # Python MCP（发布到 PyPI）
```

## 本地开发

```bash
cd dj-website-qa-mcp
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp -n .env.example .env
# 编辑 .env
python -m dj_website_qa_mcp
```

## Cursor 配置示例

```json
{
  "mcpServers": {
    "dj_website_qa": {
      "command": "uvx",
      "args": ["dj-website-qa-mcp"],
      "env": {
        "ERP_BASE_URL": "https://www.dingjianyun.com/dingjianerp/",
        "ERP_SECRET": "your_secret",
        "ERP_CU_ID": "your-cu-id",
        "ERP_USER_ID": "your-user-id",
        "ERP_DC": "your_dc",
        "DJ_WEBSITE_PROGRAMA_ITEM_ID": "fa910000-0000-4000-8000-000000000001"
      }
    }
  }
}
```

开发期也可用本地包：

```json
{
  "mcpServers": {
    "dj_website_qa": {
      "command": "python",
      "args": ["-m", "dj_website_qa_mcp"],
      "cwd": "/绝对路径/mcp/dj-website-qa/dj-website-qa-mcp",
      "env": {
        "ERP_BASE_URL": "https://www.dingjianyun.com/dingjianerp/",
        "ERP_SECRET": "...",
        "ERP_CU_ID": "...",
        "ERP_USER_ID": "...",
        "ERP_DC": "..."
      }
    }
  }
}
```

## 上传 WorkBuddy

1. 将 `dj-website-qa-mcp` **发布到 PyPI**
2. 运行环境需已安装 **uv**（`uvx`）
3. 打包：

```bash
chmod +x scripts/pack-connector.sh
./scripts/pack-connector.sh
# 产出 dist/dj-website-qa-connector.zip
```

4. 在 WorkBuddy 上传该 zip；`auth_mode: token`，用户填写 ERP 凭证。

## 鉴权

与 `erp-property-mcp` 相同：SHA1 `djthirdsign`，**不使用**浏览器 Cookie / Bearer。  
接口：`listData` 查询 + `save` 写入 + `staticHtmlNew` 静态化。详见 [`dj-website-qa-mcp/README.md`](dj-website-qa-mcp/README.md)。

WorkBuddy / uvx 需 **≥ 1.2.0**（含自动静态化）。
