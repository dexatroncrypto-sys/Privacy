# DEXATRON Media Grabber v1.1

**New users:** start with [START-HERE.md](START-HERE.md) for Windows, macOS and Linux installation. The instructions below describe the original advanced Linux/server launcher.

Private, Linux-first YouTube downloader. One worker, persistent SQLite queue, local storage, browser downloads. No paid API. Intended only for content you are authorised to download under platform terms and applicable law. No account cookies, DRM bypass, live streams or playlists. X, Instagram and TikTok are not implemented in v1.

## Setup (Debian/Ubuntu)

```bash
sudo apt update
sudo apt install python3 python3-venv ffmpeg unzip
# Install Deno from https://docs.deno.com/runtime/getting_started/installation/
unzip dexatron-media-grabber.zip
cd dexatron-media-grabber
./install.sh
./start.sh
```

Open http://127.0.0.1:8765 on the Linux host. Username `dexatron`. In a separate local terminal, run `cat .password` to retrieve the generated password. You can override it via `GRABBER_PASSWORD` (minimum 16 characters) and `GRABBER_USER`. Stop using Ctrl+C. Do not run multiple instances against the same data directory. Restart requeues nothing automatically; interrupted jobs are marked failed and can be resubmitted. Queued jobs persist.

## Access from another PC

Recommended: leave the server on loopback and use an SSH tunnel from Windows/macOS/Linux:

```bash
ssh -N -L 8765:127.0.0.1:8765 YOUR_LINUX_USER@YOUR_I3_LAN_IP
```

Then open http://127.0.0.1:8765 on that PC. This assumes SSH server access on the i3. For a phone, configure a trusted HTTPS reverse proxy or private HTTPS VPN endpoint (e.g. Tailscale Serve); set `GRABBER_HOSTS` to include that endpoint's hostname as well as `localhost,127.0.0.1`. Do not expose plain HTTP Basic authentication to the internet or untrusted networks. Do not port-forward this app. No proxy/VPN or service installation is performed automatically.

## Features and limits

- MP4 up to 720p, 1080p or 2160p when available. Actual resolution and codec depend on source. High resolutions and transcoding may be slow on the i3.
- MP3, WAV, JPG thumbnail, VTT subtitles (including auto captions if available); one mode per job.
- Optional clip start/end in seconds; cut precision depends on source keyframes. Some streams cannot be clipped.
- Batch of up to 10 links; queue capped at 30; single concurrent job; one-hour timeout; four-hour source limit when duration is known; downloader's 2 GiB per-file size check is not a hard final-output quota. Keep adequate disk space, especially for WAV and 4K. 5 GiB free-space check before each job, not a continuous quota.
- Files and job logs are saved to `data/<job-id>/` by default. `GRABBER_DATA=/your/media/path` overrides storage (keep this directory private). Delete from web UI to remove files and job. Queue UI displays most recent 100 jobs.
- Download availability is subject to YouTube changes, rights restrictions, available formats, captions and region restrictions. Some videos may fail. No attempt to bypass restrictions.
- Update downloader: `.venv/bin/python -m pip install --upgrade 'yt-dlp[default]'` while service is stopped. Deno required for full support; install/update separately.

Configuration: `GRABBER_BIND` defaults to `127.0.0.1`; `GRABBER_PORT` defaults to `8765`; `GRABBER_HOSTS` is comma-separated trusted HTTP hostnames; `GRABBER_DENO` can point to an absolute Deno executable. Run with a non-root user. No changes to BeanBot, Railway, or workload scheduler.

## Tests

`python -m unittest -v test_app` after installing requirements (also requires `httpx`, install with `.venv/bin/python -m pip install httpx`). Tests use a simulated downloader and do not fetch YouTube content. Real YouTube download acceptance must be checked on the destination machine with an authorised video.
