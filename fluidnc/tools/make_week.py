"""Build the week of layered pictures (pic_week.py): one ornate picture a day, drawn slowly.

    python tools/make_week.py                      all seven days, checked
    python tools/make_week.py Tue Sat              only those days
    python tools/make_week.py --hours 17.5         the whole job, cleaning included (default 17.5:
                                                   started at 03:00, done by about 20:30)
    python tools/make_week.py --film               also previews/Week_<Day>.gif, a picture of the
                                                   table after each layer, and previews/Week.png
    python tools/make_week.py Mon --film --mp4     and the film as .mp4

Writes, per day, to patterns/week/<Day>/ (the card has the same folders: /week/<Day>/):
    Week_<Day>.gcode           the picture: its five layers one after another at a slow feed,
                               starting from the corner X max, Y min (the viewer's top left).
    Week_<Day>_s0 .. _s7       the job to start: the standard cleaning for step N of the levelling
                               rotation (Hilbert, level, Hilbert, level at the normal speed),
                               then the picture. Home Assistant starts
                               week/<Day>/Week_<Day>_s<step>.gcode, step = make_level.step_for(date).

Nine files per folder on purpose. The controller builds a listing of the whole folder in
memory after every upload and delete, and on 30 Dec 2026 it crashed twice doing that for the
root folder with 100 to 130 files in it (README, "Crashes"). Small folders keep that listing
small; keep new series out of the root the same way.

The slow feed is worked out per day so that every day ends at about the same time; the
picture file sets the normal feed again on its last line. Nothing here talks to the table.

The films need Pillow and numpy (and OpenCV for --mp4); the jobs need neither.
"""
import contextlib
import datetime
import io
import math
import os
import sys

import analyze
import make_backgrounds as bg
import make_level
import pic_carpet as C
import pic_week as Wk
from sandlib import (BALL, FEED, H, OUT_GCODE, OUT_PNG, SETUP, W, XMAX, XMIN, YMAX, YMIN, clean, comment, path_length)

NAME = "Week"
FOLDER = "week"                      # patterns/week/<Day>/ here, /week/<Day>/ on the card
HOME = (XMAX, YMIN)                 # where every cleaning job ends and every picture starts: the viewer's top left
STEPS = len(make_level.SCHEDULE)


# ------------------------------------------------------------------ jobs
def write_job(folder, name, notes, segments, feed):
    """segments: ("call", file) | ("moves", points, slow) | ("note", text). Slow moves run at `feed`."""
    os.makedirs(os.path.join(OUT_GCODE, folder), exist_ok=True)
    path = os.path.join(OUT_GCODE, folder, name + ".gcode")
    with open(path, "w", newline="\n") as fh:
        fh.write("; %s\n" % name)
        for n in notes:
            fh.write("\n".join(comment(n)) + "\n")
        fh.write("; Table area X %g..%g  Y %g..%g mm, ball %s mm\n" % (XMIN, XMAX, YMIN, YMAX, BALL))
        fh.write("$SD/Run=/%s.gcode\n" % SETUP)
        current = FEED
        for seg in segments:
            if seg[0] == "call":
                fh.write("$SD/Run=/%s.gcode\n" % seg[1])
                current = FEED                      # the called file ran Setup
                continue
            if seg[0] == "note":
                fh.write("\n".join(comment(seg[1])) + "\n")
                continue
            want = feed if seg[2] else FEED
            if want != current:
                fh.write("G1 F%d\n" % want)
                current = want
            for x, y in seg[1]:
                assert XMIN - 1e-6 <= x <= XMAX + 1e-6 and YMIN - 1e-6 <= y <= YMAX + 1e-6, (name, x, y)
                fh.write("G1 X%.3f Y%.3f\n" % (x, y))
        if current != FEED:
            fh.write("G1 F%d\n" % FEED)
    return path


