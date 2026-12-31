"""The Carpet: an ornate picture built up in five layers over a day.

Laid out like a medallion carpet and drawn one layer at a time, each layer a separate job
that starts where the one before stopped:

    1  Ground      watered-silk ripple over the whole table, then an ogee trellis on top
    2  Borders     rope edge, a cleared band with a scrolling vine and corner quatrefoils,
                   a zigzag guard stripe
    3  Medallion   the centre is swept three times (plain spiral in, rippled bloom out,
                   plain spiral in) and then built outward ring by ring; a pendant hangs
                   above and below
    4  Corners     four quarter-medallions in the corners of the field
    5  Arabesque   tapering vines with volutes in the open field, then the frame lines again

Sand shift, as far as it is understood on this table (fluidnc/README.md): a pass of lines
carries sand toward the side it starts from, lines closer than about 8 mm move almost
nothing, and what keeps the bed level is variety. So:

  - every layer is symmetric left/right and top/bottom, so nothing is worked on one side only;
  - the ground lines go out on every second line and come back on the ones between
    (starting at the viewer's top and left, where the sand is thin);
  - every sweep has an opposite partner: spiral in / bloom out / spiral in at the centre,
    two corners swept inward and two outward, border laps inward and then a cross hatch,
    rope and frame laps once clockwise and once anticlockwise;
  - the areas are cleared with 8 mm lines, which smooth without carrying sand, and the bold
    lines on top are drawn outward from the middle where the clearing ran inward.

All of it is drawn upright around the table centre (u to the viewer's right, v up) and
turned for the table at the end. It is Monday's picture in pic_week.py; build the jobs with
tools/make_week.py.
"""
import math

import make_scenes as S
from make_advent import petal
from sandlib import CX, CY, XMAX, XMIN, YMAX, YMIN, orient

TAU = 2 * math.pi
HW, HH = (XMAX - XMIN) / 2, (YMAX - YMIN) / 2      # 420, 725

# insets from the wall
ROPE = 13.0          # centre line of the rope edge
R1 = 26.0            # outer line of the border band
BAND = 68.0          # centre line of the band (the vine)
R2 = 110.0           # inner line of the band
GUARD = 123.0        # centre line of the zigzag guard
R3 = 136.0           # frame of the field
FW, FH = HW - R3, HH - R3                          # field half size: 284, 589

MED = 245.0          # radius of the cleared disc under the medallion
RIM = 250.0          # base radius of the outer rim (its lobes reach 262)
CART = (273.0, 397.0, 40.0)                        # pendant cartouche: from v, to v, half width
FINIAL = 437.0       # tip of the pendant's finial
SPAN = 190.0         # radius of the corner pieces


# ------------------------------------------------------------------ small helpers
def rect(inset):
    hw, hh = HW - inset, HH - inset
    return [(-hw, hh), (hw, hh), (hw, -hh), (-hw, -hh)]          # TL, TR, BR, BL (clockwise)


def lap(inset, start=0, cw=True):
    """One lap of the rectangle at this inset from corner number `start` and back to it."""
    c = rect(inset)
    order = [(start + k) % 4 for k in range(5)] if cw else [(start - k) % 4 for k in range(5)]
    return [c[i] for i in order]


def ride(inset, p, q):
    """From p to q along the rectangle at this inset (both must lie on it), the shorter way."""
    return S.walk(rect(inset), p, q)


def line(a, b, step=4.0):
    n = max(1, int(math.dist(a, b) / step))
    return [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n + 1)]


def wavy(a, b, amp, waves, sign=1.0, shape=math.sin, step=2.0):
    """From a to b with a sideways wave (zero at both ends). Positive is to the left of travel."""
    L = math.dist(a, b)
    tx, ty = (b[0] - a[0]) / L, (b[1] - a[1]) / L
    n = max(8, int(L / step))
    out = []
    for k in range(n + 1):
        t = k / n
        o = sign * amp * shape(TAU * waves * t)
        out.append((a[0] + tx * L * t - ty * o, a[1] + ty * L * t + tx * o))
    return out


def tri(x):
    """Triangle wave with the period and phase of sin."""
    return 2 / math.pi * math.asin(math.sin(x))


