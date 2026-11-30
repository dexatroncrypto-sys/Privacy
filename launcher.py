"""Portable setup and start helper. Run with Python 3.10 or newer."""
import argparse
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import urllib.error
import venv
import webbrowser

BASE = Path(__file__).resolve().parent
VENV = BASE / '.venv'
PYTHON = VENV / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
URL = 'http://127.0.0.1:8765/'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--update', action='store_true', help='Update Python packages, then exit')
    args = parser.parse_args()
    if sys.version_info < (3, 10):
        raise SystemExit('Python 3.10 or newer is required.')
    os.chdir(BASE)
    if os.name != 'nt': os.umask(0o077)
    if not all(shutil.which(x) for x in ('ffmpeg', 'ffprobe')):
        raise SystemExit('Install FFmpeg (including ffprobe) first, then reopen this launcher. See START-HERE.md.')
    if not PYTHON.exists():
        print('Creating the private Python environment...', flush=True)
        venv.EnvBuilder(with_pip=True).create(VENV)
    if args.update or not (VENV / '.grabber-installed').exists():
        print('Installing/updating application dependencies...', flush=True)
        subprocess.check_call([str(PYTHON), '-m', 'pip', 'install', '--upgrade', '-r', str(BASE / 'requirements.txt')])
        (VENV / '.grabber-installed').touch()
    if args.update:
        print('Update complete. Launch again to start the app.'); return
    env = os.environ.copy()
    env.update(GRABBER_BIND='127.0.0.1', GRABBER_PORT='8765', GRABBER_HOSTS='127.0.0.1,localhost')
    env.setdefault('GRABBER_USER', 'dexatron')
    password = BASE / '.password'
    if not env.get('GRABBER_PASSWORD'):
        try:
            fd = os.open(password, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            pass
        else:
            with os.fdopen(fd, 'w') as f: f.write(secrets.token_urlsafe(24) + '\n')
        env['GRABBER_PASSWORD'] = password.read_text().strip()
    if len(env['GRABBER_PASSWORD']) < 16:
        raise SystemExit('Password must contain at least 16 characters.')
    if not env.get('GRABBER_DENO'):
        candidate = Path.home() / '.deno' / 'bin' / ('deno.exe' if os.name == 'nt' else 'deno')
        if shutil.which('deno'): env['GRABBER_DENO'] = shutil.which('deno')
        elif candidate.is_file(): env['GRABBER_DENO'] = str(candidate)
        else: print('Warning: Deno not found. Some YouTube downloads may fail. See START-HERE.md.')
    with socket.socket() as s:
        try: s.bind(('127.0.0.1', 8765))
        except OSError: raise SystemExit('Port 8765 is already in use. Close the existing app or other service before starting.')
    print('\nDEXATRON MEDIA GRABBER\nAddress: ' + URL + '\nUsername: ' + env['GRABBER_USER'] + '\nPassword: ' + env['GRABBER_PASSWORD'] + '\nKeep this window open. Ctrl+C stops the app.\n', flush=True)
    def open_when_ready():
        for _ in range(50):
            try:
                urllib.request.urlopen(URL, timeout=.5).close()
                return webbrowser.open(URL)
            except urllib.error.HTTPError as e:
                if e.code == 401: return webbrowser.open(URL)
            except (OSError, urllib.error.URLError): pass
            time.sleep(.2)
    threading.Thread(target=open_when_ready, daemon=True).start()
    # The child runs in the same console for Ctrl+C handling.
    command = [str(PYTHON), '-m', 'uvicorn', 'app:app', '--host', '127.0.0.1', '--port', '8765', '--workers', '1', '--no-proxy-headers']
    try: return subprocess.call(command, env=env)
    except KeyboardInterrupt: return 0

if __name__ == '__main__':
    sys.exit(main())
