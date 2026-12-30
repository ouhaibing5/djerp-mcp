#!/usr/bin/env bash
# 打包 WorkBuddy 连接器上传 zip
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="${ROOT}/dist/bdt-slow-sql-connector.zip"
STAGE="${ROOT}/dist/staging"

rm -rf "${ROOT}/dist"
mkdir -p "${STAGE}/skills/bdt-slow-sql"

cp "${ROOT}/connector-meta.json" "${STAGE}/"
cp "${ROOT}/mcp.json" "${STAGE}/"
cp "${ROOT}/token-schema.json" "${STAGE}/"
cp "${ROOT}/icon.svg" "${STAGE}/"
cp "${ROOT}/skills/bdt-slow-sql/SKILL.md" "${STAGE}/skills/bdt-slow-sql/"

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
echo "Reminder: publish Python package to PyPI first: cd bdt-slow-sql-mcp && python -m build && twine upload dist/*"
unzip -l "${OUT}"
