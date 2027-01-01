"""Render HTML templates to PNG with headless Google Chrome."""
import base64
import functools
import html as H
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

from PIL import Image

SUPERSAMPLE = 2   # draw at 2x, shrink to the post size: crisper edges, icons and text (Oct 28)

CHROME = os.environ.get("CHROME") or next(
    (c for c in ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                 shutil.which("google-chrome"), shutil.which("google-chrome-stable"),
                 shutil.which("chromium"), shutil.which("chromium-browser")) if c and os.path.exists(c)),
    None)

SIZES = {
    "feed": (1080, 1350),    # Instagram feed 4:5
    "story": (1080, 1920),   # IG Stories / TikTok 9:16
    "reel": (1080, 1920),    # Reels: 9:16 with UI-safe padding
    "square": (1080, 1080),  # profile pic, X/Twitter, carousel covers
}


# Dec 31 (Jarvis): every frame used to fetch its fonts from Google again, so one dropped connection put a frame (or a whole Reel)
# in Arial/Times and nothing noticed. Now fonts are downloaded once per run and built into the page; if they can't be
# loaded the build stops and the next run tries again.
_FONT_LINK = re.compile(r'<link\s+href="(https://fonts\.googleapis\.com/css2\?[^"]+)"[^>]*>')
_FONT_LOCK = threading.Lock()          # frames render several at a time


def _get(url):
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=20) as r:
                return r.read()
        except OSError as e:
            err = e
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"Fonts didn't load: {err}")


@functools.lru_cache(maxsize=None)
def _font_css(url):
    css = _get(url).decode()
    files = sorted(set(re.findall(r"url\((https://fonts\.gstatic\.com/[^)]+)\)", css)))
    if not files:
        raise RuntimeError("Fonts didn't load: no font files in Google's answer")
    for f in files:
        css = css.replace(f, "data:font/" + f.rsplit(".", 1)[-1] + ";base64," + base64.b64encode(_get(f)).decode())
    return "<style>" + css + "</style>"


def inline_fonts(html):
    def swap(m):
        with _FONT_LOCK:
            return _font_css(H.unescape(m.group(1)))
    return _FONT_LINK.sub(swap, html)


def html_to_png(html, out_path, size="feed"):
    html = inline_fonts(html)
    w, h = SIZES[size]
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False) as f:
        f.write(html)
        src = f.name
    try:
        if not CHROME:
            raise RuntimeError("Google Chrome not found (set CHROME=/path/to/chrome)")
        linux = ["--no-sandbox"] if sys.platform.startswith("linux") else []
        subprocess.run([
            CHROME, *linux, "--headless=new", "--disable-gpu", "--hide-scrollbars",
            f"--force-device-scale-factor={SUPERSAMPLE}", f"--window-size={w},{h}",
            "--virtual-time-budget=6000", "--default-background-color=00000000",
            f"--screenshot={os.path.abspath(out_path)}", "file://" + src,
        ], check=True, capture_output=True, timeout=90)
    finally:
        os.unlink(src)
    if SUPERSAMPLE != 1:
        im = Image.open(out_path)
        if im.size != (w, h):
            im.resize((w, h), Image.LANCZOS).save(out_path, optimize=False)
    return out_path


# Jan 1, 2027: Instagram's profile grid shows only the middle of a cover (rows 240 to 1680 of 1920), so the first line of every headline was
# cut off on our page. The cover is now its own picture: same chart, a little smaller and lower. The video is unchanged.
GRID_TOP, GRID_BOTTOM = 240, 1680


def grid_safe(html):
    """The same page drawn so everything lands inside the part of a cover the profile grid shows."""
    bg = re.search(r"\.f\{[^}]*?background:([^;}]+)", html)
    css = ("<style>.f.tall{background:none!important;transform:translateY(20px) scale(.93);transform-origin:50% 50%}"
           + (f"body{{background:{bg.group(1).strip()}!important}}" if bg else "") + "</style>")
    return html.replace("</head>", css + "</head>", 1)


def cover_jpg(html, path):
    """Draw a Reel's cover (1080x1920 JPEG) with the headline inside the grid."""
    tmp = path[:-4] + "_tmp.png"
    html_to_png(grid_safe(html), tmp, "reel")
    Image.open(tmp).convert("RGB").save(path, "JPEG", quality=95, subsampling=0)
    os.unlink(tmp)
    return path


def outside_grid(path):
    """True if a cover has dark or colorful marks (text, logos) in the strips the grid cuts off."""
    im = Image.open(path).convert("RGB")
    w, h = im.size
    for box in ((0, 0, w, GRID_TOP), (0, GRID_BOTTOM, w, h)):
        small = im.crop(box).convert("L")
        if min(small.getdata()) < 170:
            return True
    return False
