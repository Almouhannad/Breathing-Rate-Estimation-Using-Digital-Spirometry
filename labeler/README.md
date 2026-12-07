# Breathing Cycle Labeler

`breath_labeler.py` plays a video and saves a timestamp, to the millisecond, each time you press a key. Use it to mark every breathing cycle in a video.

## Setup

1. Install Python from [python.org](https://www.python.org/downloads/). In the installer, tick **Add python.exe to PATH**.
2. Download mpv for Windows from [mpv.io](https://mpv.io/installation/) and unzip it, for example to `C:\mpv`.
3. Open `breath_labeler.py` in Notepad and set the mpv path near the top:

   ```python
   MPV_PATH = r"C:\mpv\mpv.exe"
   ```

## Usage

Open the folder with the script in File Explorer, type `cmd` in the address bar and press Enter. Then run:

```
python breath_labeler.py "C:\Videos\breathing1.mp4"
```

> [!TIP]
> Type `python breath_labeler.py ` and drag the video into the window to paste its path. Give a folder instead of a file to label every video in it, one after another.

The video opens paused, with the current time shown on screen.

## Keys

| Key | Action |
| --- | --- |
| `m` | Mark a breathing cycle |
| `u` | Undo the last mark |
| `Space` | Pause / play |
| `,` / `.` | Step one frame back / forward |
| `←` / `→` | Seek 5 seconds |
| `q` | Finish this video (opens the next one) |

## Output

Marks are saved after every key press to a text file next to the video, for example `breathing1_labels.txt`:

```
cycle	time_s	time_hms
1	1.234	00:00:01.234
2	5.200	00:00:05.200
```

Run the script on the same video again to continue where you left off.

## Customization

To use a different mark key, change `MARK_KEY = "m"` at the top of the script.
