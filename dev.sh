#!/usr/bin/env bash
# ── 统一开发启动脚本 ──
# 同时启动：云端服务(8000) + 客户端Agent(8765) + Web前端(3000)
# 用法: bash dev.sh          启动全部
#       bash dev.sh server    仅云端
#       bash dev.sh agent     仅客户端Agent
#       bash dev.sh web       仅前端
#       bash dev.sh stop      停止全部

set -e
ROOT="$(cd "$(dirname "$0")" && pwd)"
PIDS_FILE="$ROOT/.dev-pids"

# 自动检测 Python
detect_python() {
  if command -v python3 &>/dev/null; then
    echo "python3"
  elif command -v python &>/dev/null; then
    echo "python"
  elif [ -x "/e/conda/python" ]; then
    echo "/e/conda/python"
  else
    err "找不到 Python，请确保 python3 或 python 在 PATH 中"
    exit 1
  fi
}

# 颜色
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m'

log() { echo -e "${CYAN}[dev]${NC} $1"; }
ok()  { echo -e "${GREEN}[✓]${NC} $1"; }
err() { echo -e "${RED}[✗]${NC} $1"; }

# 杀进程 + 占用该端口的进程
kill_port() {
  local port=$1
  # Windows: 用 netstat 找占用端口的 PID 并杀掉
  if command -v netstat.exe &>/dev/null; then
    local pids
    pids=$(netstat.exe -ano 2>/dev/null | grep ":${port} " | grep LISTENING | awk '{print $5}' | sort -u)
    for pid in $pids; do
      if [ -n "$pid" ] && [ "$pid" != "0" ]; then
        taskkill.exe //F //PID "$pid" &>/dev/null && ok "已释放端口 $port (PID $pid)" || true
      fi
    done
  fi
}

stop_all() {
  if [ -f "$PIDS_FILE" ]; then
    log "正在停止服务..."
    while IFS= read -r pid; do
      if kill -0 "$pid" 2>/dev/null; then
        kill "$pid" 2>/dev/null || true
      fi
    done < "$PIDS_FILE"
    rm -f "$PIDS_FILE"
    sleep 1
  fi
  # 确保端口释放
  kill_port 8000
  kill_port 8765
  kill_port 3000
  ok "所有服务已停止"
}

start_server() {
  local py=$1
  kill_port 8000
  log "启动云端服务 (apps/server) → ${YELLOW}http://localhost:8000${NC}"
  cd "$ROOT"
  $py -m uvicorn apps.server.main:app --reload --port 8000 2>&1 | sed "s/^/${GREEN}[server]${NC} /" &
  echo $! >> "$PIDS_FILE"
  ok "云端服务已启动"
}

start_agent() {
  local py=$1
  kill_port 8765
  log "启动客户端 Agent (haier_agent) → ${YELLOW}http://localhost:8765${NC}"
  cd "$ROOT"
  $py -m haier_agent.main 2>&1 | sed "s/^/${YELLOW}[agent]${NC} /" &
  echo $! >> "$PIDS_FILE"
  ok "客户端 Agent 已启动"
}

start_web() {
  kill_port 3000
  log "启动 Web 前端 (web) → ${YELLOW}http://localhost:3000${NC}"
  cd "$ROOT/web"
  npx vite --port 3000 --strictPort 2>&1 | sed "s/^/${CYAN}[web]${NC} /" &
  echo $! >> "$PIDS_FILE"
  ok "Web 前端已启动"
}

# 退出时清理
cleanup() {
  echo ""
  stop_all
  exit 0
}
trap cleanup SIGINT SIGTERM

# 主逻辑
PYTHON=$(detect_python)
log "使用 Python: $PYTHON ($($PYTHON --version 2>&1))"

case "${1:-all}" in
  stop)
    stop_all
    exit 0
    ;;
  server)
    stop_all
    start_server "$PYTHON"
    wait
    ;;
  agent)
    stop_all
    start_agent "$PYTHON"
    wait
    ;;
  web)
    stop_all
    start_web
    wait
    ;;
  all)
    stop_all
    rm -f "$PIDS_FILE"
    echo ""
    echo -e "${CYAN}═══════════════════════════════════════${NC}"
    echo -e "${CYAN}  Haier Search Fund — 开发环境启动${NC}"
    echo -e "${CYAN}═══════════════════════════════════════${NC}"
    echo ""
    start_server "$PYTHON"
    sleep 2
    start_agent "$PYTHON"
    sleep 2
    start_web
    echo ""
    echo -e "${GREEN}═══════════════════════════════════════${NC}"
    echo -e "  云端服务:  ${YELLOW}http://localhost:8000${NC}"
    echo -e "  Agent:     ${YELLOW}http://localhost:8765${NC}"
    echo -e "  前端:      ${YELLOW}http://localhost:3000${NC}"
    echo -e "${GREEN}═══════════════════════════════════════${NC}"
    echo ""
    log "按 Ctrl+C 停止全部服务"
    echo ""
    wait
    ;;
  *)
    echo "用法: bash dev.sh [all|server|agent|web|stop]"
    exit 1
    ;;
esac
