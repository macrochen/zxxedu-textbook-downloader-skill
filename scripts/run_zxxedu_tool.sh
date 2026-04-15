#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILL_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
VENV_PYTHON="$SKILL_DIR/.venv/bin/python"

if [[ ! -x "$VENV_PYTHON" ]]; then
  echo "Missing virtual environment: $SKILL_DIR/.venv" >&2
  echo "Create it with: python3 -m venv $SKILL_DIR/.venv" >&2
  exit 1
fi

if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <info|download> [args...]" >&2
  exit 1
fi

mode="$1"
shift

case "$mode" in
  info)
    exec "$VENV_PYTHON" "$SCRIPT_DIR/textbook_info.py" "$@"
    ;;
  download)
    exec "$VENV_PYTHON" "$SCRIPT_DIR/pdf_book_download_from_zxxeducn.py" "$@"
    ;;
  *)
    echo "Unknown mode: $mode" >&2
    echo "Usage: $0 <info|download> [args...]" >&2
    exit 1
    ;;
esac
