#!/usr/bin/env bash
# Codespaces / 远程开发专用启动脚本
#
# 与 bootstrap.sh 的区别：不装依赖、不跑测试，只做「建库 → 起服务」，
# 适合在已经 `--install-only` 过一次的容器里反复使用。
#
# 用法：
#   bash scripts/dev.sh             # 建库 + 起服务（0.0.0.0:8000）
#   bash scripts/dev.sh --prepare   # 只建库灌种子（devcontainer postAttach 用）
#   bash scripts/dev.sh --port 8080 # 换端口
set -euo pipefail

cd "$(dirname "$0")/.."

PY=${PYTHON:-python3}
if ! command -v "$PY" > /dev/null 2>&1; then
  PY=python
fi

PORT=8000
MODE=serve
while [ $# -gt 0 ]; do
  case "$1" in
    --prepare) MODE=prepare ;;
    --port) PORT="${2:?--port 需要一个数字}"; shift ;;
    *) echo "未知参数：$1" >&2; exit 2 ;;
  esac
  shift
done

echo "==> 初始化数据库（幂等，已有数据不会重复写入）"
$PY -m app.db.seed

if [ "$MODE" = "prepare" ]; then
  exit 0
fi

# 端口被占用时先提示，避免 uvicorn 抛一堆栈让人误以为代码坏了
if command -v curl > /dev/null 2>&1 && curl -sf "http://127.0.0.1:$PORT/api/health" > /dev/null 2>&1; then
  echo "!! 端口 $PORT 上已经有服务在跑，直接访问即可。"
  echo "   如需重启：先 pkill -f 'uvicorn app.main:app' 再执行本脚本。"
  exit 0
fi

# 必须监听 0.0.0.0：127.0.0.1 在容器里只有容器自己能看到，端口转发会 502/401
echo "==> 启动服务： http://0.0.0.0:$PORT"
echo "    Codespaces：https://\${CODESPACE_NAME}-${PORT}.\${GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN}"
echo "    或点下方「端口」面板里 ${PORT} 的 🌐 图标（首次请把可见性设为 Public）"
echo ""

exec $PY -m uvicorn app.main:app --host 0.0.0.0 --port "$PORT" --reload
