# mikan-batch-dl

Batch YouTube video downloader using yt-dlp.

## Setup

One-time setup:

```
python3 -m venv venv
venv/bin/pip install -r requirements.txt
```

Before each session, activate the venv:

```
source venv/bin/activate
```

## Usage

From a text file of URLs:

```
python mikan.py --input-file <input_file> --output-directory <output_dir>
```

From a Firefox bookmark folder:

```
python mikan.py --use-firefox-bookmark "<folder_name>" --output-directory <output_dir>
```

### Arguments

- `--input-file` — plain text file with one YouTube URL per line
- `--use-firefox-bookmark` — name of a Firefox bookmark folder; all bookmarks in it are downloaded. Works while Firefox is open. (Mutually exclusive with `--input-file`.)
- `--output-directory` — directory where downloaded videos are saved

Downloaded files are named: `<channel> - <title> [<video_id>].mkv`

yt-dlp is automatically updated to the latest version on each run.

## Web UI

```
python webapp.py            # then open http://127.0.0.1:5000  (--port to change)
```

- Enter the input file and output directory, then click **Start downloads**.
- Shows per-video status, live percent/speed/ETA, and the overall progress.
- Errors and warnings from yt-dlp go to the log. The log and settings are saved in `mikan_web_state.json`.
- **Options** has a field for extra yt-dlp arguments, added before the URL.
- **Clear all logs & settings** resets everything (it is disabled while a run is going).
- The server only listens on localhost.

## Requirements

- Python 3.8+
- [ffmpeg](https://ffmpeg.org/) on your PATH
