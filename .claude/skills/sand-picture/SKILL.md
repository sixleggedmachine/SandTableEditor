---
name: sand-picture
description: Design a new picture for the user's sand table, or change or reuse an existing one, and turn it into a ready-to-run job (drawing code, preview, cleaning and levelling passes, checks) with one command. Use whenever the user asks for a new sand picture, scene, design, drawing, countdown, greeting, holiday, birthday or seasonal piece, says "draw X on the table" or "make something for New Year", wants a picture made bolder, bigger, moved or redrawn, wants a Sandify or other G-code file turned into a job, or asks which pictures exist, even if they do not name this skill.
---

# Sand picture

A picture is one Python function that returns one continuous line. `tools/make_job.py`
previews it, wraps it in the standard cleaning and levelling passes, writes the job and
checks it. Putting it on the table (upload, dry run, run, schedule) is the `sand-table`
skill's procedure; the short form is at the end of this file.

Read the "Hard rules" at the top of `fluidnc/README.md` once per session. Two of them bite
here: nothing touches the SD card while a job is running, and sand problems are never
solved by lifting the glass.

All commands run from `fluidnc/`. The builder is plain Python and talks to nothing, so it
is safe to run at any time, including while the table is drawing.

## The loop

1. **See what exists.** `python tools/make_job.py --list` shows the pictures and picture
   files there are. `python tools/make_job.py --helpers [word]` prints the drawing helpers
   with a line on each (for example `--helpers hatch`). Reuse before writing new geometry.
   If you have not seen this table's previews before, draft the two examples first
   (`pic_example:picture`, `pic_birthday:picture`) to see what fills, cords and digits
   look like.
2. **Write the picture.** Copy `tools/pic_example.py` to `tools/pic_<name>.py` and change
   `picture()`. One file can hold several pictures (a series): call them `picture_<x>`,
   or list them in `PICTURES = [...]` at the bottom, so `--list` shows them.
   `references/toolkit.md` explains how the pieces fit together, and `pic_birthday.py` is
   a full scene to learn from.
3. **Draft on the real background, and look.**
   `python tools/make_job.py Name pic_<name>:picture --draft --date YYYY-MM-DD` takes a
   second or two, writes `previews/Name_draft.png` and nothing else, and says which way the
   background stripes run that day. Use the date the picture will run from the first
   round: the background decides what is visible (see "What reads in sand"). Read the PNG
   and judge it. Expect several rounds; the first draft is rarely right. To compare
   variants, draft them under different names.
4. **Build the job.** `python tools/make_job.py Name pic_<name>:picture --date YYYY-MM-DD`.
   It prints `READY` and the next commands, or `NOT READY` and why, and writes
   `patterns/pictures/Name.gcode` and `previews/Name.png` (the whole job as it will end up).
   Pictures live in `pictures/`, locally and on the card; a series of many (a countdown,
   a picture per day) gets a folder of its own instead, because a big folder on the card
   crashes the controller (`fluidnc/README.md`, "What is where on the card").
5. **Show the user.** Send `previews/Name.png` (or the draft). The user judges pictures by
   eye and has asked for changes after seeing them before. If they gave a time for it to
   run, carry on to the table and tell them it can still be changed; if the brief was
   open, wait for their word before it goes on the card.
6. **Put it on the table** (see the end of this file).

`NAME` becomes the file name on the card: 2 to 28 letters, digits and `_`, starting with a
letter, and not starting like a shared file (`Setup`, `Clean_`, `Level_`, `Push_`,
`Comb_`, `Advent_`, `Leveler`, `SpaceFiller_`). For a dated series use a date suffix, for
example `NewYear_0101`.

## How the table draws, and what follows from it

The ball (15.85 mm) is dragged through the sand by a magnet and never lifts. Whatever it
does is drawn, and a later line ploughs through an earlier one.

- **Every move between two shapes is a visible groove.** Hide it: run along the frame or a
  wall, along a ground line, down a "string" from the top edge, back along a line already
  drawn, or inside a hatch fill. A picture with a stray diagonal across open sand is not
  finished.
- **Draw upright, turn last.** Work in upright coordinates (x 10..850 left to right,
  y 40..1490 bottom to top) and finish with `sandlib.orient()`. The viewer stands at the
  far end, so the top of the picture goes toward Y min. A tree drawn the other way round
  was reported as "upside down". `orient` is a half-turn, so numbers stay readable.
  Functions in `make_scenes`/`make_advent` are already turned; do not turn them twice.