def polar(fn, a0, a1, c=(0.0, 0.0), step=2.5):
    """r = fn(angle in radians) from a0 to a1 (radians, either direction) around c."""
    rmax = max(abs(fn(a0 + (a1 - a0) * k / 40)) for k in range(41)) or 1.0
    n = max(12, int(abs(a1 - a0) * rmax / step))
    out = []
    for k in range(n + 1):
        a = a0 + (a1 - a0) * k / n
        r = fn(a)
        out.append((c[0] + r * math.cos(a), c[1] + r * math.sin(a)))
    return out


def arch(phi):
    """Petal profile: 1 at the tip (phi = 0, pi, ...), a small point on full shoulders, falling
    to 0 at the base between two tips, where neighbouring petals meet in a sharp notch."""
    x = abs((phi + math.pi / 2) % math.pi - math.pi / 2) / (math.pi / 2)
    return 0.78 * (1.0 - x ** 2.6) + 0.22 * (1.0 - x)


def mirror(pts, sx=1, sy=1):
    return [(sx * u, sy * v) for u, v in pts]


def to_table(pts, lead_in=False):
    """Centred upright points -> machine points (half a turn for the viewer)."""
    up = [(CX + u, CY + v) for u, v in pts]
    if lead_in:
        return orient(up)
    return [(XMIN + XMAX - x, YMIN + YMAX - y) for x, y in up]


# ------------------------------------------------------------------ 1  ground
SILK_PITCH = 12.0
TRELLIS_N = 28
END1 = (-HW + 45.0, HH)                 # where the trellis stops: on the top wall


def out_and_back(count):
    """Even lines on the way out, the odd ones between them on the way back."""
    return list(range(0, count, 2)) + list(range(count - 1 if count % 2 == 0 else count - 2, 0, -2))


def silk():
    """Watered silk: rippled lines across the table, 12 mm apart, whose ripples drift in and
    out of step so the surface shows soft bands. Starts top left, ends near the top."""
    n = int(round(2 * HH / SILK_PITCH))
    pts = []
    for j, i in enumerate(out_and_back(n + 1)):
        v0 = HH - 2 * HH * i / n
        amp = min(8.0, HH - abs(v0))
        ph = 2.4 * math.sin(TAU * v0 / 520.0) + 0.9 * math.sin(TAU * v0 / 170.0)
        row = [(u, v0 + amp * math.sin(TAU * u / 230.0 + ph)) for u in [-HW + 2 * HW * k / 280 for k in range(281)]]
        row = [(-HW, v0)] + row + [(HW, v0)]
        pts += row if j % 2 == 0 else row[::-1]
    return pts


def trellis():
    """Ogee trellis: upright wavy lines 30 mm apart that lean together and apart in turn.
    Starts at the top left, ends at END1 on the top wall."""
    pts = []
    for j, i in enumerate(out_and_back(TRELLIS_N)):
        u0 = -HW + 15.0 + 30.0 * i
        sign = 1.0 if i % 2 == 0 else -1.0
        col = [(u0 + sign * 12.0 * math.sin(TAU * 14 * (HH - v) / (2 * HH)), v)
               for v in [HH - 2 * HH * k / 480 for k in range(481)]]
        pts += col if j % 2 == 0 else col[::-1]
    return pts


def act1():
    s = silk()
    t = trellis()
    return s + ride(0.0, s[-1], (-HW, HH)) + t


# ------------------------------------------------------------------ 2  borders
def zig(a, b, w, pitch=8.0):
    """Strokes across a band: from the base line a->b out by the vector w and back, ending on
    the base line at b."""
    n = int(math.dist(a, b) / pitch) | 1                   # odd, so the last stroke comes back to the base
    out = []
    for k in range(n + 1):
        p = (a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n)
        q = (p[0] + w[0], p[1] + w[1])
        out += [p, q] if k % 2 == 0 else [q, p]
    return out


def band_sweep():
    """Clears the border band twice: laps running inward, then strokes straight across it.
    Starts at the top left corner of R1 and ends there."""
    pts = []
    d = R1
    while d <= R2 + 0.1:                                    # laps, clockwise, stepping inward
        pts += lap(d)
        d += 8.0
    w = R2 - R1
    a, b, c, e = rect(R1)
    pts += [(a[0], a[1] - w)]
    pts += zig((a[0], a[1] - w), (b[0], b[1] - w), (0, w))          # top, strokes up and down
    pts += zig((b[0], b[1] - w), (c[0], c[1] + w), (-w, 0))         # right
    pts += zig((c[0], c[1] + w), (e[0], e[1] + w), (0, -w))         # bottom
    pts += zig((e[0], e[1] + w), (a[0], a[1] - w), (w, 0))          # left
    return pts + [a]


