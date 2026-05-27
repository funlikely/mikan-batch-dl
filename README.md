# mikan-batch-dl

Batch YouTube video downloader using yt-dlp.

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

## Requirements

- Python 3.8+
- [ffmpeg](https://ffmpeg.org/) on your PATH
- `pip install yt-dlp`
