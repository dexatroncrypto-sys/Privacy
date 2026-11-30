#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
command -v python3 >/dev/null || { echo 'Install Python 3 first'; exit 1; }
command -v ffmpeg >/dev/null && command -v ffprobe >/dev/null || { echo 'Install ffmpeg first: sudo apt install ffmpeg'; exit 1; }
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install --upgrade -r requirements.txt
if ! command -v deno >/dev/null && [[ ! -x "$HOME/.deno/bin/deno" ]] && [[ -z "${GRABBER_DENO:-}" ]]; then
  echo 'Install Deno from https://docs.deno.com/runtime/getting_started/installation/ for full YouTube support.'
fi
echo 'Setup complete. Run ./start.sh'
