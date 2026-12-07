#!/usr/bin/env python3
"""
breath_labeler.py - play videos in mpv and record one timestamp per breathing cycle with a key press.

Usage:
    python3 breath_labeler.py video1.mp4 video2.mkv ...
    python3 breath_labeler.py /path/to/folder          # every video in the folder

Keys (while the mpv window is focused):
    m             mark a breathing cycle at the current time (see MARK_KEY below)
    u             undo the last mark
    Space         pause / play          , and .   step one frame back / forward
    Left / Right  seek 5 s              [ and ]   slower / faster
    q             finish this video and go to the next one

For each video, a text file named <video name>_labels.txt is written next to the video
(tab-separated: cycle number, time in seconds, hh:mm:ss.mmm).
It is saved after every key press, and if it already exists, its marks are loaded,
so you can stop and resume later.

Needs only Python 3 and mpv (sudo dnf install mpv). No pip packages.
"""

import csv
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

# ---- Edit these to suit your labelling ----------------------------------
MARK_KEY = "m"
UNDO_KEY = "u"
VIDEO_EXTS = {".mp4", ".mkv", ".mov", ".avi", ".webm", ".m4v", ".wmv", ".flv"}
# --------------------------------------------------------------------------


def fmt_time(t: float) -> str:
    """Seconds -> hh:mm:ss.mmm"""
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}.{ms:03d}"


def out_path_for(video: Path) -> Path:
    return video.with_name(video.stem + "_labels.txt")


def load_marks(path: Path) -> list:
    if not path.exists():
        return []
    with path.open(newline="") as f:
        return [float(r["time_s"]) for r in csv.DictReader(f, delimiter="\t")]


def save_marks(path: Path, marks: list) -> None:
    tmp = path.with_suffix(".txt.tmp")
    with tmp.open("w", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["cycle", "time_s", "time_hms"])
        for n, t in enumerate(sorted(marks), 1):
            w.writerow([n, f"{t:.3f}", fmt_time(t)])
    tmp.replace(path)  # atomic, so a crash never leaves a half-written file


def collect_videos(args: list) -> list:
    videos = []
    for a in args:
        p = Path(a).expanduser()
        if p.is_dir():
            videos += sorted(f for f in p.iterdir() if f.suffix.lower() in VIDEO_EXTS)
        elif p.is_file():
            videos.append(p)
        else:
            print(f"Skipping (not found): {a}")
    return videos


class Mpv:
    """Minimal client for mpv's JSON IPC socket."""

    def __init__(self, sock_path: str):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        for _ in range(100):  # wait up to ~5 s for mpv to create the socket
            try:
                self.sock.connect(sock_path)
                break
            except (FileNotFoundError, ConnectionRefusedError):
                time.sleep(0.05)
        else:
            raise RuntimeError("Could not connect to mpv")
        self.buf = b""

    def command(self, *args) -> None:
        msg = json.dumps({"command": list(args)}) + "\n"
        try:
            self.sock.sendall(msg.encode())
        except OSError:
            pass  # mpv already closed

    def events(self):
        """Yield JSON messages from mpv until it exits."""
        while True:
            try:
                chunk = self.sock.recv(65536)
            except OSError:
                return
            if not chunk:
                return
            self.buf += chunk
            while b"\n" in self.buf:
                line, self.buf = self.buf.split(b"\n", 1)
                if line.strip():
                    try:
                        yield json.loads(line)
                    except json.JSONDecodeError:
                        pass


def label_video(video: Path, index: int, total: int) -> bool:
    """Label one video. Returns False if the user wants to stop entirely."""
    out = out_path_for(video)
    marks = load_marks(out)

    with tempfile.TemporaryDirectory() as tmp:
        sock_path = os.path.join(tmp, "mpv.sock")
        input_conf = os.path.join(tmp, "input.conf")

        # Key bindings: the mark key sends the exact playback time at the
        # moment of the key press (${=time-pos} is expanded by mpv).
        with open(input_conf, "w") as f:
            f.write(f"{MARK_KEY} script-message breathmark ${{=time-pos}}\n")
            f.write(f"{UNDO_KEY} script-message breathundo\n")

        proc = subprocess.Popen(
            [
                "mpv",
                f"--input-ipc-server={sock_path}",
                f"--input-conf={input_conf}",
                "--osd-fractions=yes",
                "--osd-level=3",       # keep the time (with ms) on screen
                "--keep-open=yes",     # don't close at the end of the video
                "--pause",             # start paused so you can get ready
                f"--title=[{index}/{total}] {video.name}",
                str(video),
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        try:
            mpv = Mpv(sock_path)
        except RuntimeError as e:
            proc.kill()
            print(f"Error: {e}")
            return False

        keys_help = f"[{MARK_KEY}] mark cycle"
        resumed = f" - resumed with {len(marks)} cycles" if marks else ""
        mpv.command("show-text", f"{keys_help}  [{UNDO_KEY}] undo  [q] next video{resumed}", 5000)
        print(f"\n[{index}/{total}] {video.name}{resumed}")

        for ev in mpv.events():
            if ev.get("event") != "client-message":
                continue
            args = ev.get("args", [])

            if args[:1] == ["breathmark"] and len(args) == 2:
                try:
                    t = float(args[1])
                except ValueError:
                    mpv.command("show-text", "No time available yet - press play first", 1500)
                    continue
                marks.append(t)
                save_marks(out, marks)
                msg = f"Cycle {len(marks)} @ {fmt_time(t)}"
                mpv.command("show-text", msg, 1500)
                print("  +", msg)

            elif args[:1] == ["breathundo"]:
                if marks:
                    t = marks.pop()
                    save_marks(out, marks)
                    msg = f"Undid mark @ {fmt_time(t)}   ({len(marks)} cycles)"
                else:
                    msg = "Nothing to undo"
                mpv.command("show-text", msg, 1500)
                print("  -", msg)

        proc.wait()

    if marks:
        print(f"  Saved {len(marks)} cycles -> {out}")
    return True


def main() -> None:
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    videos = collect_videos(sys.argv[1:])
    if not videos:
        print("No videos found.")
        sys.exit(1)

    print(f"{len(videos)} video(s) to label. Press q in mpv to move to the next one,")
    print("or Ctrl+C here to stop. Progress is saved after every key press.")

    try:
        for i, v in enumerate(videos, 1):
            if not label_video(v, i, len(videos)):
                break
    except KeyboardInterrupt:
        print("\nStopped. Everything marked so far is saved.")


if __name__ == "__main__":
    main()
