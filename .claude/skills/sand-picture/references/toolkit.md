# Drawing toolkit: how the pieces fit

Signatures and one-line descriptions come from the code, so they cannot go stale:

```
python tools/make_job.py --helpers            # everything
python tools/make_job.py --helpers digit      # only helpers that mention "digit"
```

This file explains the ideas those helpers are built on. `tools/pic_example.py` is a
working picture that uses most of them.

## Contents

1. Coordinates and the half-turn
2. A picture is a path: joining shapes without stray lines
3. Three ways to lay out a picture
4. Solid shapes: hatch fill and bold outlines
5. Numbers
6. Shapes and curves
7. Checking a draft
8. Where to look for worked examples

## 1. Coordinates and the half-turn

Upright picture space: x 10..850 (left to right), y 40..1490 (bottom to top), in
millimetres. `sandlib` has `XMIN, XMAX, YMIN, YMAX, CX, CY, W, H`. Angles are degrees in
`arc`, `petal`, `circle`; `tf(..., a=)` and `polar`'s function take radians (`DEG` and
`TAU` are in `make_advent`).

`sandlib.orient(points)` is always the last step. It turns the picture half a turn for the
viewer and, if the turned path starts in the far corner, adds a lead-in along two walls so
the approach looks like part of a frame. When a job is assembled, `trim_lead_in` drops that
lead-in if the ball is already on it.

Local shapes are easiest to draw around (0, 0) and then moved: `tf(path, dx, dy, s, a,
mirror)` mirrors, scales, rotates and translates; `at(path, p)` just translates.

## 2. A picture is a path

A shape is a list of points that starts and ends at a known point (its "handle"). To join
shapes, go from one handle to the next along something that is meant to be seen. The
helpers say where each shape starts and ends, for example "starts and ends at its top
point" or "starts and ends at poly[0]".

Ways to hide a join, most used first:

- **Frame:** the path starts with a rectangle round the table and every hanging or
  standing shape branches off it.
- **String:** from the top edge to a hanging shape's top point and back. A straight one
  (`[(x, YMAX)] + path + [(x, YMAX)]`) vanishes on days when the background stripes run up
  and down, so use the cord: `down, up = twist(x, YMAX, y_top)` then `down + path + up`.
- **Ground line:** shapes stand on a line; each starts and ends on it.
- **Retrace:** go back along the line just drawn (`path + path[::-1]`).
- **Inside a fill:** `filled(poly, inside=[...])` walks from the outline to each inside
  path along the hatch direction, where the hop cannot be seen.
- **Along an outline:** `walk(poly, p, q)` goes from p to q round an outline, the shorter
  way.

**Stacking shapes** (a tier on a plate, a hat on a head) uses the last two together. Each
filled shape starts and ends at its first point, so make that first point the place where
the shape is attached, and it must lie on the outline of the shape below. Then:

```
path  = filled(lower)                      # ends at lower[0]
path += walk(lower, lower[0], upper[0])    # along the lower outline to the attachment point
path += filled(upper)                      # ends at upper[0]
path += walk(lower, upper[0], exit_point)  # and on round the lower outline
```

`cake()` in `tools/pic_birthday.py` stacks five shapes this way and walks back down the
outlines at the end.

## 3. Three ways to lay out a picture

- **`frame_picture(hang, stand, base)` in `pic_example.py`:** frame, strings from the top
  edge, one flat ground line. No season attached. Copy it and adapt.
- **`make_scenes.scene(hang, stand, lines)`:** the countdown layout. Frame, optional
  garlands across, hanging things, eight wavy snow lines at the bottom, and things placed
  on the snow with `place(path, cx)` (local path with its base at y = 0). Returns points
  that are already turned. The snow is part of it, so it suits winter scenes.
- **By hand:** build the list yourself, as `make_scenes.s_showpiece` and
  `make_christmas.christmas` do, when the picture is one large object rather than a
  collection.

## 4. Solid shapes

- `filled(poly, inside=(), pitch=None, angle=None)`: outline, zigzag hatch, then any
  inside paths (digits, decoration). Pass `pitch=FINE` (8 mm, looks solid); left out, it
  uses the module's current pitch, which starts as `BOLD` (14 mm, stripes). `angle` turns
  the hatch in degrees. In the previews a hatch at right angles to the background stripes
  stands out clearly and one parallel to them blends in; not yet checked in real sand.
