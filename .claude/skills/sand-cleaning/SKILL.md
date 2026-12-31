---
name: sand-cleaning
description: Create, change and schedule the cleaning and levelling passes of the user's sand table, and decide which passes to run when the sand is uneven. Use whenever the user says the sand is piled up, thin, higher or lower on one side, ridged or uneven, says the ball came off, was lost or got stuck, sends photos of the sand surface, asks for a new cleaning, levelling, erase or background pass, asks to change line spacing, speed, start corner, weighting or the rotation schedule, or asks what cleaning passes exist, even if they never say "levelling".
---

# Sand cleaning and levelling

The sand on this table migrates. Keeping it level is done entirely with the passes that
run before each picture, because the alternative is lifting a 186 lb sheet of glass, which
the user will not do unless the bed is unrecoverable. So: **never suggest lifting the
glass or levelling by hand**, and treat anything that could pile sand in one place or
strand the ball as the main risk in this work.

Read `fluidnc/README.md` first: "Hard rules", "Daily job and levelling rotation" and
"Sand transport: what was learned" (the experiment table and what the user said about each
pass). This file is how to act on it. Anything that touches the table (upload, dry run,
run, stop) follows the `sand-table` skill. Commands run from `fluidnc/`.

## Say it in the user's words, compute in the machine's

The user describes the table as they stand at it. Convert before touching code, and
convert back when reporting.

| User says | Machine | Corners |
|---|---|---|
| left | X max (850) | B top-left, C bottom-left |
| right | X min (10) | A top-right, D bottom-right |
| top | Y min (40) | A, B |
| bottom | Y max (1490) | C, D |

`python tools/make_level.py --schedule [YYYY-MM-DD]` prints the rotation in these words:
the eight days from that date (today if left out), the two passes of each, and how the
starts are weighted.

## What is on the card

