"""DEXATRON Media Grabber — private, single-worker web service."""
import os, re, sys, sqlite3, secrets, shutil, signal, subprocess, threading, time
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from contextlib import contextmanager, asynccontextmanager
from typing import Literal
from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from starlette.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, Field

BASE = Path(__file__).resolve().parent
DATA = Path(os.getenv('GRABBER_DATA', str(BASE / 'data'))).expanduser().resolve()
DATA.mkdir(mode=0o700, parents=True, exist_ok=True)
DB = DATA / 'jobs.sqlite3'
USER = os.getenv('GRABBER_USER', 'dexatron')
PASSWORD = os.getenv('GRABBER_PASSWORD', '')
ALLOWED = {'.mp4', '.mp3', '.wav', '.jpg', '.jpeg', '.png', '.webp', '.vtt', '.srt'}
STOP = threading.Event()
WORKER = None
security = HTTPBasic()

@contextmanager
def db():
    c = sqlite3.connect(DB, timeout=10)
    c.row_factory = sqlite3.Row
    try:
        with c: yield c
    finally: c.close()

def init_db():
    with db() as c:
        c.execute('''CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, url TEXT NOT NULL,
            mode TEXT NOT NULL, quality INTEGER NOT NULL, start INTEGER, end INTEGER,
            language TEXT NOT NULL, status TEXT NOT NULL, message TEXT NOT NULL, created REAL NOT NULL)''')
        c.execute("UPDATE jobs SET status='failed', message='Interrupted by restart; submit again.' WHERE status='running'")

def auth(credentials: HTTPBasicCredentials = Depends(security)):
    a = secrets.compare_digest(credentials.username.encode(), USER.encode())
    b = secrets.compare_digest(credentials.password.encode(), PASSWORD.encode())
    if not (a and b):
        raise HTTPException(401, 'Incorrect credentials', headers={'WWW-Authenticate': 'Basic'})

def write_guard(request: Request):
    # A cross-origin HTML form cannot supply this header; no CORS is enabled.
    if request.headers.get('x-grabber-request') != '1': raise HTTPException(403, 'Missing request header')

def normalize_url(raw):
    try:
        u = urlsplit(raw.strip())
        if u.scheme != 'https' or u.username or u.password or u.port not in (None, 443): raise ValueError()
        host = u.hostname
        if host == 'youtu.be': vid = u.path.strip('/')
        elif host in ('youtube.com', 'www.youtube.com', 'm.youtube.com', 'music.youtube.com'):
            if u.path == '/watch': vid = parse_qs(u.query).get('v', [''])[0]
            elif re.fullmatch(r'/(shorts|live|embed)/[^/]+/?', u.path): vid = u.path.strip('/').split('/')[1]
            else: raise ValueError()
        else: raise ValueError()
        if not re.fullmatch(r'[A-Za-z0-9_-]{11}', vid): raise ValueError()
        return 'https://www.youtube.com/watch?v=' + vid
    except (ValueError, AttributeError):
        raise ValueError('Use an HTTPS YouTube video, Shorts or youtu.be link (not a playlist or channel).')

class Submission(BaseModel):
    urls: list[str] = Field(min_length=1, max_length=10)
    mode: Literal['video','mp3','wav','thumbnail','subtitles'] = 'video'
    quality: Literal[720,1080,2160] = 1080
    start: int | None = Field(default=None, ge=0, le=14400)
    end: int | None = Field(default=None, ge=1, le=14400)
    language: str = Field(default='en', pattern=r'^[a-zA-Z]{2,3}(?:-[a-zA-Z0-9]{2,8})?$')
    authorized: bool = False

def files_for(job_id):
    folder = DATA / job_id
    if not folder.is_dir() or folder.is_symlink(): return []
    return sorted(p for p in folder.iterdir() if p.is_file() and not p.is_symlink() and p.suffix.lower() in ALLOWED)

