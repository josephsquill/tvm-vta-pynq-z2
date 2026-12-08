#!/usr/bin/env python3
"""Render an asciinema v2 cast to GIF (Pillow) and/or MP4 (system ffmpeg, if installed).

Replays the recorded terminal output through pyte (a terminal emulator) and draws each screen
state with Pillow. Timing comes from the cast (already idle-limited at record time).

  python3 scripts/cast_to_video.py media/vta_demo.cast --gif media/vta_demo.gif --mp4 media/vta_demo.mp4
"""
import argparse, json, os, shutil, subprocess, sys, tempfile
import pyte
from PIL import Image, ImageDraw, ImageFont

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
FONT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
BG, FG = (30, 30, 30), (212, 212, 212)
NAMED = {  # normal, bright
    "black": ((0, 0, 0), (102, 102, 102)), "red": ((205, 49, 49), (241, 76, 76)),
    "green": ((13, 188, 121), (35, 209, 139)), "brown": ((229, 229, 16), (245, 245, 67)),
    "blue": ((36, 114, 200), (59, 142, 234)), "magenta": ((188, 63, 188), (214, 112, 214)),
    "cyan": ((17, 168, 205), (41, 184, 219)), "white": ((229, 229, 229), (255, 255, 255)),
}


def color(name, default, bold=False):
    if name == "default":
        return default
    if name.startswith("bright") and name[6:] in NAMED:
        return NAMED[name[6:]][1]
    if name in NAMED:
        return NAMED[name][1 if bold else 0]
    try:
        return tuple(int(name[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return default


class Renderer:
    def __init__(self, cols, rows, size, antialias):
        self.font = ImageFont.truetype(FONT, size)
        self.bold = ImageFont.truetype(FONT_B, size)
        self.cw = self.font.getsize("M")[0]
        asc, desc = self.font.getmetrics()
        self.ch = asc + desc + 2
        self.pad = 14
        w = cols * self.cw + 2 * self.pad
        h = rows * self.ch + 2 * self.pad
        self.size = (w + w % 2, h + h % 2)
        self.img = Image.new("RGB", self.size, BG)
        self.draw = ImageDraw.Draw(self.img)
        self.draw.fontmode = "L" if antialias else "1"
        self.cols, self.rows = cols, rows

    def row(self, screen, y):
        top = self.pad + y * self.ch
        self.draw.rectangle([0, top, self.size[0], top + self.ch - 1], fill=BG)
        line = screen.buffer[y]
        x = 0
        while x < self.cols:  # draw runs of cells with the same attributes
            c = line[x]
            key = (c.fg, c.bg, c.bold, c.reverse, c.underscore)
            text = c.data or " "
            x2 = x + 1
            while x2 < self.cols and (line[x2].fg, line[x2].bg, line[x2].bold, line[x2].reverse, line[x2].underscore) == key:
                text += line[x2].data
                x2 += 1
            fg, bg = color(c.fg, FG, c.bold), color(c.bg, BG)
            if c.reverse:
                fg, bg = bg, fg
            left = self.pad + x * self.cw
            if bg != BG:
                self.draw.rectangle([left, top, self.pad + x2 * self.cw - 1, top + self.ch - 1], fill=bg)
            if text.strip():
                self.draw.text((left, top + 1), text, font=self.bold if c.bold else self.font, fill=fg)
            if c.underscore:
                self.draw.line([left, top + self.ch - 2, self.pad + x2 * self.cw - 1, top + self.ch - 2], fill=fg)
            x = x2

    def frame(self, screen):
        for y in sorted(screen.dirty):
            if y < self.rows:
                self.row(screen, y)
        screen.dirty.clear()
        out = self.img.copy()
        cur = screen.cursor
        if not cur.hidden and cur.x < self.cols and cur.y < self.rows:
            l, t = self.pad + cur.x * self.cw, self.pad + cur.y * self.ch
            ImageDraw.Draw(out).rectangle([l, t, l + self.cw - 1, t + self.ch - 1], outline=FG)
        return out


UNTIL = None  # stop after the first output event containing this text (drops the tmux teardown)


def frames(cast, size, antialias, fps):
    lines = open(cast).read().splitlines()
    hdr = json.loads(lines[0])
    events = [json.loads(l) for l in lines[1:] if l.strip()]
    events = [(t, d) for t, kind, d in events if kind == "o"]
    limit = hdr.get("idle_time_limit")  # asciinema v2 stores -i in the header; players apply it
    if limit:
        out, shift, prev = [], 0.0, 0.0
        for t, d in events:
            shift += max(0.0, (t - prev) - limit)
            prev = t
            out.append((t - shift, d))
        events = out
    if UNTIL:
        end = next((k for k, (_, d) in enumerate(events) if UNTIL in d), len(events) - 1)
        events = events[:end + 1]
    screen = pyte.Screen(hdr["width"], hdr["height"])
    stream = pyte.Stream(screen)
    r = Renderer(hdr["width"], hdr["height"], size, antialias)
    out, i, step = [], 0, 1.0 / fps
    while i < len(events):
        t0 = events[i][0]
        while i < len(events) and events[i][0] < t0 + step:  # merge bursts into one frame
            stream.feed(events[i][1])
            i += 1
        out.append((t0, r.frame(screen)))
    return out, r.size


def durations(fr, hold):
    return [(fr[k + 1][0] if k + 1 < len(fr) else fr[k][0] + hold) - fr[k][0] for k in range(len(fr))]


def write_gif(cast, path, size, hold):
    fr, _ = frames(cast, size, antialias=False, fps=10)
    durs = [max(20, int(round(d * 1000 / 10.0)) * 10) for d in durations(fr, hold)]
    pal_img = Image.new("P", (1, 1))  # fixed palette: theme colours only (no antialiasing)
    cols = [BG, FG] + [c for pair in NAMED.values() for c in pair]
    flat = [v for c in cols for v in c]
    pal_img.putpalette(flat + flat[-3:] * (256 - len(cols)))
    imgs = [im.quantize(palette=pal_img) for _, im in fr]
    imgs[0].save(path, save_all=True, append_images=imgs[1:], duration=durs, loop=0)
    return sum(durs) / 1000.0, len(imgs)


def write_mp4(cast, path, size, hold, fps=25):
    ff = shutil.which("ffmpeg")
    if not ff:
        print("ffmpeg not installed: skipping MP4 (sudo apt-get install -y ffmpeg)")
        return None
    fr, _ = frames(cast, size, antialias=True, fps=fps)
    durs = durations(fr, hold)
    with tempfile.TemporaryDirectory() as td:
        listing = []
        for k, (_, im) in enumerate(fr):
            p = os.path.join(td, "f%05d.png" % k)
            im.save(p)
            listing.append("file '%s'\nduration %.4f" % (p, durs[k]))
        listing.append("file '%s'" % os.path.join(td, "f%05d.png" % (len(fr) - 1)))
        lst = os.path.join(td, "list.txt")
        open(lst, "w").write("\n".join(listing) + "\n")
        subprocess.run([ff, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst,
                        "-vf", "fps=%d,format=yuv420p" % fps, "-c:v", "libx264", "-crf", "20",
                        "-movflags", "+faststart", path], check=True)
    return sum(durs)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cast")
    ap.add_argument("--gif")
    ap.add_argument("--mp4")
    ap.add_argument("--font-size", type=int, default=16)
    ap.add_argument("--hold", type=float, default=3.0, help="seconds to hold the last frame")
    ap.add_argument("--until", help='end the video at the first output containing this text, e.g. "Demo done"')
    ap.add_argument("--snapshot", nargs=2, metavar=("SECONDS", "PNG"), help="save the frame shown at SECONDS")
    a = ap.parse_args()
    UNTIL = a.until
    if a.snapshot:
        fr, _ = frames(a.cast, a.font_size, True, 10)
        t = float(a.snapshot[0])
        [im for t0, im in fr if t0 <= t][-1].save(a.snapshot[1])
    if a.gif:
        secs, n = write_gif(a.cast, a.gif, a.font_size, a.hold)
        print("GIF %s: %d frames, %.1f s, %.1f MB" % (a.gif, n, secs, os.path.getsize(a.gif) / 1e6))
    if a.mp4:
        secs = write_mp4(a.cast, a.mp4, a.font_size, a.hold)
        if secs:
            print("MP4 %s: %.1f s, %.1f MB" % (a.mp4, secs, os.path.getsize(a.mp4) / 1e6))
    sys.exit(0)
