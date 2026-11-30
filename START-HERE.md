# DEXATRON Media Grabber — installation guide

Version 1.1 | Personal, self-hosted browser application

Download the ZIP, extract the entire folder, and keep it somewhere writable (e.g. Documents). Do not run files from inside the ZIP. The app is free; it needs an internet connection for the initial setup and for downloading authorised media. There is no DEXATRON account or paid API.

## Windows 10 / 11

1. Install Python 3.10 or newer from https://www.python.org/downloads/windows/ (choose **Add Python to PATH** during installation).
2. Open PowerShell and install the media dependencies:

   ```powershell
   winget install --id Gyan.FFmpeg -e
   winget install --id DenoLand.Deno -e
   ```

   If winget is unavailable, use https://ffmpeg.org/download.html and https://docs.deno.com/runtime/getting_started/installation/ instead. Ensure `ffmpeg`, `ffprobe` and `deno` are available on PATH. Close and reopen the terminal after installation.
3. Double-click `START-WINDOWS.bat` in the extracted folder. The first run installs the Python dependencies automatically. Keep the terminal open.
4. The browser should open automatically. If it doesn't, visit http://127.0.0.1:8765/.
5. Use the username and password displayed in the terminal. The password is generated locally and reused each time.

## macOS

1. Install Homebrew from https://brew.sh/ if you don't already have it. Follow its instructions for adding it to PATH.
2. In Terminal, run:

   ```bash
   brew install python ffmpeg deno
   ```
3. Open Terminal in the extracted folder (or type `cd ` and drag the extracted folder into Terminal, then press Return). Run:

   ```bash
   python3 launcher.py
   ```

   Alternatively, make `START-MAC.command` executable (`chmod +x START-MAC.command`) and run it from Terminal. macOS may require explicit permission before launching downloaded scripts; review the source rather than disabling system protections.
4. Open http://127.0.0.1:8765/ if the browser does not open automatically. Use the credentials shown in the terminal.

## Linux (Ubuntu / Debian)

1. In Terminal, install prerequisites:

   ```bash
   sudo apt update
   sudo apt install python3 python3-venv ffmpeg unzip
   ```

2. Install Deno using the official instructions at https://docs.deno.com/runtime/getting_started/installation/. Make sure it is on PATH (or in `~/.deno/bin/`). Python must be 3.10 or newer.
3. Open a terminal in the extracted folder and run:

   ```bash
   python3 launcher.py
   ```

   You can also use `bash START-LINUX.sh`. Open http://127.0.0.1:8765/ if the browser does not open automatically. Use the credentials in the terminal.

## Using the app

1. Paste a YouTube video or Shorts URL. For batch jobs, enter one URL per line, up to ten.
2. Choose MP4 video, MP3 or WAV audio, thumbnail or subtitles. For video, select the maximum quality (720p, 1080p or 4K). Actual quality depends on the source.
3. Optional: expand the trim controls and enter both the start and end in seconds.
4. Confirm that you are authorised to download the content and click **Start download**.
5. When the job says **Ready**, click the file link to save it in your browser. Delete the job to remove the local server copy; this does not delete a browser download.

The app stores the queue and media in its own `data` folder. Keep this folder and `.password` private. Keep the terminal open while using the app; press Ctrl+C to stop it. Queued jobs survive a restart; interrupted jobs must be submitted again.

## Updates and troubleshooting

- Windows: double-click `UPDATE-WINDOWS.bat`; macOS/Linux: run `python3 launcher.py --update`. Stop the app before updating. Updates fetch dependencies from PyPI; they do not update the DEXATRON app itself. Keep FFmpeg and Deno updated separately.
- If a dependency is not found, run `python --version` (Windows) or `python3 --version` (Mac/Linux), `ffmpeg -version`, `ffprobe -version`, and `deno --version` in a new terminal. Install or correct PATH as needed. The first run requires access to PyPI.
- If a video fails, check the job message and the `job.log` in the corresponding `data` subfolder. YouTube changes can break downloads even with current dependencies. Some sources, subtitles, regions and formats are unavailable. No DRM or access restriction bypass is included.
- If port 8765 is in use, close the existing instance or service. The simple launcher does not choose an alternative port.
- Keep at least 5 GiB free; high-quality video and WAV output can consume substantial storage. The worker processes one job at a time, with a 30-job queue cap and a one-hour limit per job. The downloader checks a 2 GiB per-file limit when possible; this is not a hard storage quota.
- To uninstall, stop the app, save any wanted files, then delete the extracted folder. Python, Deno and FFmpeg remain installed. Do not share a used copy of the folder: share the original clean ZIP only.

## Remote access and permissions

Each copy runs on the installer's own computer, at a loopback-only address by default. It does not use the DEXATRON founder's computer, internet connection, or storage. This package is not a public hosted service, not an Android/iOS app, and not a signed native installer. Advanced Linux users can use the original `install.sh` and `start.sh` with the private remote access notes in `README.md`. Never expose the HTTP login directly to the internet. This is single-user software, not suitable for public multi-user hosting without additional isolation, quotas, TLS, rate limiting and abuse controls.

Only download content you own or are otherwise authorised to download in accordance with YouTube's terms and applicable law. No playlists, livestreams, account cookies, restricted-content bypass or other video platforms are supported.

## Technical validation

The source is included for review. Automated API tests cover authentication, URL validation, queue processing, simulated media outputs and file access/deletion. Run them in the app environment after installing `httpx` (`python -m pip install httpx`, using the app's `.venv` interpreter), then run `python -m unittest -v test_app` with that same interpreter. No actual YouTube download, Windows launch, macOS launch, or installer dependency download was tested in the packaging environment.

THE CHAIN DOESN'T LIE.