def curl(p, t, n, r0=20.0, r1=7.0, turns=1.05):
    """Hook that leaves the stem at p along the travel direction t and curls into the side
    away from n. Out and back along the same line."""
    c = (p[0] - n[0] * r0, p[1] - n[1] * r0)
    out = []
    steps = 44
    for k in range(steps + 1):
        phi = TAU * turns * k / steps
        r = r0 - (r0 - r1) * k / steps
        out.append((c[0] + r * (n[0] * math.cos(phi) + t[0] * math.sin(phi)),
                    c[1] + r * (n[1] * math.cos(phi) + t[1] * math.sin(phi))))
    return out + out[::-1]


def vine_side(a, b, waves, amp=20.0):
    """Wavy stem from a to b with a hook in every hollow."""
    L = math.dist(a, b)
    t = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    left = (-t[1], t[0])
    out = []
    marks = [(2 * m + 1) / (4.0 * waves) for m in range(2 * waves)]         # crests and troughs
    n = int(L / 2.0)
    nxt = 0
    for k in range(n + 1):
        s = k / n
        o = amp * math.sin(TAU * waves * s)
        p = (a[0] + t[0] * L * s + left[0] * o, a[1] + t[1] * L * s + left[1] * o)
        out.append(p)
        if nxt < len(marks) and s >= marks[nxt]:
            sg = 1.0 if nxt % 2 == 0 else -1.0
            out += curl(p, t, (left[0] * sg, left[1] * sg))
            nxt += 1
    return out


def quatrefoil(c, a_in):
    """Four-lobed flower round c, entered at the lobe tip at angle a_in (degrees); one lap
    clockwise and on to the next tip, a quarter turn further."""
    f = lambda a: 20.0 + 14.0 * abs(math.cos(2 * a))
    a0 = math.radians(a_in)
    return polar(f, a0, a0 - TAU - TAU / 4, c, step=2.0)


def vine():
    """The vine round the band, clockwise: from the top tip of the top left corner flower to its bottom tip."""
    c = rect(BAND)
    r = 34.0
    tl, tr, br, bl = c
    pts = quatrefoil(tl, 90)                                 # from its top tip round to the tip pointing right
    pts += vine_side((tl[0] + r, tl[1]), (tr[0] - r, tr[1]), 4)
    pts += quatrefoil(tr, 180)                               # ends at the tip pointing down (270)
    pts += vine_side((tr[0], tr[1] - r), (br[0], br[1] + r), 8)
    pts += quatrefoil(br, 90)                                # ends at the tip pointing left (180)
    pts += vine_side((br[0] - r, br[1]), (bl[0] + r, bl[1]), 4)
    pts += quatrefoil(bl, 0)                                 # ends at the tip pointing up (90)
    pts += vine_side((bl[0], bl[1] + r), (tl[0], tl[1] - r), 8)
    return pts                                               # at the bottom tip of the first flower


def waved_lap(inset, amp, top_waves, side_waves, sign=1.0, cw=True, shape=math.sin):
    c = rect(inset)
    order = [0, 1, 2, 3, 0] if cw else [0, 3, 2, 1, 0]
    pts = []
    for k in range(4):
        a, b = c[order[k]], c[order[k + 1]]
        horizontal = abs(a[1] - b[1]) < 1e-6
        pts += wavy(a, b, amp, top_waves if horizontal else side_waves, sign, shape)
    return pts


def act2():
    """Starts at END1, ends at the top centre of the field frame (R3)."""
    wall = rect(0.0)
    pts = ride(0.0, END1, wall[0])
    pts += [rect(ROPE)[0]]
    pts += waved_lap(ROPE, 7.0, 28, 49, 1.0, cw=True)        # rope: two strands, one each way round
    pts += waved_lap(ROPE, 7.0, 28, 49, -1.0, cw=False)
    pts += [rect(R1)[0]]
    pts += band_sweep()
    pts += lap(R1, cw=True)
    tl = rect(BAND)[0]
    pts += [(tl[0], HH - R1), (tl[0], tl[1] + 34.0)]           # along the band's outer line, then onto the flower
    pts += vine()
    pts += [(tl[0], HH - R2), rect(R2)[0]]                     # off the flower onto the inner line
    pts += lap(R2, cw=False)
    pts += [rect(GUARD)[0]]
    pts += waved_lap(GUARD, 8.0, 18, 37, 1.0, cw=True, shape=tri)
    pts += [rect(R3)[0]]
    pts += lap(R3, cw=False)
    return pts + [(0.0, FH)]


