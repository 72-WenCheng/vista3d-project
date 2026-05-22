#!/usr/bin/env bash
set -euo pipefail

ROOT="${ROOT:-$HOME/vista3d-arm}"
LOG_DIR="${LOG_DIR:-$ROOT/logs}"
PID_FILE="$LOG_DIR/infer_api.pid"
LATEST_LOG="$(ls -1t "$LOG_DIR"/infer_api_*.log 2>/dev/null | head -n 1 || true)"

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

pause_if_terminal() {
  if [[ -t 0 ]] && [[ "${INFER_ONECLICK_PROMPTED:-0}" != 1 ]] && { [[ -n "${INFER_ONECLICK_IN_TERMINAL:-}" ]] || [[ -z "${PS1:-}" ]]; }; then
    INFER_ONECLICK_PROMPTED=1
    echo
    echo "按回车键关闭此窗口..."
    read -r _
  fi
}
trap pause_if_terminal EXIT


echo "=== VISTA3D Infer OneClick Stop ==="
echo "[INFO] ROOT=$ROOT"
echo "[INFO] PID_FILE=$PID_FILE"

if [[ ! -f "$PID_FILE" ]]; then
  echo "[INFO] 未找到 PID 文件，推理服务可能未运行。"
  if [[ -n "$LATEST_LOG" ]]; then
    echo "[INFO] 最近日志: $LATEST_LOG"
  fi
  exit 0
fi

PID="$(cat "$PID_FILE" 2>/dev/null || true)"
if [[ -z "$PID" ]]; then
  echo "[INFO] PID 文件为空。"
  rm -f "$PID_FILE"
  exit 0
fi

if kill -0 "$PID" 2>/dev/null; then
  kill "$PID"
  sleep 1
  if kill -0 "$PID" 2>/dev/null; then
    kill -9 "$PID" || true
  fi
  echo "[OK] 已停止推理服务，PID=$PID"
else
  echo "[INFO] 进程不存在，清理 PID 文件。"
fi

rm -f "$PID_FILE"
if [[ -n "$LATEST_LOG" ]]; then
  echo "[INFO] 最近日志: $LATEST_LOG"
fi

echo
pause_if_terminal