- **Stay inside X 10..850, Y 40..1490.** The builder pushes outside points onto the wall
  and warns, which distorts the picture there.
- **The ball stays where the line ends.** End on the frame or at the end of a ground line,
  not in the middle of the picture.

## What reads in sand

These are working rules from the countdown previews and the user's photos, not
measurements.

- **The background is striped, and the stripes change direction from day to day.** After
  the standard prep the last levelling pass leaves parallel lines 18 mm apart: up and down
  on one day, left to right on the next (`python tools/make_level.py --schedule` shows
  which; the builder prints it too). A single straight line that runs along the stripes
  disappears completely, and any bare area inside a picture shows the stripes.
- **Fill shapes, or draw them bold.** A hatch-filled shape (`make_scenes.filled`), a thick
  outline (`make_advent.band`) or a double stroke (`--double`) survives. Run the hatch
  across the stripes (`angle=` in `filled`), or at 45 degrees if the date is not fixed.
  For strings and stems use `make_scenes.twist`, a two-strand cord that reads either way.
  If the picture may run on any day, draft it on two consecutive dates.
- **Hatch pitch:** `FINE` (8 mm) wipes the background and reads as solid; `BOLD` (14 mm)
  leaves stripes showing and was meant for a combed background. Use `FINE` unless a comb
  is part of the design.
- **Size:** keep features at least about 25 mm across and separate shapes at least about
  20 mm apart. Lines closer than about 8 mm merge into one flat patch (that is how the
  fine hatch works).
- **Fill the table.** The user asked for the countdown to be "more elaborate", with the
  number worked into the picture, and liked the full Christmas tree scene. Sparse line art
  in the middle of an empty table has not gone down as well. For themes that belong to
  someone else (films, brands) they asked for generic objects that suggest the theme
  rather than titles or logos.
- **Do not trade quality for minutes.** Run time is not a constraint up to about 6 hours
  per job; the standard prep takes about 2 h 50 min of that. Never coarsen a hatch or drop
  detail to save time. Say so only if a job would pass 6 hours.
- **Numbers yes, letters no.** There are digits (`solid_digit`, `number`, `digit_loop`)
  but no alphabet. If the user wants words, tell them a stroke font would have to be
  built first rather than faking letters.

## Reusing and changing pictures

- A countdown scene with a different number: `python tools/make_job.py Name
  "make_scenes:s_snowman(3)" --draft`. Each scene was laid out around one number (its
  description starts with it), so check the draft.
- Scene functions hatch with the module's current pitch (`make_scenes.HP`, default
  `BOLD`). To use them with `FINE`, write a three-line picture function that sets
  `make_scenes.HP = make_scenes.FINE` and then calls the scene.
- A G-code file (Sandify export, an old pattern): give the file as SOURCE. Its moves are
  used as they are, so check the draft for orientation; to turn it, write a picture
  function that returns `orient(make_backgrounds.from_gcode(path))`.
- Change the cleaning in front of the picture with `--prep hilbert` (one Hilbert only) or
  `--prep none` (picture alone). Leave the default unless the user asks: the rotation is
  what keeps the sand level. Which levelling passes a date gets, and how to change them,
  belongs to the `sand-cleaning` skill.

## Putting it on the table

From `fluidnc/` in Git Bash, only when `tools/table.sh status` shows Idle:

```
tools/table.sh upload patterns/pictures/Name.gcode     # paced, verified by read-back; goes to /pictures/
tools/table.sh dryrun pictures/Name.gcode              # PASS and errs=[] before it ever moves
tools/table.sh run pictures/Name.gcode                 # only if it should run now
```

If a job is running, start a background `tools/table.sh wait` and do the card work when it
reports idle. While the picture of the day is on (03:00 until about 20:25 every day), the
table is only free in the evening, and a picture started then has to end before 03:00. To run
at a set time, use a Home Assistant automation:
`automation.sand_table_picture_of_the_day`, described in `fluidnc/README.md`, is the model, and
it only starts the files in `week/`, so another series needs its own. Two automations that start
the table on the same day get in each other's way, so agree with the user which one pauses.
Tell the user when the job will finish, and afterwards ask how it looked:
the sand and the ball cannot be seen from here.

If the user states a lasting preference about pictures, save it to memory in their words.
