"""Local web front end for mikan.

Run:  python webapp.py   then open http://127.0.0.1:5000
"""
import json
import re
import shlex
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory

from mikan import build_ytdlp_cmd

APP_DIR = Path(__file__).resolve().parent
STATE_FILE = APP_DIR / "mikan_web_state.json"
MAX_LOGS = 2000
MAX_OUTPUT_LINES = 300
SLEEP_BETWEEN = 5

DEFAULT_SETTINGS = {
    "source": "file",  # "file" = read input_file, "list" = use url_list
    "input_file": "",
    "url_list": "",
    "output_directory": "",
    "extra_args": "",
    "update_ytdlp": True,
}

PROGRESS_RE = re.compile(r"\[download\]\s+([\d.]+)%(?:\s+of\s+~?\s*(\S+))?(?:.*?at\s+(\S+))?(?:.*?ETA\s+(\S+))?")
DEST_RE = re.compile(r"\[(?:download|Merger)\].*?(?:Destination:|Merging formats into)\s+\"?(.+?)\"?$")

app = Flask(__name__, static_folder=None)
lock = threading.Lock()


# ---------- persistent state (settings + logs) ----------

def load_state():
    if STATE_FILE.exists():
        try:
            data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
            return {
                "settings": {**DEFAULT_SETTINGS, **data.get("settings", {})},
                "logs": data.get("logs", [])[-MAX_LOGS:],
            }
        except (OSError, ValueError):
            pass
    return {"settings": dict(DEFAULT_SETTINGS), "logs": []}


state = load_state()


def save_state():
    tmp = STATE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2), encoding="utf-8")
    tmp.replace(STATE_FILE)


def log(level, msg, url=None):
    entry = {"ts": datetime.now().isoformat(timespec="seconds"), "level": level, "msg": msg}
    if url:
        entry["url"] = url
    with lock:
        state["logs"].append(entry)
        del state["logs"][:-MAX_LOGS]
        save_state()


# ---------- in-memory run state ----------

def empty_run():
    return {
        "running": False,
        "stopping": False,
        "items": [],
        "current": None,
        "started": None,
        "finished": None,
        "output": [],
    }


run = empty_run()
current_proc = None


def add_output(line):
    with lock:
        run["output"].append(line)
        del run["output"][:-MAX_OUTPUT_LINES]


def run_downloads(urls, output_dir: Path, extra_args, update_first):
    global current_proc
    try:
        if update_first:
            log("info", "Updating yt-dlp...")
            r = subprocess.run(
                [sys.executable, "-m", "pip", "install", "--upgrade", "yt-dlp"],
                capture_output=True, text=True,
            )
            if r.returncode != 0:
                log("warning", f"yt-dlp update failed: {r.stderr.strip()[-500:]}")
            else:
                log("info", "yt-dlp is up to date.")

        output_dir.mkdir(parents=True, exist_ok=True)

        for i, url in enumerate(urls):
            if run["stopping"]:
                break
            item = run["items"][i]
            with lock:
                run["current"] = i
                item["status"] = "downloading"
            cmd = build_ytdlp_cmd(url, output_dir, ["--newline", *extra_args])
            add_output(f"$ {shlex.join(cmd)}")
            log("info", f"Downloading ({i + 1}/{len(urls)})", url)

            errors = []
            current_proc = subprocess.Popen(
                cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace", bufsize=1,
            )
            for raw in current_proc.stdout:
                line = raw.rstrip()
                if not line:
                    continue
                m = PROGRESS_RE.search(line)
                if m:
                    with lock:
                        item["percent"] = float(m.group(1))
                        item["size"] = m.group(2)
                        item["speed"] = m.group(3)
                        item["eta"] = m.group(4)
                    continue  # don't flood the console with progress lines
                d = DEST_RE.search(line)
                if d:
                    with lock:
                        item["file"] = Path(d.group(1)).name
                add_output(line)
                if line.startswith("ERROR:"):
                    errors.append(line)
                    log("error", line, url)
                elif line.startswith("WARNING:"):
                    log("warning", line, url)
            rc = current_proc.wait()
            current_proc = None

            with lock:
                if run["stopping"]:
                    item["status"] = "stopped"
                elif rc == 0:
                    item["status"] = "done"
                    item["percent"] = 100.0
                else:
                    item["status"] = "error"
                    item["error"] = errors[-1] if errors else f"yt-dlp exited with code {rc}"
            if item["status"] == "error" and not errors:
                log("error", item["error"], url)
            elif item["status"] == "done":
                log("info", "Finished", url)

            if i < len(urls) - 1 and not run["stopping"]:
                for _ in range(SLEEP_BETWEEN * 10):
                    if run["stopping"]:
                        break
                    time.sleep(0.1)
    except Exception as e:  # keep the server alive no matter what
        log("error", f"Run crashed: {e!r}")
    finally:
        with lock:
            stopped = run["stopping"]
            for item in run["items"]:
                if item["status"] in ("pending", "downloading"):
                    item["status"] = "skipped"
            run["running"] = False
            run["stopping"] = False
            run["current"] = None
            run["finished"] = datetime.now().isoformat(timespec="seconds")
        done = sum(1 for it in run["items"] if it["status"] == "done")
        failed = sum(1 for it in run["items"] if it["status"] == "error")
        log("error" if failed else "info",
            f"Run {'stopped' if stopped else 'finished'}: {done} done, {failed} failed, {len(run['items'])} total")