# ------------------------------------------------------------------ 3  medallion
def bead_axis(v_from, v_to):
    """The beaded line a pendant hangs on."""
    waves = max(1, round(abs(v_to - v_from) / 30.0))
    return wavy((0.0, v_from), (0.0, v_to), 7.0, waves)


def cartouche(sy=1):
    """Outline of a pendant's pointed oval, starting at the tip nearest the medallion."""
    v0, v1, hw = CART
    n = 60
    right = [(hw * math.sin(math.pi * k / n) ** 0.75, v0 + (v1 - v0) * k / n) for k in range(n + 1)]
    left = [(-u, v) for u, v in right[::-1]]
    return mirror(right + left[1:], 1, sy)


def cart_point(sx, sy):
    return (sx * CART[2], sy * (CART[0] + CART[1]) / 2)


def cart_fill(sy, start_far):
    """The cartouche hatched solid with a smaller one inside. start_far: start (and end) at
    the tip away from the medallion instead of the near one."""
    outline = cartouche(sy)
    if start_far:
        k = len(outline) // 2
        outline = outline[k:-1] + outline[:k + 1]
    mid = sy * (CART[0] + CART[1]) / 2
    inner = [(u * 0.5, mid + (v - mid) * 0.62) for u, v in cartouche(sy)]
    return S.filled(outline, inside=[inner], pitch=S.FINE, angle=45 * sy)


def finial(sy):
    """Three petals on the far tip of the cartouche; starts and ends at that tip."""
    base = (0.0, sy * CART[1])
    pts = []
    for a in (35, 145):
        pts += [(base[0] + u, base[1] + sy * v) for u, v in petal(a, 38.0, 24.0)]
    pts += [(base[0] + u, base[1] + sy * v) for u, v in petal(90, FINIAL - CART[1], 26.0)]
    return pts


def spiral(r0, r1, a0, pitch, cw=True, ripple=None):
    """Spiral from radius r0 to r1 starting at angle a0 (radians). ripple(r, a) is added to r."""
    turns = abs(r0 - r1) / pitch
    n = int(turns * 240)
    out = []
    for k in range(n + 1):
        f = k / n
        r = r0 + (r1 - r0) * f
        a = a0 + (-1 if cw else 1) * TAU * turns * f
        rr = r + (ripple(r, a) if ripple else 0.0)
        out.append((rr * math.cos(a), rr * math.sin(a)))
    return out


# rings of the medallion, as r(angle)
def r_lotus(a):
    return 60.0 + 52.0 * arch(8 * (a - math.pi / 2) - math.pi / 2)          # 16 petals, a base at the top


def r_chain(sign):
    return lambda a: 141.0 + sign * 19.0 * math.sin(12 * (a - math.pi / 2))


def r_petal(depth):
    return lambda a: 172.0 + depth * arch(8 * (a - math.pi / 2))             # 16 petals, a tip at the top


def r_rim(base, lobe):
    return lambda a: base + lobe * abs(math.cos(8 * (a - math.pi / 2))) ** 0.7


RIM_OUT = r_rim(RIM, 12.0)
TOP = math.pi / 2


def rim_half(from_top=True):
    """Half a lap of the outer rim between its top and bottom points (down the right side)."""
    return polar(RIM_OUT, TOP, TOP - math.pi) if from_top else polar(RIM_OUT, -TOP, TOP)


