#!/usr/bin/env bash
# 打包 WorkBuddy 连接器上传 zip
# 上传前请先将 erp-mcp 发布到 PyPI（mcp.json 使用 uvx）
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="${ROOT}/dist/erp-connector.zip"
STAGE="${ROOT}/dist/staging"

rm -rf "${ROOT}/dist/staging" "${OUT}"
mkdir -p "${STAGE}/skills/erp-call-qc" "${STAGE}/skills/erp-integral-stats" "${STAGE}/skills/erp-property-query" "${STAGE}/skills/erp-deal-stats" "${ROOT}/dist"

cp "${ROOT}/connector-meta.json" "${STAGE}/"
cp "${ROOT}/mcp.json" "${STAGE}/"
cp "${ROOT}/token-schema.json" "${STAGE}/"
cp "${ROOT}/icon.svg" "${STAGE}/"
cp "${ROOT}/skills/erp-call-qc/SKILL.md" "${STAGE}/skills/erp-call-qc/"
cp "${ROOT}/skills/erp-integral-stats/SKILL.md" "${STAGE}/skills/erp-integral-stats/"
cp "${ROOT}/skills/erp-property-query/SKILL.md" "${STAGE}/skills/erp-property-query/"
cp "${ROOT}/skills/erp-deal-stats/SKILL.md" "${STAGE}/skills/erp-deal-stats/"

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