# ---------- routes ----------

@app.get("/")
def index():
    return send_from_directory(APP_DIR / "web", "index.html")


@app.get("/api/status")
def status():
    since = request.args.get("log_since", default=0, type=int)
    with lock:
        logs = state["logs"]
        return jsonify({
            "settings": state["settings"],
            "logs": logs[since:] if since <= len(logs) else logs,
            "log_count": len(logs),
            "run": run,
        })


@app.post("/api/settings")
def update_settings():
    data = request.get_json(force=True) or {}
    with lock:
        for key in DEFAULT_SETTINGS:
            if key in data:
                state["settings"][key] = data[key]
        save_state()
    return jsonify(state["settings"])


@app.post("/api/start")
def start():
    global run
    data = request.get_json(force=True) or {}
    with lock:
        if run["running"]:
            return jsonify({"error": "A run is already in progress."}), 409
        for key in DEFAULT_SETTINGS:
            if key in data:
                state["settings"][key] = data[key]
        save_state()
        settings = dict(state["settings"])

    output_dir_str = settings["output_directory"].strip()
    if not output_dir_str:
        return jsonify({"error": "Output directory is required."}), 400
    try:
        extra_args = shlex.split(settings["extra_args"])
    except ValueError as e:
        return jsonify({"error": f"Could not parse extra yt-dlp arguments: {e}"}), 400

    if settings["source"] == "list":
        text = settings["url_list"]
        source_desc = "pasted list"
    else:
        if not settings["input_file"].strip():
            return jsonify({"error": "Input file is required."}), 400
        input_file = Path(settings["input_file"].strip()).expanduser()
        if not input_file.is_file():
            log("error", f"Input file not found: {input_file}")
            return jsonify({"error": f"Input file not found: {input_file}"}), 400
        text = input_file.read_text(encoding="utf-8")
        source_desc = str(input_file)

    urls = [
        line.strip()
        for line in text.splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    if not urls:
        return jsonify({"error": f"No URLs found in {source_desc}."}), 400

    with lock:
        run = empty_run()
        run["running"] = True
        run["started"] = datetime.now().isoformat(timespec="seconds")
        run["items"] = [{"url": u, "status": "pending", "percent": 0.0} for u in urls]
    log("info", f"Starting run: {len(urls)} URL(s) from {source_desc} -> {output_dir_str}")

    threading.Thread(
        target=run_downloads,
        args=(urls, Path(output_dir_str).expanduser(), extra_args, settings["update_ytdlp"]),
        daemon=True,
    ).start()
    return jsonify({"ok": True, "count": len(urls)})


@app.post("/api/stop")
def stop():
    with lock:
        if not run["running"]:
            return jsonify({"error": "Nothing is running."}), 409
        run["stopping"] = True
    proc = current_proc
    if proc and proc.poll() is None:
        proc.terminate()
    log("warning", "Stop requested by user.")
    return jsonify({"ok": True})


@app.post("/api/clear")
def clear():
    global run
    with lock:
        if run["running"]:
            return jsonify({"error": "Stop the current run before clearing."}), 409
        state["settings"] = dict(DEFAULT_SETTINGS)
        state["logs"] = []
        run = empty_run()
        save_state()
    return jsonify({"ok": True})


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="mikan web front end")
    parser.add_argument("--port", type=int, default=5000)
    args = parser.parse_args()
    print(f"mikan web UI: http://127.0.0.1:{args.port}")
    app.run(host="127.0.0.1", port=args.port, threaded=True)
