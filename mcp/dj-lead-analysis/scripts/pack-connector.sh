#!/usr/bin/env bash
# 打包 WorkBuddy 连接器上传 zip
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="${ROOT}/dist/dj-lead-analysis-connector.zip"
STAGE="${ROOT}/dist/staging"

rm -rf "${ROOT}/dist"
mkdir -p "${STAGE}/skills/dj-lead-analysis"

cp "${ROOT}/connector-meta.json" "${STAGE}/"
cp "${ROOT}/mcp.json" "${STAGE}/"
cp "${ROOT}/token-schema.json" "${STAGE}/"
cp "${ROOT}/icon.svg" "${STAGE}/"
cp "${ROOT}/skills/dj-lead-analysis/SKILL.md" "${STAGE}/skills/dj-lead-analysis/"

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
echo "Reminder: publish Python package to PyPI first: cd dj-lead-analysis-mcp && python -m build && twine upload dist/*"
unzip -l "${OUT}"