def hm(minutes):
    return "%d h %02d min" % (minutes // 60, round(minutes % 60) % 60) if minutes >= 60 else "%d min" % round(minutes)


def prep(step):
    """The cleaning for a rotation step as [(label, points, shared file or None)], travel along
    the walls between the passes included."""
    first, second = make_level.day_plan(step)
    hil = bg.hilbert()
    passes = [("Cleaning: Hilbert curve", hil, "Clean_Hilbert"),
              ("Levelling: " + make_level.describe(*first), make_level.points(*first), make_level.name(*first)),
              ("Cleaning: Hilbert curve", hil, "Clean_Hilbert"),
              ("Levelling: " + make_level.describe(*second), make_level.points(*second), make_level.name(*second))]
    out, here = [], None
    for label, pts, name in passes:
        if here is not None:
            link = bg.wall_route(here, pts[0])
            if len(link) > 1:
                out.append(("Along the wall", list(link), None))
        out.append((label, list(pts), name))
        here = pts[-1]
    return out


def layers(day):
    """[(label, machine points)] for the day's layers, each starting where the last stopped."""
    acts = Wk.acts(day)
    out, here = [], None
    for k, (title, fn) in enumerate(acts, 1):
        pts = clean(C.to_table(fn()))
        if here is not None:
            assert math.dist(here, pts[0]) < 1.0, ("%s layer %d does not start where layer %d stopped" % (day, k, k - 1), here, pts[0])
        out.append(("%s, layer %d of %d: %s" % (Wk.title(day), k, len(acts), title), pts))
        here = pts[-1]
    return out


def timeline(day, step):
    """The whole day as [(label, layer number or 0, points)]."""
    pr = prep(step)
    tl = [(label, 0, pts) for label, pts, _ in pr]
    lay = layers(day)
    link = list(bg.wall_route(pr[-1][1][-1], HOME)) + list(bg.wall_route(HOME, lay[0][1][0]))
    if path_length(link) > 0:
        tl.append(("Along the wall", 0, link))
    return tl + [(label, k, pts) for k, (label, pts) in enumerate(lay, 1)]


def build(day, hours, feed=None):
    """The day's folder. Returns (layers, feed, {step: minutes}, files)."""
    lay = layers(day)
    folder = "%s/%s" % (FOLDER, day)
    pic = "%s_%s" % (NAME, day)
    pic_len = sum(path_length(p) for _, p in lay)
    lead = list(bg.wall_route(HOME, lay[0][1][0])) + [lay[0][1][0]]
    preps = {}
    for step in range(STEPS):
        pr = prep(step)
        home = list(bg.wall_route(pr[-1][1][-1], HOME)) + [HOME]
        preps[step] = (pr, home, (sum(path_length(p) for _, p, _ in pr) + path_length(home) + path_length(lead)) / FEED)
    if feed is None:
        feed = int(math.ceil(pic_len / (hours * 60 - max(m for _, _, m in preps.values())) / 5.0)) * 5      # rounded up: never late
        feed = max(150, min(FEED, feed))
    notes = ["%s: %s, an ornate picture built up in %d layers, one after another (tools/pic_week.py)." % (day, Wk.title(day), len(lay)),
             "Drawn at F%d on freshly cleaned sand. Starts from the corner X max, Y min. The job to start is %s_s<step>." % (feed, pic),
             "Built with: python tools/make_week.py %s --hours %g" % (day, hours)]
    segs = [("moves", lead, False)]
    for label, pts in lay:
        segs += [("note", label), ("moves", pts, True)]
    files = [write_job(folder, pic, notes, segs, feed)]
    minutes = {}
    for step in range(STEPS):
        pr, home, prep_min = preps[step]
        first, second = make_level.day_plan(step)
        minutes[step] = prep_min + pic_len / feed
        notes = ["%s: %s, for step %d of the levelling rotation. About %s in all." % (day, Wk.title(day), step, hm(minutes[step])),
                 "Cleaning first: Hilbert, %s, Hilbert, %s." % (make_level.describe(*first), make_level.describe(*second)),
                 "Then the picture, %s/%s.gcode, at F%d." % (folder, pic, feed),
                 "Built with: python tools/make_week.py %s --hours %g" % (day, hours)]
        segs = [("call", name) if name else ("moves", pts, False) for _, pts, name in pr]
        segs += [("moves", home, False), ("call", "%s/%s" % (folder, pic))]
        files.append(write_job(folder, "%s_s%d" % (pic, step), notes, segs, FEED))
    return lay, feed, minutes, files


def check(files):
    """analyze.py on every file, quietly; prints only what is wrong."""
    bad = 0
    for path in files:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            ok = analyze.analyze(path)
        if not ok:
            bad += 1
            print(buf.getvalue())
    return bad


# ------------------------------------------------------------------ sand simulation (numpy)
class Sand:
    """The same rough model as sandlib.render_values (dark groove, bright ridges, later lines
    overwrite earlier ones, drawn as the viewer sees the table), fast enough to film."""

    def __init__(self, scale):
        import numpy as np
        self.np = np
        self.scale = scale
        self.margin = 12.0
        self.w = int((W + 2 * self.margin) / scale)
        self.h = int((H + 2 * self.margin) / scale)
        gr, rr = 4.2 / scale, 7.6 / scale
        R = self.R = int(rr + 1)
        yy, xx = np.mgrid[-R:R + 1, -R:R + 1]
        d = np.hypot(xx, yy)
        self.gmask = d <= gr
        self.rmask = (d <= rr) & ~self.gmask
        self.gval = (70 + 45 * d / gr).astype(np.uint8)
        self.rval = (250 - 70 * (d - gr) / (rr - gr)).clip(0, 255).astype(np.uint8)
        self.val = np.full((self.h + 2 * R, self.w + 2 * R), 150, np.uint8)
        self.mark = np.full(self.val.shape, -1e9)
        self.s = 0.0
        self.pos = None

    def pixel(self, x, y):
        px = int((x - XMIN + self.margin) / self.scale)
        py = self.h - 1 - int((y - YMIN + self.margin) / self.scale)
        return self.w - 1 - px, self.h - 1 - py            # half a turn: seen from the far end

    def stamp(self, x, y):
        px, py = self.pixel(x, y)
        R = self.R
        v = self.val[py:py + 2 * R + 1, px:px + 2 * R + 1]
        m = self.mark[py:py + 2 * R + 1, px:px + 2 * R + 1]
        fresh = self.rmask & (self.s - m > 40.0)
        v[fresh] = self.rval[fresh]
        v[self.gmask] = self.gval[self.gmask]
        m[self.gmask] = self.s

    def move(self, a, b, upto=1.0, done=0.0):
        """Draw the part of the segment a->b between the fractions `done` and `upto`."""
        L = math.dist(a, b)
        n = max(1, int(L / self.scale))
        k0, k1 = int(done * n) + 1, int(upto * n)
        for k in range(k0, k1 + 1):
            f = k / n
            self.s += L / n
            self.stamp(a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
        f = upto
        self.pos = (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)

    def image(self):
        R = self.R
        return self.val[R:R + self.h, R:R + self.w]


def tint(grey):
    import numpy as np
    g = grey.astype(np.float32)
    return np.dstack([g, g * 0.93, g * 0.80]).astype(np.uint8)


def film(day, tl, feed, scale=1.5, frames=720, fps=24, gif_width=360, gif_every=6, mp4=False):
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont

    def font(size, bold=False):
        for f in (("segoeuib.ttf", "arialbd.ttf") if bold else ("segoeui.ttf", "arial.ttf")):
            try:
                return ImageFont.truetype(f, size)
            except OSError:
                pass
        return ImageFont.load_default()

    segs = []                                              # (a, b, minutes, label, layer)
    for label, k, pts in tl:
        f = feed if k else FEED
        for a, b in zip(pts, pts[1:]):
            d = math.dist(a, b)
            if d > 0:
                segs.append((a, b, d / f, label, k))
    total = sum(s[2] for s in segs)
    sand = Sand(scale)
    sand.pos = tl[0][2][0]
    bar = 86
    fw, fh = sand.w, sand.h + bar
    fw += fw % 2
    fh += fh % 2
    big, small = font(21, True), font(16)
    stills, shots = [], {}
    i, used, clock = 0, 0.0, 0.0                           # segment index, fraction of it drawn, minutes
    label, layer = segs[0][3], segs[0][4]
    for n in range(1, frames + 1):
        target = total * n / frames
        while i < len(segs):
            a, b, dur, label, layer = segs[i]
            left = dur * (1 - used)
            if clock + left <= target + 1e-9:
                sand.move(a, b, 1.0, used)
                clock += left
                i, used = i + 1, 0.0
                if i == len(segs) or segs[i][4] != layer:
                    shots[layer] = sand.image().copy()     # the table as each layer leaves it
                    break
            else:
                upto = used + (target - clock) / dur
                sand.move(a, b, upto, used)
                used, clock = upto, target
                break
        img = Image.new("RGB", (fw, fh), (38, 34, 30))
        img.paste(Image.fromarray(tint(sand.image())), (0, 0))
        d = ImageDraw.Draw(img)
        bx, by = sand.pixel(*sand.pos)
        r = max(3, int(BALL / 2 / scale))
        d.ellipse([bx - r, by - r, bx + r, by + r], fill=(236, 238, 242), outline=(60, 60, 66))
        y0 = sand.h
        d.text((14, y0 + 10), label, font=big, fill=(240, 228, 200))
        d.text((14, y0 + 40), "%s of %s" % (hm(clock), hm(total)), font=small, fill=(196, 184, 160))
        d.rectangle([14, y0 + 68, fw - 14, y0 + 74], fill=(74, 66, 58))
        d.rectangle([14, y0 + 68, 14 + int((fw - 28) * clock / total), y0 + 74], fill=(226, 196, 128))
        stills.append(img)
    shots[layer] = sand.image().copy()

    os.makedirs(OUT_PNG, exist_ok=True)
    made = []
    for k, grey in sorted(shots.items()):
        if k:
            p = os.path.join(OUT_PNG, "%s_%s_%d.png" % (NAME, day, k))
            Image.fromarray(tint(grey)).save(p)
            made.append(p)
    final = Image.fromarray(tint(shots[max(shots)]))
    if mp4:
        import cv2
        p = os.path.join(OUT_PNG, "%s_%s.mp4" % (NAME, day))
        vw = cv2.VideoWriter(p, cv2.VideoWriter_fourcc(*"mp4v"), fps, (fw, fh))
        for im in stills + [stills[-1]] * (fps * 4):
            vw.write(cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2BGR))
        vw.release()
        made.append(p)
    gw = gif_width
    gh = int(fh * gw / fw)
    pick = stills[gif_every - 1::gif_every]
    if pick[-1] is not stills[-1]:
        pick.append(stills[-1])
    pal = pick[-1].resize((gw, gh), Image.LANCZOS).quantize(48, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    small_frames = [im.resize((gw, gh), Image.LANCZOS).quantize(palette=pal, dither=Image.Dither.NONE) for im in pick]
    p = os.path.join(OUT_PNG, "%s_%s.gif" % (NAME, day))
    step_ms = int(1000 * gif_every / fps)
    small_frames[0].save(p, save_all=True, append_images=small_frames[1:], loop=0, optimize=False,
                         duration=[step_ms] * (len(small_frames) - 1) + [4000])
    made.append(p)
    return made, final


def sheet(finals):
    """previews/Week.png: the finished picture of every day side by side."""
    from PIL import Image, ImageDraw, ImageFont
    try:
        font = ImageFont.truetype("segoeuib.ttf", 22)
    except OSError:
        font = ImageFont.load_default()
    k = 0.62
    tiles = [(day, im.resize((int(im.width * k), int(im.height * k)), Image.LANCZOS)) for day, im in finals]
    w, h = tiles[0][1].size
    pad, cap = 14, 40
    out = Image.new("RGB", (pad + (w + pad) * len(tiles), h + cap + 2 * pad), (38, 34, 30))
    d = ImageDraw.Draw(out)
    for i, (day, im) in enumerate(tiles):
        x = pad + i * (w + pad)
        d.text((x + 2, pad), "%s  %s" % (day, Wk.title(day)), font=font, fill=(240, 228, 200))
        out.paste(im, (x, pad + cap))
    p = os.path.join(OUT_PNG, NAME + ".png")
    out.save(p)
    return p


# ------------------------------------------------------------------ main
def main(argv):
    opts = {"--hours": "17.5", "--date": None}
    flags, days = set(), []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in opts:
            opts[a] = argv[i + 1]
            i += 1
        elif a in ("--film", "--mp4"):
            flags.add(a)
        elif a in Wk.DAYS:
            days.append(a)
        else:
            print(__doc__)
            return 2
        i += 1
    days = days or list(Wk.DAYS)
    hours = float(opts["--hours"])
    files, finals = [], []
    print("%-9s %-10s %8s %6s  %-12s %s" % ("day", "picture", "path", "feed", "longest job", "from 03:00"))
    for day in days:
        lay, feed, minutes, made = build(day, hours)
        files += made
        longest = max(minutes.values())
        end = datetime.datetime(2000, 1, 1, 3, 0) + datetime.timedelta(minutes=longest)
        print("%-9s %-10s %6.0f m  F%-5d %-12s done about %s" % (day, Wk.title(day), sum(path_length(p) for _, p in lay) / 1000,
                                                                  feed, hm(longest), end.strftime("%H:%M")))
        for (label, pts) in lay:
            print("       %-46s %6.1f m  %s" % (label.split(", ", 1)[1], path_length(pts) / 1000, hm(path_length(pts) / feed)))
        if "--film" in flags:
            ref = datetime.date.fromisoformat(opts["--date"]) if opts["--date"] else datetime.date.today()
            while ref.strftime("%a") != day:
                ref += datetime.timedelta(days=1)
            made, final = film(day, timeline(day, make_level.step_for(ref)), feed, mp4="--mp4" in flags)
            finals.append((day, final))
            print("       film for %s: %s" % (ref.isoformat(), ", ".join(os.path.basename(p) for p in made)))
    bad = check(files)
    if len(finals) > 1:
        print("all finished pictures: %s" % os.path.normpath(sheet(finals)))
    print("%d files in patterns/%s/<Day>/." % (len(files), FOLDER))
    print("READY (nothing uploaded)." if not bad else "NOT READY: %d file(s) failed the check, see above." % bad)
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
