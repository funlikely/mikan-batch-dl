import argparse
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path
from time import sleep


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


def find_firefox_places_db():
    profiles_dir = Path.home() / "AppData" / "Roaming" / "Mozilla" / "Firefox" / "Profiles"
    if not profiles_dir.exists():
        raise FileNotFoundError(f"Firefox profiles directory not found: {profiles_dir}")
    candidates = (
        sorted(profiles_dir.glob("*.default-release"))
        + sorted(profiles_dir.glob("*.default"))
        + sorted(p for p in profiles_dir.iterdir() if p.is_dir())
    )
    seen = set()
    for candidate in candidates:
        if candidate in seen:
            continue
        seen.add(candidate)
        db = candidate / "places.sqlite"
        if db.exists():
            return db
    raise FileNotFoundError("Could not find Firefox places.sqlite in any profile")


def get_urls_from_bookmark_folder(folder_name):
    places_db = find_firefox_places_db()
    print(f"Reading bookmarks from: {places_db}")

    with tempfile.NamedTemporaryFile(suffix=".sqlite", delete=False) as tmp:
        tmp_path = Path(tmp.name)
    shutil.copy2(places_db, tmp_path)

    try:
        conn = sqlite3.connect(str(tmp_path))
        cur = conn.cursor()

        # type=2 is a folder, type=1 is a bookmark
        cur.execute(
            "SELECT id FROM moz_bookmarks WHERE title = ? AND type = 2 LIMIT 1",
            (folder_name,),
        )
        row = cur.fetchone()
        if row is None:
            conn.close()
            raise ValueError(f"Bookmark folder not found: '{folder_name}'")
        folder_id = row[0]

        cur.execute(
            """
            SELECT p.url
            FROM moz_bookmarks b
            JOIN moz_places p ON b.fk = p.id
            WHERE b.parent = ? AND b.type = 1
            ORDER BY b.position
            """,
            (folder_id,),
        )
        urls = [row[0] for row in cur.fetchall()]
        conn.close()
    finally:
        tmp_path.unlink()

    return urls


def build_ytdlp_cmd(url, output_dir: Path, extra_args=None):
    """Build the yt-dlp command for one URL. Shared by the CLI and the web app."""
    output_template = str(output_dir / "%(uploader)s - %(title)s [%(id)s].%(ext)s")
    return [
        sys.executable, "-m", "yt_dlp",
        "--format", "bestvideo+bestaudio/best",
        "--cookies-from-browser", "firefox",
        "--merge-output-format", "mkv",
        "--remote-components", "ejs:github",
        "--output", output_template,
        *(extra_args or []),
        url,
    ]


def download_videos(urls, output_dir: Path):
    if not urls:
        print("No URLs to download.")
        return

    output_dir.mkdir(parents=True, exist_ok=True)

    for url in urls:
        print(f"\nDownloading: {url}")
        cmd = build_ytdlp_cmd(url, output_dir)
        print(f"Command: {' '.join(cmd)}")
        result = subprocess.run(cmd)
        if result.returncode != 0:
            print(f"Error downloading {url}", file=sys.stderr)

        print(f"Sleep for 5 seconds.")
        sleep(5)


def main():
    parser = argparse.ArgumentParser(
        description="Batch download YouTube videos using yt-dlp."
    )
    parser.add_argument("--input-file", type=Path, help="Text file with one YouTube URL per line")
    parser.add_argument("--output-directory", type=Path, required=True, help="Directory to save downloaded videos")
    parser.add_argument("--use-firefox-bookmark", metavar="FOLDER", help="Firefox bookmark folder name to read URLs from (replaces --input-file)")
    args = parser.parse_args()

    if args.use_firefox_bookmark and args.input_file:
        parser.error("specify either --input-file or --use-firefox-bookmark, not both")
    if not args.use_firefox_bookmark and not args.input_file:
        parser.error("must specify either --input-file or --use-firefox-bookmark")

    if args.use_firefox_bookmark:
        try:
            urls = get_urls_from_bookmark_folder(args.use_firefox_bookmark)
        except (FileNotFoundError, ValueError) as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(1)
        print(f"Found {len(urls)} bookmark(s) in folder '{args.use_firefox_bookmark}'.")
    else:
        if not args.input_file.is_file():
            print(f"Error: input file not found: {args.input_file}", file=sys.stderr)
            sys.exit(1)
        urls = [
            line.strip()
            for line in args.input_file.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]

    update_yt_dlp()
    download_videos(urls, args.output_directory)


if __name__ == "__main__":
    main()
