"""Paycheck Math Reels engine: chart animates from frame 1 under a hook, holds, loops. Original beat."""
import os
import re
import shutil
import subprocess
import sys
import tempfile

from PIL import Image

from .music import make_beat, make_pm
from .render import cover_jpg, html_to_png

FPS = 30


def ffmpeg_exe():
    try:
        import imageio_ffmpeg
    except ImportError:
        exe = shutil.which("ffmpeg")
        if exe:
            return exe
        subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "imageio-ffmpeg"], check=True)
        import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


STEP = 1 / 30          # one video frame: every animation step is its own frame (smooth, Oct 31)


def _render_all(htmls, work):
    """Render frames 4 at a time (each is its own headless Chrome) and return their PNG paths in order."""
    from concurrent.futures import ThreadPoolExecutor
    paths = [os.path.join(work, f"{i:03d}.png") for i in range(len(htmls))]
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(lambda hp: html_to_png(hp[0], hp[1], "reel"), zip(htmls, paths)))
    return paths


def _ease(x):
    return 1 - (1 - x) ** 3  # ease-out cubic


START_P = 0.35  # frame 1 already shows bars + numbers mid-motion (viewers leave around 3s)


END_SECONDS = 2.0       # Dec 29: the closing beat (light.ending): who we are, what's next, why to follow


def make_reel(out_dir, name, hook, chart_html, tag, seed, hold=4.0, end_html=None):
    """Motion from frame 1: the chart is already a third built and moving under the hook headline,
    finishes fast, holds so it can be read (~4.8s total). chart_html(p) -> HTML.
    `hook` and `tag` are baked into chart_html by the caller. end_html(p) -> HTML adds a closing beat after the hold; the
    cover stays the finished chart. Returns (mp4, cover_jpg)."""
    os.makedirs(out_dir, exist_ok=True)
    work = tempfile.mkdtemp(prefix="reel_")
    steps = 24                                               # 0.8s build-in at 30 fps, starting at t=0
    frames = _render_all([chart_html(START_P + (1 - START_P) * _ease(i / (steps - 1))) for i in range(steps)], work)
    seq = [(f, STEP) for f in frames]  # (png, seconds)
    last_chart = seq[-1][0]
    seq.append((last_chart, hold))                           # hold long enough to read
    if end_html:
        os.makedirs(os.path.join(work, "end"), exist_ok=True)
        ends = _render_all([end_html((i + 1) / 8) for i in range(8)], os.path.join(work, "end"))
        seq += [(f, STEP) for f in ends[:-1]] + [(ends[-1], END_SECONDS)]
    total = sum(s for _, s in seq)
    audio = os.path.join(work, "beat.wav")
    # TEST Oct 31: reach fell from ~110 to 2-49 per Reel starting with the first jazz Reel (Oct 26 4:12pm), with
    # nothing else changed; suspect Instagram's audio matching. Back to the pre-Oct-26 beat for a few days to confirm.
    # Jazz (owner's pick): make_pm(audio, total + 0.2, seed, "jazz", chime_at=total - hold)
    make_beat(audio, total + 0.2, seed)
    listing = os.path.join(work, "frames.txt")
    with open(listing, "w") as f:
        for path, secs in seq:
            f.write(f"file '{path}'\nduration {secs:.3f}\n")
        f.write(f"file '{seq[-1][0]}'\n")  # concat demuxer needs the last file repeated
    mp4 = os.path.join(out_dir, f"{name}.mp4")
    subprocess.run([ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", listing,
                    "-i", audio, "-vf", f"fps={FPS},format=yuv420p", "-c:v", "libx264", "-preset", "medium",
                    "-crf", "14", "-profile:v", "high", "-c:a", "aac", "-b:a", "192k", "-ar", "44100",
                    "-shortest", "-movflags", "+faststart", mp4], check=True)
    cover = os.path.join(out_dir, f"{name}_cover.jpg")
    cover_jpg(chart_html(1.0), cover)                        # drawn to fit the profile grid (render.grid_safe)
    shutil.rmtree(work, ignore_errors=True)
    return mp4, cover


def video_checks(rep, mp4):
    """Instagram Reels requirements + sanity: 9:16 1080x1920, 3-90s, has audio, < 20MB (CDN limit)."""
    name = os.path.basename(mp4)
    if not rep.require(os.path.exists(mp4), f"{name}: rendered", "video missing"):
        return
    size_mb = os.path.getsize(mp4) / 1e6
    rep.require(0.2 < size_mb < 20, f"{name}: file size", f"{size_mb:.1f} MB")
    info = subprocess.run([ffmpeg_exe(), "-hide_banner", "-i", mp4], capture_output=True, text=True).stderr
    dur = re.search(r"Duration: (\d+):(\d+):([\d.]+)", info)
    secs = int(dur.group(1)) * 3600 + int(dur.group(2)) * 60 + float(dur.group(3)) if dur else 0
    rep.require(3 <= secs <= 90, f"{name}: duration", f"{secs:.1f}s (needs 3-90s)")
    rep.require("1080x1920" in info, f"{name}: 1080x1920", "wrong resolution")
    rep.require("Audio: aac" in info, f"{name}: has audio", "no AAC audio track")
    rep.require("Video: h264" in info, f"{name}: H.264 video", "wrong codec")


