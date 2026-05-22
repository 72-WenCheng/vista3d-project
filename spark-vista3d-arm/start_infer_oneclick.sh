#!/usr/bin/env bash
set -euo pipefail

# 一键启动 Spark 推理服务
# 默认目录结构：
#   ~/vista3d-arm/
#     infer_api.py
#     model_repo/
#     .venv/
#     logs/

ROOT="${ROOT:-$HOME/vista3d-arm}"
INFER_PY="${INFER_PY:-$ROOT/infer_api.py}"
VENV="${VENV:-$ROOT/.venv}"
MODEL_REPO="${MODEL_REPO:-$ROOT/model_repo}"
HOST="${HOST:-0.0.0.0}"
PORT="${PORT:-9000}"
LOG_DIR="${LOG_DIR:-$ROOT/logs}"
PID_FILE="$LOG_DIR/infer_api.pid"
LOG_FILE="$LOG_DIR/infer_api_$(date +%F).log"

launch_terminal_if_needed() {
  if [[ -n "${INFER_ONECLICK_IN_TERMINAL:-}" || -t 1 ]]; then
    return 0
  fi
  local term
  local bash_cmd
  bash_cmd="exec \"$0\"; echo; echo '按回车键关闭此窗口...'; read -r"
  for term in x-terminal-emulator gnome-terminal konsole xfce4-terminal lxterminal mate-terminal alacritty urxvt xterm; do
    if command -v "$term" >/dev/null 2>&1; then
      case "$term" in
        x-terminal-emulator)
          env INFER_ONECLICK_IN_TERMINAL=1 "$term" -e bash -lc "$bash_cmd" >/dev/null 2>&1 &
          return 0
          ;;
        gnome-terminal)
          env INFER_ONECLICK_IN_TERMINAL=1 "$term" -- bash -lc "$bash_cmd" >/dev/null 2>&1 &
          return 0
          ;;
        konsole)
          env INFER_ONECLICK_IN_TERMINAL=1 "$term" --noclose -e bash -lc "$bash_cmd" >/dev/null 2>&1 &
          return 0
          ;;
        xfce4-terminal)
          env INFER_ONECLICK_IN_TERMINAL=1 "$term" --hold -e bash -lc "$bash_cmd" >/dev/null 2>&1 &
          return 0
          ;;
        *)
          env INFER_ONECLICK_IN_TERMINAL=1 "$term" -e bash -lc "$bash_cmd" >/dev/null 2>&1 &
          return 0
          ;;
      esac
    fi
  done
  return 1
}

launch_terminal_if_needed



mkdir -p "$LOG_DIR"

echo "=== VISTA3D Infer OneClick Start ==="
echo "[INFO] ROOT=$ROOT"
echo "[INFO] INFER_PY=$INFER_PY"
echo "[INFO] VENV=$VENV"
echo "[INFO] MODEL_REPO=$MODEL_REPO"
echo "[INFO] HOST=$HOST PORT=$PORT"
echo "[INFO] LOG_FILE=$LOG_FILE"

if [[ ! -f "$INFER_PY" ]]; then
  echo "[ERROR] 未找到 infer_api.py: $INFER_PY"
  exit 1
fi

if [[ ! -d "$MODEL_REPO" ]]; then
  echo "[ERROR] 未找到 model_repo: $MODEL_REPO"
  exit 1
fi

if [[ ! -f "$VENV/bin/activate" ]]; then
  echo "[ERROR] 未找到虚拟环境: $VENV"
  exit 1
fi

if [[ -f "$PID_FILE" ]]; then
  OLD_PID="$(cat "$PID_FILE" 2>/dev/null || true)"
  if [[ -n "$OLD_PID" ]] && kill -0 "$OLD_PID" 2>/dev/null; then
    echo "[INFO] 推理服务已在运行，PID=$OLD_PID"
    echo "[INFO] 日志文件: $LOG_FILE"
    exit 0
  fi
fi

LSOF_CMD="$(command -v lsof || true)"
if [[ -n "$LSOF_CMD" ]]; then
  if "$LSOF_CMD" -i ":$PORT" >/dev/null 2>&1; then
    echo "[ERROR] 端口 $PORT 已被占用，请先释放端口。"
    exit 1
  fi
elif command -v ss >/dev/null 2>&1 && ss -ltn | grep -Eq ":$PORT$"; then
  echo "[ERROR] 端口 $PORT 已被占用，请先释放端口。"
  exit 1
else
  echo "[WARN] 未找到 lsof/ss，跳过端口占用检查"
fi

# shellcheck disable=SC1090
source "$VENV/bin/activate"
export PYTHONPATH="$MODEL_REPO:${PYTHONPATH:-}"
echo "[INFO] PYTHONPATH=$PYTHONPATH"
PYTHON_BIN="$VENV/bin/python"
if [[ ! -x "$PYTHON_BIN" ]]; then
  echo "[ERROR] 未找到虚拟环境 Python: $PYTHON_BIN"
  exit 1
fi
if ! "$PYTHON_BIN" -m uvicorn --help >/dev/null 2>&1; then
  echo "[ERROR] 未找到 uvicorn，请在虚拟环境中安装"
  exit 1
fi
echo "[INFO] PYTHON=$PYTHON_BIN"
"$PYTHON_BIN" --version || true

# 快速依赖检查，便于排障
"$PYTHON_BIN" - <<'PY'
from importlib import util
mods = ["fastapi", "uvicorn", "torch", "nibabel", "pydicom", "nrrd"]
missing = [m for m in mods if util.find_spec(m) is None]
if missing:
    print(f"[ERROR] 缺少依赖: {missing}")
    raise SystemExit(1)
print("[INFO] 依赖检查通过")
PY

cd "$ROOT"
nohup "$PYTHON_BIN" -m uvicorn infer_api:app --host "$HOST" --port "$PORT" >>"$LOG_FILE" 2>&1 &
echo $! >"$PID_FILE"

sleep 1
if kill -0 "$(cat "$PID_FILE")" 2>/dev/null; then
  echo "[OK] 推理服务启动成功"
  echo "[OK] PID: $(cat "$PID_FILE")"
  echo "[OK] 健康检查: http://127.0.0.1:$PORT/health"
  echo "[OK] 日志文件: $LOG_FILE"
  echo ""
  echo "=== 显示实时日志（关闭此窗口将停止监听）==="
  tail -f "$LOG_FILE"
else
  echo "[ERROR] 启动失败，请查看日志: $LOG_FILE"
  exit 1
fi