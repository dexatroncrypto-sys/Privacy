#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
umask 077
if [[ ! -x .venv/bin/python ]]; then echo 'Run ./install.sh first.' >&2; exit 1; fi
if [[ -z "${GRABBER_PASSWORD:-}" ]]; then
  if [[ ! -f .password ]]; then .venv/bin/python -c 'import secrets; print(secrets.token_urlsafe(24))' > .password; fi
  export GRABBER_PASSWORD="$(cat .password)"
  echo 'Login user: '"${GRABBER_USER:-dexatron}"' (password stored in .password)'
fi
if [[ -z "${GRABBER_DENO:-}" && -x "$HOME/.deno/bin/deno" ]]; then export GRABBER_DENO="$HOME/.deno/bin/deno"; fi
exec .venv/bin/python -m uvicorn app:app --host "${GRABBER_BIND:-127.0.0.1}" --port "${GRABBER_PORT:-8765}" --workers 1 --no-proxy-headers