| Files | What they do | Notes |
|---|---|---|
| `Clean_Hilbert` | The wipe: a Hilbert curve over the whole table, 16.4 mm pitch, about 44 min | The user's own experience is that Hilbert-type passes are what keep the bed level |
| `Level_<UD/LR/DG/SP>_<A-D>` (four per kind) | Wall-to-wall levelling passes, even 18 mm, about 40 min each | Up/down lines, left/right lines, diagonals, spirals. Each kind is built for corner A and mirrored, so the letter is the start corner (for `SP_B`/`SP_D` the end corner) and the diagonals come in both leans: the viewer sees `DG_A`/`DG_C` as `\` and `DG_B`/`DG_D` as `/` |
| `Push_Graded`, `Push_Graded_Y` | Corrective passes: lines starting on the left with spacing graded 15 to 20 mm, and lines starting at the top | Kept for one-off corrections |
| `Clean_Maze_A-D`, `SpaceFiller_Gosper`, `SpaceFiller_Hilbert` | Older textured backgrounds, used before 18 Dec | Not part of the standard job now |
| `Comb_Vertical/Horizontal/Diagonal` | 7 mm one-way combs for a smooth background | Dropped from the jobs on 18 Dec. Each is a one-way pass, so it is not a routine cleaner |
| `Leveler`, `Leveler_Quick` | Older full-table levellers (`Leveler` runs for hours) | Last resort only |

The standard job since 18 Dec 2026 is **Hilbert, levelling pass, Hilbert, levelling pass,
picture**. Which two levelling passes is decided by `SCHEDULE` in `tools/make_level.py`:
eight steps, one per day. `tools/make_job.py` reads it for the date a job is built for.
(The countdown jobs of 18 to 25 December keep a frozen copy in `make_advent.py`, so
rebuilding them never changes what they ran.)

The passes only run inside jobs. Before telling the user what "next week" will do, check
what is actually going to run: `python tools/make_job.py --jobs` for jobs built here, and
whether a Home Assistant automation is active. If nothing is scheduled, say so.

## What is known about moving sand

All of this is inference from what the user reported, not measurement. The README table
has the detail and their exact words.

- A pass of parallel lines carries sand **toward the side it starts from**. To bring sand
  to the left, start at the left wall.
- Lines must be at least about a ball width apart to move sand (17 to 23 mm worked). At
  7 mm the ball re-ploughs its own groove and nothing useful moves.
- The user's observation: the ball has to run on the far side of the ridge left by the
  previous line, and that ridge sits further out where the sand is deeper. That is why
  wider spacing suits deeper sand.
- Deep sand can pull the ball off the magnet at full speed. A slow zone kept it on while
  there was a pile (see "Speed" below).
- Varying the pass is what keeps the bed level. Any single pass repeated every day
  builds a pattern into the sand.

## When the user reports uneven sand

1. Work out which side is **thin** in machine terms. Ask for a photo if the description
   is unclear; treat any depth figure as an estimate and say so.
2. Pick the smallest change that sends sand that way. Left/right and top/bottom are
   separate axes: deal with each on its own, and leave an axis the user calls even at two
   and two.
   - **Mild, or getting better:** leave it, or re-weight the rotation so more lines passes
     start on the thin side (next section).
   - **Clear difference:** run one corrective pass by hand, then ask how it looks. Any
     single lines pass is a corrective pass. Toward the left: `Level_UD_B` or `Level_UD_C`
     (or `Push_Graded`). Toward the right: `Level_UD_A` or `Level_UD_D`. Toward the top:
     `Level_LR_A` or `Level_LR_B` (or `Push_Graded_Y`). Toward the bottom: `Level_LR_C` or
     `Level_LR_D`.
   - **A pile deep enough to worry about the ball:** bring back the slow zone first, and
     start the corrective pass on the far side so the pile is approached last and thinned
     line by line rather than driven into.
3. Change one thing per axis at a time, so the next report can be attributed to it.
4. Before running anything by hand, tell the user that it wipes the picture on show (the
   ball travels straight to the pass's first corner and the pass covers the table).
5. Afterwards ask whether the ball stayed on and how the sand looks. Add a row to the
   experiment table in `fluidnc/README.md` with the pass, the date and the user's words,
   and update the `sand-table-sand-transport` memory if a conclusion changed.

**The bottom-right corner is the one to watch.** That is where the sand piled up and
the ball stuck in December 2026. Any pass that starts at the right wall or at the bottom
carries sand toward it, and the slow zone that protected the ball there has been off since
24 December. When a change brings such passes back (including going back to two and two),
tell the user, ask them to keep an eye on that corner, and offer the slow zone again at
the first sign of the ball hesitating.

If the ball is stuck or off the magnet during a run: `tools/table.sh stop`, then a slow
pick-up loop into that corner as in `tools/make_push_test.py`.

A pass run by hand has to finish before the next daily start: a start request while the table
is moving is refused, and that day is skipped. Since 31 Dec 2026 the picture of the day starts
at 03:00 and draws until about 20:25, so the free time is the evening.

## Changing the rotation

```
python tools/make_level.py --schedule            # the eight steps, their dates, the weighting
```

Edit `SCHEDULE` in `tools/make_level.py`, then run `--schedule` again and read its notes.
Keep these properties:

- A spiral is always the first pass of its pair, so the Hilbert after it wipes the travel
  line to or from the centre.
- The user asked for each pass to start from a different corner than the one before.
  `--schedule` notes where two passes in a row share a corner letter, counting the last
  pass of one day against the first of the next. Weighting can make that unavoidable;
  prefer the weighting and mention it.
- Diagonals and spirals use each corner once. Spirals alternate inward and outward.
- Weighting is done with the lines passes, one axis at a time: how many of the four
  up/down passes start at the left or right wall, and how many of the four left/right
  passes start at the top or bottom. `--schedule` shows the current state and the comment
  above `SCHEDULE` says why. What has been used so far: three of four for a side the user
  called a little thin, four of four for a clear difference.
- A weighting keeps acting every day, so it can overshoot. When one is set, ask the user to
  look again after one full cycle (eight runs), and put an axis back to two and two as
  soon as they report it even. Do not undo a weighting on a guess.

Write the date, the reason and the user's words in the comment above `SCHEDULE`, and
bring the rotation paragraph in `fluidnc/README.md` up to date in the same piece of work.

A job names its two passes, so a schedule change only reaches jobs that are rebuilt.
`python tools/make_job.py --jobs` lists every job built here with the day it is for, marks
the ones whose passes no longer match (`STALE`) and prints the command that rebuilds each.
Rebuild, upload and dry-run the stale ones that are still going to run. Then tell the user
which side the rotation now favours, in their words.

## Changing how the passes run (spacing, speed, shape)

The pass files are shared: every job calls them by name. Change a pass file and every job
uses the new version the next time it runs, with no need to rebuild the jobs.

- **Spacing:** `PITCH` in `tools/make_level.py` (18 mm). Keep it near a ball width or more.
- **Speed:** `SLOW_FEED` in `make_level.py`, `make_push_graded.py` and
  `make_push_graded_y.py`. It equals `FEED` (no slow zone) since 24 Dec 2026, when the
  user reported the right-hand pile gone. Setting it to 800 brings back F800 within
  `SLOW_ZONE` (75 mm) of the right wall. The overall drawing speed is `FEED` in
  `tools/sandlib.py`, written to `Setup.gcode`.
- **Corrective pass variants:** `python tools/make_push_graded.py <left mm> <right mm>
  <Name>` writes a graded pass under another name; `python tools/make_push_graded_y.py
  bottom` starts that pass at the bottom.
- **A new pass shape:** first check that it does not exist already. The mirrored
  corners give every kind in four orientations (the "other" diagonal is `DG_B`/`DG_D`);
  `python tools/make_job.py Try "make_level:points('DG','B')" --draft` writes
  `previews/Try_draft.png` to look at. If it really is new, write a function in
  `make_level.py` that builds it starting in corner A (the other corners come from
  `_mirror`) and add it to `KINDS` and `WORDS`. The letter has to mean "starts in this
  corner", because that is how the weighting and `--schedule` read it. The pass should
  cover the table wall to wall, keep its lines a ball width or more apart, and start and
  end on a wall or in a corner so the travel to the next part can follow the walls. If it
  has to end in the middle, schedule it first of its pair, like the spiral. A new kind is
  not in the rotation until `SCHEDULE` names it.

Then rebuild, check, and put **only the files that changed** on the card. Every upload
is a small risk on this controller, so do not re-send files that are the same.

```
python tools/make_level.py                                   # rewrites every pass file
git status --short patterns/                                 # the ones that really changed
python tools/analyze.py patterns/Level_*.gcode               # exit 0, "outside ...: 0"
tools/table.sh status                                        # Idle, or wait for it
tools/table.sh upload patterns/<each changed or new file>
tools/table.sh dryrun <each uploaded file name>              # PASS, errs=[]
tools/table.sh compare                                       # nothing listed as DIFFERENT
```

`git status` is exact as long as the last upload was committed. `compare` goes by file
size, so it catches a stale or missing file but not a change that happens to keep the
size.

If a job is running, do the local work now and the card work after a background
`tools/table.sh wait` reports idle.

## What not to build

- A one-way raster as the everyday cleaner (it carries sand to one side every day).
- A fine raster (7 mm) meant to move sand: it does not, and `Push_Left` at 7 mm ended
  with the ball stuck in the bottom-right corner.
- An out-and-back comb as the routine leveller: the user found it left the outer edges
  bare and built sand up in the middle.
- A spiral that only ever runs the same way. Alternate inward and outward.
