#!/usr/bin/env bash
# 打包合并后的 erp-mcp WorkBuddy 连接器
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
exec "${ROOT}/erp-mcp/scripts/pack-connector.sh"