def medallion():
    """Starts at the top of the cleared disc (0, MED), ends at the top of the outer rim."""
    pts = spiral(MED, 3.0, TOP, 8.0, cw=True)                                 # sweep in
    bloom = lambda r, a: 15.0 * min(1.0, r / 90.0) * min(1.0, (MED - r) / 30.0) * math.sin(16 * a + r / 21.0)
    back = spiral(3.0, MED - 4.0, math.atan2(pts[-1][1], pts[-1][0]), 14.0, cw=False, ripple=bloom)
    pts += back                                                               # bloom out
    a_end = math.atan2(back[-1][1], back[-1][0])
    pts += polar(lambda a: MED - 4.0, a_end, a_end + (TOP - a_end) % TAU)     # round the edge to the top
    pts += spiral(MED - 4.0, 2.0, TOP, 8.0, cw=True)                          # sweep in again
    pts += [(0.0, 0.0)]

    # boss: eight petals with midribs, the top one last so the line leaves by its tip
    for a in (45, 0, -45, -90, -135, 180, 135, 90):
        tip = (50.0 * math.cos(math.radians(a)), 50.0 * math.sin(math.radians(a)))
        pts += petal(a, 50.0, 30.0) + line((0.0, 0.0), tip)
        if a != 90:
            pts += line(tip, (0.0, 0.0))
    pts += polar(lambda a: 58.0, TOP, TOP - TAU)                              # ring
    pts += polar(r_lotus, TOP, TOP + TAU)                                     # lotus, anticlockwise
    tip = TOP - TAU / 32
    pts += polar(r_lotus, TOP, tip)                                           # on to a petal tip
    pts += polar(lambda a: 118.0, tip, tip - TAU)                             # ring
    low = TOP - TAU / 48                                                      # where chain strand + is lowest
    pts += polar(lambda a: 118.0, tip, low)
    pts += polar(r_chain(1.0), low, low + TAU)                                # chain, strand one
    cross = TOP                                                               # both strands meet here
    pts += polar(r_chain(1.0), low, cross)
    pts += polar(r_chain(-1.0), cross, cross - TAU)                           # strand two, the other way
    high = TOP - TAU / 48                                                     # where strand two is highest
    pts += polar(r_chain(-1.0), cross, high)
    pts += polar(lambda a: 165.0, high, high + TAU)                           # ring
    base = TOP + TAU / 32
    pts += polar(lambda a: 165.0, high, base)
    pts += polar(r_petal(58.0), base, base - TAU)                             # sixteen great petals
    pts += polar(r_petal(30.0), base, base + TAU)                             # and a smaller one inside each
    pts += polar(r_petal(58.0), base, TOP)                                    # up to the top tip
    pts += polar(r_rim(236.0, 10.0), TOP, TOP - TAU)                          # rim
    pts += polar(RIM_OUT, TOP, TOP + TAU)                                     # outer rim
    return pts


def act3():
    """Starts at the top centre of the field frame, ends at the bottom centre."""
    top_tip = (0.0, CART[1])
    pts = bead_axis(FH, FINIAL)
    pts += line((0.0, FINIAL), top_tip)
    pts += finial(1)
    pts += cart_fill(1, start_far=True)
    pts += S.walk(cartouche(1), top_tip, (0.0, CART[0]))
    pts += line((0.0, CART[0]), (0.0, MED))
    pts += medallion()
    pts += rim_half(True)
    bottom = cartouche(-1)
    pts += line((0.0, -RIM - 12.0), bottom[0])
    pts += cart_fill(-1, start_far=False)
    pts += S.walk(bottom, bottom[0], (0.0, -CART[1]))
    pts += finial(-1)
    pts += bead_axis(-FINIAL, -FH)
    return pts


# ------------------------------------------------------------------ 4  corners
def corner_piece(sx, sy, inward):
    """Quarter medallion in the field corner (sx, sy). Starts at the corner, ends on the
    frame where the piece's rim meets it."""
    K = (sx * FW, sy * FH)

    def at(r, a):
        return (K[0] - sx * r * math.cos(a), K[1] - sy * r * math.sin(a))

    def arc(fn, flip, step=2.5):
        n = max(10, int(math.pi / 2 * SPAN / step))
        row = [at(fn(math.pi / 2 * k / n), math.pi / 2 * k / n) for k in range(n + 1)]
        return row[::-1] if flip else row

    Q = math.pi / 2
    pts = [K]
    radii = [6.0 + 8.0 * k for k in range(24)]                # 6 .. 190
    if inward:                                                # reach the rim along the frame first
        pts += [at(SPAN, 0.0)]
        radii = radii[::-1]
    for k, r in enumerate(radii):
        pts += arc(lambda a, r=r: r, k % 2 == 1)
    pts += [K]                                                # back to the corner (along the frame if outward)
    for a in (15, 45, 75):                                    # fan of three petals
        tip_a = math.radians(a)
        loop = petal(0, 48.0, 26.0)
        pts += [(K[0] - sx * (u * math.cos(tip_a) - v * math.sin(tip_a)),
                 K[1] - sy * (u * math.sin(tip_a) + v * math.cos(tip_a))) for u, v in loop]
    rings = [
        lambda a: 56.0,
        lambda a: 62.0 + 44.0 * arch(8 * a - Q),              # four petals
        lambda a: 112.0,
        lambda a: 120.0 + 50.0 * arch(12 * a - Q),            # six petals
        lambda a: 120.0 + 26.0 * arch(12 * a - Q),
        lambda a: 176.0 + 12.0 * abs(math.sin(12 * a)) ** 0.7,
        lambda a: SPAN,
    ]
    for k, fn in enumerate(rings):
        row = arc(fn, k % 2 == 1)
        pts += [row[0]] + row                                 # along the frame to the next radius, then across
    return pts


