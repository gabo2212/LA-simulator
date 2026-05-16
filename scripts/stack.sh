#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APP_MODULE="local_phase2.local_npc_server:app"
HOST="${HOST:-127.0.0.1}"
PORT="${PORT:-8000}"
VENV_DIR="${VENV_DIR:-$ROOT_DIR/.venv}"
PYTHON_BIN="$VENV_DIR/bin/python"
PIP_BIN="$VENV_DIR/bin/pip"
UVICORN_BIN="$VENV_DIR/bin/uvicorn"
RUNTIME_DIR="$ROOT_DIR/var"
PID_FILE="$RUNTIME_DIR/stack.pid"
LOG_FILE="$RUNTIME_DIR/stack.log"
URL="http://$HOST:$PORT/"

usage() {
  cat <<EOF
Downtown NPC local stack

Usage:
  scripts/stack.sh start      Create venv if needed and start UI/backend
  scripts/stack.sh stop       Stop the running UI/backend
  scripts/stack.sh restart    Stop, then start
  scripts/stack.sh status     Show process and health status
  scripts/stack.sh logs       Follow backend logs
  scripts/stack.sh open       Print the local UI URL

Environment:
  HOST=$HOST
  PORT=$PORT
  VENV_DIR=$VENV_DIR

URL:
  $URL
EOF
}

ensure_runtime_dir() {
  mkdir -p "$RUNTIME_DIR"
}

pid_value() {
  if [[ -f "$PID_FILE" ]]; then
    cat "$PID_FILE"
  fi
}

is_running() {
  local pid="${1:-$(pid_value || true)}"
  [[ -n "${pid:-}" ]] && kill -0 "$pid" 2>/dev/null
}

ensure_venv() {
  if [[ ! -x "$PYTHON_BIN" ]]; then
    echo "Creating virtual environment at $VENV_DIR"
    python3 -m venv "$VENV_DIR"
  fi

  if [[ ! -x "$UVICORN_BIN" ]]; then
    echo "Installing local Phase 2 requirements"
    "$PIP_BIN" install -r "$ROOT_DIR/local_phase2/requirements.txt"
  fi
}

start_stack() {
  ensure_runtime_dir

  if is_running; then
    echo "Stack is already running at $URL (pid $(pid_value))"
    return
  fi

  ensure_venv

  echo "Starting Downtown NPC stack at $URL"
  cd "$ROOT_DIR"
  if command -v setsid >/dev/null 2>&1; then
    setsid "$UVICORN_BIN" "$APP_MODULE" --host "$HOST" --port "$PORT" > "$LOG_FILE" 2>&1 &
  else
    nohup "$UVICORN_BIN" "$APP_MODULE" --host "$HOST" --port "$PORT" > "$LOG_FILE" 2>&1 &
  fi
  local pid=$!
  echo "$pid" > "$PID_FILE"

  sleep 1
  if is_running "$pid"; then
    echo "Started pid $pid"
    echo "Logs: $LOG_FILE"
    echo "Open: $URL"
  else
    echo "Failed to start. Last logs:"
    tail -n 40 "$LOG_FILE" || true
    rm -f "$PID_FILE"
    exit 1
  fi
}

stop_stack() {
  local pid
  pid="$(pid_value || true)"

  if [[ -z "${pid:-}" ]]; then
    echo "No pid file found. Stack does not appear to be running."
    return
  fi

  if ! is_running "$pid"; then
    echo "Pid $pid is not running. Cleaning pid file."
    rm -f "$PID_FILE"
    return
  fi

  echo "Stopping Downtown NPC stack pid $pid"
  kill "$pid"

  for _ in {1..20}; do
    if ! is_running "$pid"; then
      rm -f "$PID_FILE"
      echo "Stopped."
      return
    fi
    sleep 0.2
  done

  echo "Process did not exit cleanly; forcing stop."
  kill -9 "$pid" 2>/dev/null || true
  rm -f "$PID_FILE"
}

status_stack() {
  local pid
  pid="$(pid_value || true)"

  if is_running "$pid"; then
    echo "RUNNING pid $pid"
    echo "URL: $URL"
    if command -v curl >/dev/null 2>&1; then
      echo "Health:"
      curl -fsS "$URL" >/dev/null && curl -fsS "http://$HOST:$PORT/health" || true
      echo
    fi
  else
    echo "STOPPED"
    [[ -f "$PID_FILE" ]] && echo "Stale pid file: $PID_FILE"
    return 0
  fi
}

logs_stack() {
  ensure_runtime_dir
  touch "$LOG_FILE"
  tail -f "$LOG_FILE"
}

case "${1:-}" in
  start)
    start_stack
    ;;
  stop)
    stop_stack
    ;;
  restart)
    stop_stack
    start_stack
    ;;
  status)
    status_stack
    ;;
  logs)
    logs_stack
    ;;
  open)
    echo "$URL"
    ;;
  -h|--help|help|"")
    usage
    ;;
  *)
    echo "Unknown command: $1" >&2
    usage >&2
    exit 2
    ;;
esac
