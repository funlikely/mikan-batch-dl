# mikan-batch-dl

Batch YouTube video downloader using yt-dlp.

## Usage

```
python mikan.py <input_file> <output_dir>
```

- `input_file` — plain text file with one YouTube URL per line
- `output_dir` — directory where downloaded videos are saved

Downloaded files are named: `<channel> - <title> [<video_id>].mkv`

yt-dlp is automatically updated to the latest version on each run.

## Requirements

```
pip install yt-dlp
```
