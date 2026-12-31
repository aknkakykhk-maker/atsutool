"""Offline release check for the guide video and its chapter links.

Run python tests/guide_media.py with ffprobe and ffmpeg on PATH.
"""
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
GUIDE = (ROOT / "guide.html").read_text()
ARTICLE = (ROOT / "docs/walkthrough.md").read_text()
NOTES = GUIDE.split('<details class="filmNotes">', 1)[1].split('<div class="filmHelp">', 1)[0]


def main():
    assert '収録した時の点' in GUIDE.split('<video id="film"')[0].split('id="filmTitle"')[-1]
    href = re.search(r'id="filmFile" href="([^"]+)"', GUIDE)[1]
    movie = ROOT / urlsplit(href).path
    data = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_streams", "-show_chapters", "-of", "json", movie
    ]))
    streams = {s["codec_type"]: s for s in data["streams"]}
    video, audio = streams["video"], streams["audio"]
    assert (video["codec_name"], video["width"], video["height"]) == ("h264", 720, 1280)
    assert (audio["codec_name"], audio["sample_rate"], audio["channels"]) == ("aac", "48000", 2)
    duration = int(float(video["duration"]))
    assert abs(float(video["duration"]) - duration) < .01
    assert abs(float(audio["duration"]) - duration) < .05
    assert video["avg_frame_rate"] == "24/1" and int(video["nb_frames"]) == 24 * duration
    assert f"{duration // 60}分{duration % 60}秒" in GUIDE
    assert f"約{movie.stat().st_size / 1_000_000:.1f} MB" in GUIDE
    content = movie.read_bytes()
    assert content.index(b"moov") < content.index(b"mdat"), "metadata should precede the video"

    def clock(seconds):
        return f"{seconds // 60}:{seconds % 60:02d}"

    player = GUIDE.split('<div class="filmParts"', 1)[1].split("</div>", 1)[0]
    starts = [int(t) for t in re.findall(r'data-time="(\d+)"', player)]
    assert len(starts) == len(data["chapters"]) == 7
    for i, chapter in enumerate(data["chapters"]):
        start = starts[i]
        assert float(chapter["start_time"]) == start
        assert float(chapter["end_time"]) == (starts + [duration])[i + 1]
        assert f"<summary>{clock(start)}　{chapter['tags']['title']}</summary>" in NOTES

    cues = re.findall(r'data-time="(\d+)"><time datetime="PT(\d+)S">([^<]+)</time>([^<]+)<span>([^<]+)</span>', NOTES)
    times = [int(t) for t, *_ in cues]
    assert len(cues) == NOTES.count("<button ") == 62
    assert times == sorted(set(times)) and all(t in times for t in starts)
    assert min(b-a for a, b in zip(times, times[1:] + [duration])) >= 3
    assert ARTICLE.count("| [") >= len(cues)
    for start, seconds, label, action, caption in cues:
        if int(start) in (151, 158, 167, 200, 213):
            assert '収録した時の点' in caption
        assert start == seconds and label == clock(int(start))
        assert f"guide.html?{urlsplit(href).query}#watch/{start}) | {action} | {caption} |" in ARTICLE
    assert all(int(t) in times for t in re.findall(r'#watch/(\d+)', ARTICLE))
    print("PASS", duration, "seconds,", len(starts), "chapters,", len(times), "captions and links")

    subprocess.run([
        "ffmpeg", "-v", "error", "-xerror", "-threads", "2", "-i", movie,
        "-map", "0:v", "-map", "0:a", "-f", "null", "-"
    ], check=True)
    print("PASS full video and audio decode")


if __name__ == "__main__":
    main()