def command(job, folder):
    cmd = [sys.executable, '-m', 'yt_dlp', '--ignore-config', '--no-playlist', '--no-cache-dir',
           '--no-progress', '--newline', '--restrict-filenames', '--no-overwrites', '--socket-timeout', '20',
           '--retries', '3', '--fragment-retries', '3', '--match-filter', '!is_live & duration <=? 14400',
           '--max-filesize', '2G', '--output', str(folder / '%(title).100s [%(id)s].%(ext)s')]
    deno = os.getenv('GRABBER_DENO') or shutil.which('deno')
    if deno: cmd += ['--js-runtimes', 'deno:' + deno]
    mode = job['mode']
    if mode == 'video':
        h = job['quality']
        cmd += ['-f', f'bv*[height<={h}]+ba/b[height<={h}]', '-S', 'vcodec:h264,acodec:aac',
                '--merge-output-format', 'mp4', '--recode-video', 'mp4']
    elif mode in ('mp3','wav'):
        cmd += ['-f', 'ba/b', '-x', '--audio-format', mode]
        if mode == 'mp3': cmd += ['--audio-quality', '0']
    elif mode == 'thumbnail':
        cmd += ['--skip-download', '--write-thumbnail', '--convert-thumbnails', 'jpg']
    elif mode == 'subtitles':
        cmd += ['--skip-download', '--write-subs', '--write-auto-subs', '--sub-langs', job['language'] + '.*',
                '--sub-format', 'vtt/best', '--convert-subs', 'vtt']
    if job['start'] is not None:
        cmd += ['--download-sections', f"*{job['start']}-{job['end']}"]
    return cmd + ['--', job['url']]

def finish(job_id, status, message):
    with db() as c: c.execute('UPDATE jobs SET status=?, message=? WHERE id=?', (status, message[-1000:], job_id))

def run_job(job):
    jid = job['id']; folder = DATA / jid; folder.mkdir(mode=0o700, exist_ok=True)
    log = folder / 'job.log'
    if shutil.disk_usage(DATA).free < 5 * 1024**3:
        finish(jid, 'failed', 'Less than 5 GiB free on storage.'); return
    # Override only in tests; one worker prevents competing video conversions.
    with log.open('wb') as output:
        proc = subprocess.Popen(command(job, folder), stdout=output, stderr=subprocess.STDOUT, start_new_session=(os.name != 'nt'),
                                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == 'nt' else 0)
        deadline = time.monotonic() + 3600
        while proc.poll() is None:
            if STOP.wait(0.5) or time.monotonic() > deadline:
                if os.name == 'nt':
                    try:
                        subprocess.run(['taskkill', '/PID', str(proc.pid), '/T', '/F'],
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
                    except (OSError, subprocess.TimeoutExpired):
                        pass
                    if proc.poll() is None: proc.kill()
                    proc.wait()
                else:
                    try: os.killpg(proc.pid, signal.SIGTERM)
                    except ProcessLookupError: pass
                    try: proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        try: os.killpg(proc.pid, signal.SIGKILL)
                        except ProcessLookupError: pass
                        proc.wait()
                finish(jid, 'failed', 'Interrupted or one-hour job limit reached.'); return
    expected = {'video': {'.mp4'}, 'mp3': {'.mp3'}, 'wav': {'.wav'}, 'thumbnail': {'.jpg','.jpeg'}, 'subtitles': {'.vtt','.srt'}}[job['mode']]
    if proc.returncode == 0 and any(p.suffix.lower() in expected for p in files_for(jid)):
        finish(jid, 'done', 'Ready to download.')
    else:
        with log.open('rb') as f:
            f.seek(max(0, log.stat().st_size-3000)); tail = f.read().decode('utf-8', errors='replace')
        finish(jid, 'failed', tail.strip() or 'No requested output was available.')

def worker():
    while not STOP.is_set():
        with db() as c:
            c.execute('BEGIN IMMEDIATE')
            job = c.execute("SELECT * FROM jobs WHERE status='queued' ORDER BY created LIMIT 1").fetchone()
            if job: c.execute("UPDATE jobs SET status='running',message='Downloading or converting…' WHERE id=?", (job['id'],))
        if not job: STOP.wait(0.5); continue
        try: run_job(job)
        except Exception as e: finish(job['id'], 'failed', f'{type(e).__name__}: {e}')

@asynccontextmanager
async def lifespan(app):
    global WORKER
    if len(PASSWORD) < 16: raise RuntimeError('Set GRABBER_PASSWORD to at least 16 characters; use the supplied launcher.')
    init_db(); STOP.clear()
    WORKER = threading.Thread(target=worker, daemon=True); WORKER.start()
    try: yield
    finally: STOP.set(); WORKER.join(timeout=8)

app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None,
              dependencies=[Depends(auth)])