def act4():
    """Starts at the bottom centre of the field frame and ends there."""
    pts = [(0.0, -FH)]
    for (sx, sy), inward in (((1, -1), True), ((1, 1), False), ((-1, 1), True), ((-1, -1), False)):
        K = (sx * FW, sy * FH)
        pts += ride(R3, pts[-1], K)
        pts += corner_piece(sx, sy, inward)
    return pts + ride(R3, pts[-1], (0.0, -FH))


# ------------------------------------------------------------------ 5  arabesque
def bez(p0, p1, p2, p3, n=60):
    out = []
    for k in range(n + 1):
        t = k / n
        m = 1 - t
        out.append((m ** 3 * p0[0] + 3 * m * m * t * p1[0] + 3 * m * t * t * p2[0] + t ** 3 * p3[0],
                    m ** 3 * p0[1] + 3 * m * m * t * p1[1] + 3 * m * t * t * p2[1] + t ** 3 * p3[1]))
    return out


def volute(p, heading, r0, r1, turns, cw):
    """Spiral that carries on from p in the direction `heading` (radians) and winds inward."""
    side = -1 if cw else 1
    c = (p[0] + side * -r0 * math.sin(heading), p[1] + side * r0 * math.cos(heading))
    a0 = math.atan2(p[1] - c[1], p[0] - c[0])
    n = int(turns * 90)
    out = []
    for k in range(1, n + 1):
        f = k / n
        r = r0 + (r1 - r0) * f
        a = a0 + side * TAU * turns * f
        out.append((c[0] + r * math.cos(a), c[1] + r * math.sin(a)))
    return out


def resample(pts, step=3.0):
    return S.resample(pts, step)


def sides(center, dmax):
    """Left and right edges of a ribbon along `center` that tapers from dmax to nothing."""
    center = resample(center)
    n = len(center)
    L, R = [], []
    for i, p in enumerate(center):
        a, b = center[max(0, i - 1)], center[min(n - 1, i + 1)]
        d = math.dist(a, b) or 1e-9
        nx, ny = -(b[1] - a[1]) / d, (b[0] - a[0]) / d
        w = dmax * (1 - i / (n - 1)) ** 0.6
        L.append((p[0] + nx * w, p[1] + ny * w))
        R.append((p[0] - nx * w, p[1] - ny * w))
    return center, L, R


def ribbon(center, dmax, left_twigs=(), right_twigs=()):
    """Out along the left edge and back along the right, with twigs hung on the way. A twig
    is (fraction along, fn(point on the edge, point on the centre line, forward direction)
    -> path that starts and ends at the edge point)."""
    c, L, R = sides(center, dmax)
    n = len(c)
    fwd = [math.atan2(c[min(n - 1, i + 1)][1] - c[max(0, i - 1)][1], c[min(n - 1, i + 1)][0] - c[max(0, i - 1)][0])
           for i in range(n)]
    out = []
    marks = sorted(left_twigs, key=lambda m: m[0])
    for i in range(n):
        out.append(L[i])
        while marks and i >= marks[0][0] * (n - 1):
            out += marks.pop(0)[1](L[i], c[i], fwd[i])
    marks = sorted(right_twigs, key=lambda m: -m[0])
    for i in range(n - 1, -1, -1):
        out.append(R[i])
        while marks and i <= marks[0][0] * (n - 1):
            out += marks.pop(0)[1](R[i], c[i], fwd[i])
    return out


