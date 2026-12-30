#!/usr/bin/env bash
# 打包 WorkBuddy 连接器上传 zip
# 上传前请先将 erp-integral-mcp 发布到 PyPI（mcp.json 使用 uvx）
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="${ROOT}/dist/erp-integral-connector.zip"
STAGE="${ROOT}/dist/staging"

# 保留 dist/pypi 构建产物，只重建连接器 staging
rm -rf "${ROOT}/dist/staging" "${OUT}"
mkdir -p "${STAGE}/skills/erp-integral-stats" "${ROOT}/dist"

cp "${ROOT}/connector-meta.json" "${STAGE}/"
cp "${ROOT}/mcp.json" "${STAGE}/"
cp "${ROOT}/token-schema.json" "${STAGE}/"
cp "${ROOT}/icon.svg" "${STAGE}/"
cp "${ROOT}/skills/erp-integral-stats/SKILL.md" "${STAGE}/skills/erp-integral-stats/"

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
echo "Reminder: publish Python package to PyPI first: cd . && python -m build && twine upload dist/*"
unzip -l "${OUT}"