app.add_middleware(TrustedHostMiddleware, allowed_hosts=os.getenv('GRABBER_HOSTS','localhost,127.0.0.1').split(','))

@app.middleware('http')
async def headers(request, call_next):
    response = await call_next(request)
    response.headers['Cache-Control'] = 'no-store'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'DENY'
    response.headers['Referrer-Policy'] = 'no-referrer'
    return response

@app.get('/', response_class=HTMLResponse)
def home(): return (BASE / 'index.html').read_text(encoding='utf-8')

@app.post('/api/jobs', dependencies=[Depends(write_guard)])
def submit(payload: Submission):
    if not payload.authorized: raise HTTPException(400, 'Confirm you are authorised to download this content.')
    if (payload.start is None) != (payload.end is None) or (payload.start is not None and (payload.end <= payload.start or payload.mode not in ('video','mp3','wav'))):
        raise HTTPException(400, 'Clips need both start and end seconds, with end greater than start, in video/audio mode.')
    try: urls = list(dict.fromkeys(normalize_url(u) for u in payload.urls))
    except ValueError as e: raise HTTPException(400, str(e))
    ids = []
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        count = c.execute("SELECT COUNT(*) FROM jobs WHERE status IN ('queued','running')").fetchone()[0]
        if count + len(urls) > 30: raise HTTPException(429, 'Queue is full; wait for earlier jobs.')
        for url in urls:
            jid = secrets.token_hex(16); ids.append(jid)
            c.execute('INSERT INTO jobs VALUES(?,?,?,?,?,?,?,?,?,?)', (jid, url, payload.mode, payload.quality,
                payload.start, payload.end, payload.language, 'queued', 'Waiting for worker.', time.time()))
    return {'ids': ids}

@app.get('/api/jobs')
def jobs():
    with db() as c: rows = c.execute('SELECT * FROM jobs ORDER BY created DESC LIMIT 100').fetchall()
    return [{**dict(j), 'files': [{'name': p.name, 'size': p.stat().st_size} for p in files_for(j['id'])] if j['status']=='done' else []} for j in rows]

def get_job(job_id):
    if not re.fullmatch(r'[0-9a-f]{32}', job_id): raise HTTPException(404)
    with db() as c: job = c.execute('SELECT * FROM jobs WHERE id=?', (job_id,)).fetchone()
    if not job: raise HTTPException(404)
    return job

@app.get('/api/jobs/{job_id}/files/{name}')
def download(job_id: str, name: str):
    job = get_job(job_id)
    if job['status'] != 'done': raise HTTPException(404)
    path = next((p for p in files_for(job_id) if p.name == name), None)
    if path is None: raise HTTPException(404)
    return FileResponse(path, filename=path.name, media_type='application/octet-stream')

@app.delete('/api/jobs/{job_id}', dependencies=[Depends(write_guard)])
def delete(job_id: str):
    get_job(job_id)
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        row = c.execute('SELECT status FROM jobs WHERE id=?',(job_id,)).fetchone()
        if not row: raise HTTPException(404)
        if row['status'] == 'running': raise HTTPException(409, 'Job is running.')
        folder = DATA / job_id
        if folder.exists(): shutil.rmtree(folder)
        c.execute('DELETE FROM jobs WHERE id=?',(job_id,))
    return {'deleted': True}
