import argparse
import subprocess
import sys
from pathlib import Path


def update_yt_dlp():
    print("Updating yt-dlp...")
    result = subprocess.run(
        [sys.executable, "-m", "pip", "install", "--upgrade", "yt-dlp"],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        print(f"Warning: yt-dlp update failed:\n{result.stderr}", file=sys.stderr)
    else:
        print("yt-dlp is up to date.")


def download_videos(input_file: Path, output_dir: Path):
    urls = [line.strip() for line in input_file.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not urls:
        print("No URLs found in input file.")
        return

    output_dir.mkdir(parents=True, exist_ok=True)

    output_template = str(output_dir / "%(uploader)s - %(title)s [%(id)s].%(ext)s")

    for url in urls:
        print(f"\nDownloading: {url}")
        cmd = [
            sys.executable, "-m", "yt_dlp",
            "--format", "bestvideo+bestaudio/best",
            "--merge-output-format", "mkv",
            "--output", output_template,
            url,
        ]
        print(f"Command: {' '.join(cmd)}")
        result = subprocess.run(cmd)
        if result.returncode != 0:
            print(f"Error downloading {url}", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(
        description="Batch download YouTube videos listed in a file using yt-dlp."
    )
    parser.add_argument("--input-file", type=Path, required=True, help="Text file with one YouTube URL per line")
    parser.add_argument("--output-directory", type=Path, required=True, help="Directory to save downloaded videos")
    args = parser.parse_args()

    if not args.input_file.is_file():
        print(f"Error: input file not found: {args.input_file}", file=sys.stderr)
        sys.exit(1)

    update_yt_dlp()
    download_videos(args.input_file, args.output_directory)


if __name__ == "__main__":
    main()
