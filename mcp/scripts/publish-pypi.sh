#!/usr/bin/env bash
# 构建并上传 erp-property-mcp 到 PyPI（需已 pip install build twine，并完成 twine 登录）
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../erp-property-mcp" && pwd)"
cd "${ROOT}"
rm -rf dist build *.egg-info src/*.egg-info
python3 -m pip install -U build twine
python3 -m build
echo "上传正式 PyPI： python3 -m twine upload dist/*"
echo "或测试 TestPyPI： python3 -m twine upload --repository testpypi dist/*"
