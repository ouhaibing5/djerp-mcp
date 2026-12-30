#!/usr/bin/env bash
# 打包 WorkBuddy 连接器上传 zip
# 上传前请先将 dj-website-qa-mcp 发布到 PyPI（mcp.json 使用 uvx）
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="${ROOT}/dist/dj-website-qa-connector.zip"
STAGE="${ROOT}/dist/staging"

rm -rf "${ROOT}/dist"
mkdir -p "${STAGE}/skills/dj-website-qa"

cp "${ROOT}/connector-meta.json" "${STAGE}/"
cp "${ROOT}/mcp.json" "${STAGE}/"
cp "${ROOT}/token-schema.json" "${STAGE}/"
cp "${ROOT}/icon.svg" "${STAGE}/"
cp "${ROOT}/skills/dj-website-qa/SKILL.md" "${STAGE}/skills/dj-website-qa/"

(
  cd "${STAGE}"
  zip -r "${OUT}" \
    connector-meta.json \
    mcp.json \
    token-schema.json \
    icon.svg \
    skills
)

echo "Wrote ${OUT}"
echo "Reminder: publish Python package to PyPI first: cd dj-website-qa-mcp && python -m build && twine upload dist/*"
unzip -l "${OUT}"