- Each `inside` path has to end where it starts, or a straight line back to its first
  point is added. An inside path whose first point lies on the outline is entered right
  there, which is how something can stand on an edge (the candles on the cake).
- The hatch covers what is under it. To make an outline or detail crisp on top of a fill,
  draw it again after the fill.
- `band(stroke, d)`: a stroke thickened to `2*d` as a closed outline. Good for bold line
  shapes such as stems and ribbons; the big outlined digits are made with it.
- `candy(stroke, half)`: a thick striped ribbon along a smooth stroke.
- `--double` on the builder: the whole picture is retraced 9 mm to one side. A quick way
  to make pure line art hold up; a fill is better where there is an area to fill.

## 5. Numbers

- `number(text, cx, cy, unit, entry, half)`: solid digits side by side, one path per
  digit, each starting and ending at its top (`entry="top"`) or bottom point. `half` is
  half the stroke width (default `max(9, 0.12 * unit)`); raise it for bolder digits. A
  digit is `1.6 * unit + 2 * half` tall (about `1.84 * unit`) and up to `unit + 2 * half`
  wide, and digits sit `1.15 * unit` apart. Leave room for that when a number goes on
  something. The countdown used units from 85 upward; smaller than that is untried.
- `solid_digit(ch, cx, cy, unit, ...)`: one of those, with optional decoration on top.
- `digit_loop(ch, cx, y_top)`: a large outlined digit, as used on the first countdown day.
- Digits are often best put **on** something: `gift(..., text=)`, `bauble(..., text=)`,
  `filled(shape, inside=number(...))`.

There are no letters. Do not improvise them from arcs; say that a stroke font is needed.

## 6. Shapes and curves

- Curves: `arc`, `circle`, `bezier` (three-point), `smooth` (rounds a polygon's corners),
  `polar(c, fn, a0, a1)` for flowers, hearts and spirals, `sandlib.adaptive(f, t0, t1, n)`
  for any parametric curve with even point spacing.
- Ready-made: `star_loop`, `flake`, `petal`, `bow`, `scallop_circle`, `holly_leaf`,
  `flame_loop`, `tree_poly`/`tree`, `gift`, `bauble`, `bell`, `stocking`, `mitten`,
  `wool_hat`. Most are Christmas objects, but stars, petals, bows, circles and trees are
  not tied to a season.
- Point spacing does not need care: `finish` removes duplicate points and points on
  straight runs before writing the file.

## 7. Checking a draft

Read the PNG, then go through this list. The preview is a rough simulation (dark groove,
bright ridges, later lines overwrite earlier ones), drawn the way the viewer sees the
table. Know its quirks before trusting it:

- It draws the groove about 8 mm wide, half the ball's width. A `FINE` hatch therefore
  shows as fine stripes rather than a solid patch, and lines 8 mm apart look separate. In
  sand they will be closer to merged.
- An edge that was walked again last looks bolder than one drawn once, so a symmetric
  shape can look lopsided. Print the path order before "fixing" the geometry.
- Wide hatched blocks can show a faint line down the middle that is not in the path.
- A draft without `--date` has a plain background, which flatters thin lines. Judge on the
  dated draft.

- Is anything upside down or mirrored that should not be? Numbers are the quick test.
- Is there a line that is not meant to be there (a join crossing open sand)?
- Does every shape read at arm's length, or is some of it thin line work that vanishes
  on the striped background? Is any hatch running the same way as the stripes?
- Do shapes collide or sit closer than about 20 mm?
- Is a large part of the table empty? The user prefers full scenes.
- Where does the line end? The builder prints the end point in the viewer's words.
- Did the builder warn about points outside the pattern area?

## 8. Worked examples

| For | Read |
|---|---|
| Minimal layout, hanging and standing shapes, digits | `tools/pic_example.py` |
| A full scene: stacked filled shapes, cords, a number on an object, hatch angles | `tools/pic_birthday.py` |
| Scenes built from placed objects | `s_gifts`, `s_baubles`, `s_forest` in `tools/make_scenes.py` |
| A number made out of objects | `s_candy`, `s_candles`, `s_lights`, `s_wreath8` |
| One large centred object over a row of small ones | `s_showpiece` |
| A drawing made of rows (the tree) | `christmas()` in `tools/make_christmas.py` |
| Abstract full-table patterns | `tools/make_patterns.py` (guilloche, harmonograph, zen garden) |