def scroll():
    """The vine of the upper right quarter of the field. Starts and ends at the side of the
    pendant's cartouche."""
    root = cart_point(1, 1)                                   # (40, 335)
    stem = bez(root, (82, 333), (128, 392), (196, 384))
    h = math.atan2(stem[-1][1] - stem[-2][1], stem[-1][0] - stem[-2][0])
    main = stem + volute(stem[-1], h, 50.0, 9.0, 1.6, cw=True)

    def up(edge, mid, fwd):                                        # counter-curl beside the finial
        b = bez(edge, (edge[0] + 30, edge[1] + 40), (104, 430), (100, 476))
        hh = math.atan2(b[-1][1] - b[-2][1], b[-1][0] - b[-2][0])
        return ribbon(b + volute(b[-1], hh, 33.0, 8.0, 1.35, cw=False), 4.5) + [edge]

    def down(edge, mid, fwd):                                      # small curl toward the medallion
        b = bez(edge, (edge[0] + 2, edge[1] - 30), (138, 330), (134, 302))
        hh = math.atan2(b[-1][1] - b[-2][1], b[-1][0] - b[-2][0])
        return ribbon(b + volute(b[-1], hh, 22.0, 7.0, 1.1, cw=True), 4.0) + [edge]

    def leaf(edge, mid, fwd):                                 # a leaf leaning forward off the stem
        out = math.atan2(edge[1] - mid[1], edge[0] - mid[0])
        turn = (fwd - out + math.pi) % TAU - math.pi
        a = out + 0.45 * turn
        return [(edge[0] + u, edge[1] + v) for u, v in petal(math.degrees(a), 27.0, 15.0)]

    return [root] + ribbon(main, 7.0, left_twigs=[(0.11, up), (0.27, leaf), (0.47, leaf), (0.62, leaf)],
                           right_twigs=[(0.30, down), (0.15, leaf)]) + [root]


def act5():
    """Starts at the bottom centre of the field frame, ends at its top centre."""
    sc = scroll()
    pts = bead_axis(-FH, -FINIAL)
    pts += line((0.0, -FINIAL), (0.0, -CART[1]))
    for sy in (-1, 1):
        outline = cartouche(sy)
        near, far = (0.0, sy * CART[0]), (0.0, sy * CART[1])
        here = far if sy < 0 else near
        order = (1, -1) if sy < 0 else (-1, 1)
        for sx in order:
            pts += S.walk(outline, here, cart_point(sx, sy))
            pts += mirror(sc, sx, sy)
            here = cart_point(sx, sy)
        if sy < 0:
            pts += S.walk(outline, here, near)
            pts += line(near, (0.0, -RIM - 12.0))
            pts += rim_half(False)                            # up the rim to the top pendant
            pts += line((0.0, RIM + 12.0), (0.0, CART[0]))
        else:
            pts += S.walk(outline, here, far)
    pts += line((0.0, CART[1]), (0.0, FINIAL))
    pts += bead_axis(FINIAL, FH)
    a = (0.0, FH)
    pts += ride(R3, a, rect(R3)[1]) + lap(R3, 1, cw=True) + ride(R3, rect(R3)[1], a)   # the frame again, crisp
    return pts


# ------------------------------------------------------------------ pictures
ACTS = [("Ground", act1), ("Borders", act2), ("Medallion", act3), ("Corners", act4), ("Arabesque", act5)]


def picture_1():
    """Carpet 1, Ground: watered-silk ripple over the whole table with an ogee trellis on top."""
    return to_table(act1(), lead_in=True)


def picture_2():
    """Carpet 2, Borders: rope edge, cleared band with a scrolling vine, zigzag guard stripe."""
    return to_table(act2())


def picture_3():
    """Carpet 3, Medallion: the centre swept three ways, then built ring by ring, with two pendants."""
    return to_table(act3())


def picture_4():
    """Carpet 4, Corners: a quarter medallion in each corner of the field."""
    return to_table(act4())


def picture_5():
    """Carpet 5, Arabesque: tapering vines with volutes in the open field, then the frame again."""
    return to_table(act5())


def picture():
    """The whole Carpet, all five layers in one line (for a draft of the finished picture)."""
    pts = []
    for _, fn in ACTS:
        pts += fn()
    return to_table(pts, lead_in=True)


PICTURES = [picture, picture_1, picture_2, picture_3, picture_4, picture_5]
