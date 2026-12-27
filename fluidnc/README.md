# Sand table: FluidNC jobs, tools and notes

Everything in this folder is for the author's own sand table (CoreXY, ESP32-DevKitC on a
bdring FluidNC "TMC2209 Pen/Laser" board, FluidNC v4.0.3). The tools read the table's address
from `table_address.txt` in this folder, which is not in git: one line, for example `192.168.1.50`.
The rest of the repository is the original p5.js pattern maker and is not used by these jobs.

Last updated 24 December 2026.

Three skills in `.claude/skills/` hold the procedures: `sand-table` (operating the table),
`sand-picture` (designing a picture and building its job) and `sand-cleaning` (cleaning and
levelling passes, uneven sand). This file is the record they all read.

`../editor/` is a web editor for drawing pictures by hand and running them. It builds its jobs
with the tools in this folder, so a change to a cleaning or levelling pass reaches it too.

## Hard rules

1. **The glass does not come off.** It weighs 186 lb. Levelling sand by hand is not an
   option unless the bed is unrecoverable. Sand problems are solved with patterns.
2. **Never touch the SD card while a job runs** (no upload, list, download or delete).
3. **Pace uploads:** one file at a time, Idle check before each, a pause after the upload
   and after the read-back, and compare the read-back with the local file. Back-to-back
   uploads have crashed the controller. `tools/table.sh upload` does all of this.
4. **Do not leave the table's web page open** on any device. A log line sent to a web
   page that has gone away crashes v4.0.3 while idle (see "Crashes").
5. **No one-way pass as a routine cleaner.** A lines pass carries sand toward the side it
   starts from. Use the rotation, or a directional pass only on purpose.

## Machine facts

| | |
|---|---|
| Pattern area | X 10..850, Y 40..1490 mm |
| Soft limits | X 0..851, Y 0..1491 mm |
| Ball | 15.85 mm |
| Feed | F1750, set only in `Setup.gcode` (60% of the original 2900, chosen for noise) |
| Slow feed | None since 24 Dec. Before that F800 within 75 mm of the X-min wall in the levelling passes (`SLOW_FEED` in the generators brings it back) |
| Config | `sandtable_v09.yaml` on the controller (`$Config/Filename`); upload with `POST /files`, read back with `GET /<name>` |
| Firmware | v4.0.3. v4.1.x fixes the idle crash but fails homing on this table |
| Restart | homes, then `home.g` sweeps along the Y=40 wall (marks the picture) |

Orientation, as the viewer stands: **top = Y min, bottom = Y max, left = X max,
right = X min.** Pictures are drawn upright and turned with `sandlib.orient()`
(x' = 860 - x, y' = 1530 - y). Corners used by the levelling passes:

| Corner | Machine | Viewer sees |
|---|---|---|
| A | X min, Y min | top-right |
| B | X max, Y min | top-left |
| C | X max, Y max | bottom-left |
| D | X min, Y max | bottom-right (where sand piled up and the ball stuck) |

## Folder layout

| Path | What |
|---|---|
| `tools/` | Generators, checker and the device helper (below) |
| `patterns/` | Generated G-code, the local copy of what is on the card |
| `previews/` | Simulated pictures of the jobs |
| `sd_backup*/`, `sd_fixed/` | Copies of the card at various dates; `sd_backup_2026-12-13_selfcontained` is the last set of self-contained jobs |
| `flash_backup_2026-12-13/` | Controller flash files (config, WebUI) before the firmware work |
| `sandtable_v0x.yaml`, `home.g` | Controller config versions and the homing macro |
| `firmware/` | Downloaded FluidNC releases (not in version control) |

## Tools

| Tool | Use |
|---|---|
| `tools/table.sh` | `status`, `wait`, `list`, `compare`, `backup`, `upload`, `dryrun`, `run`, `delete`, `stop` for the table |
| `tools/make_job.py NAME SOURCE` | Builds a job from any picture: prep (Hilbert, level, Hilbert, level) then the picture, preview, and the check. `--draft` previews the picture alone, `--list` shows existing pictures, `--helpers` the drawing helpers, `--jobs` the jobs built with it and whether their passes still match the rotation |
| `tools/pic_example.py`, `tools/pic_birthday.py` | A minimal picture to copy for a new one (`pic_<name>.py`), and a full scene as a worked example |
| `tools/analyze.py FILE...` | Limits, length, time, calls and feeds of a job. Exit 0 = nothing outside the pattern area or soft limits |
| `tools/sandlib.py` | Table constants, `orient`, `finish` (writes G-code and preview) |
| `tools/make_backgrounds.py` | Hilbert, combs, `wall_route`, `assemble` (shared-file calls) |
| `tools/make_level.py` | The sixteen rotating levelling passes and their schedule. `--schedule [DATE]` prints the rotation in the viewer's words with dates and weighting |
| `tools/make_advent.py MMDD...` | Christmas countdown jobs, e.g. `python make_advent.py 1220 1222` |
| `tools/make_push_graded.py`, `make_push_graded_y.py` | The two directional corrective passes |
| `tools/make_push*.py` (others) | Experiments of 13-18 Dec, kept for the record |
| `tools/make_patterns.py`, `make_christmas.py`, `make_scenes.py`, `make_starwars.py` | Show pieces |
| `tools/tn.py`, `tools/dry.py`, `tools/card.py` | Telnet session, check-mode dry run and card listing (used by `table.sh`) |
| `tools/decode_backtrace.py` | Turns a `$BS` crash backtrace into function names, given the release's `firmware.addrinfo` |

A new picture, from this folder in Git Bash:

```
python tools/make_job.py NewYear pic_newyear:picture --draft --date 2027-01-01   # previews/NewYear_draft.png, on that day's background
python tools/make_job.py NewYear pic_newyear:picture --date 2027-01-01 # job + preview + check; prints READY
tools/table.sh status                            # must be Idle
tools/table.sh upload patterns/NewYear.gcode
tools/table.sh dryrun NewYear.gcode              # PASS, errs=[]
tools/table.sh compare                           # card and patterns/ agree
```

The last levelling pass leaves stripes 18 mm apart, up and down on one day and left to
right on the next, and a single line along the stripes disappears; hence the dated draft.
`--date` picks the levelling passes: one rotation step per day, continuing from step 0 on
18 December 2026 (`make_level.step_for`). A countdown day is rebuilt with
`python tools/make_advent.py 1220`.

`dryrun` passes when the controller accepted the run and printed no error. Its `files=`
list is only what it happened to catch while polling; a short file may not appear. A
missing file, or a missing file called from a job, shows up as error 66. (Until 24 Dec a
short file that was not caught was wrongly reported as FAIL.)

Files here are kept with LF line ends (`.gitattributes`), because uploads are compared
byte for byte with the card and `compare` goes by size.

## How jobs are built

- Every program starts with `$SD/Run=/Setup.gcode` (feed and modes). No F words anywhere
  else (the levelling passes had an F800 zone by the right wall until 24 Dec).
- Cleaning and levelling passes are shared files on the card, called with `$SD/Run=`.
  Nested calls work two levels deep (job -> pass -> Setup); deeper is untested.
- Travel between parts runs along the walls (`wall_route`), not across the sand.
- A job that starts from an arbitrary position travels straight to its first point. That
  line is wiped only if the job begins with a full cleaning pass.

## Daily job and levelling rotation (the standard since 18 Dec 2026)

Each job: **Hilbert -> levelling pass -> Hilbert -> levelling pass -> picture**,
about 3.5 to 3.75 hours.

Levelling passes are `Level_<kind>_<corner>.gcode`, all wall to wall at an even 18 mm:
`UD` lines along Y (up/down), `LR` lines along X (left/right), `DG` 45-degree lines,
`SP` rectangular spiral (A and C run inward from that corner, B and D run outward and
end at that corner). The spiral is always the first of the two passes so the Hilbert
after it wipes the travel line to or from the centre.

The rotation is `SCHEDULE` in `tools/make_level.py`. Each pass starts from a different
corner than the one before. It is deliberately weighted (agreed 18 Dec) toward where the
sand is thin: all four up/down passes start at the viewer's left wall, and three of the
four left/right passes start at the top. Diagonals and spirals use each corner once.
Re-balance it once the bed is level.
The countdown jobs of 18 to 25 December keep a frozen copy of this rotation
(`COUNTDOWN_ROTATION` in `make_advent.py`), so later changes to `SCHEDULE` do not alter them.

Home Assistant automation `automation.sand_table_christmas_countdown` starts
`Advent_MMDD.gcode` at 12:00 from 6 to 25 December 2026 through
`rest_command.sand_table_start`. On v4.0.3 a start answers HTTP 200 with an empty body
whether or not it worked, so the automation repeats the request until it is refused with
HTTP 503 "Try again when not moving", which proves the job is running; otherwise it
raises the notification "Sand table did not start".

## Sand transport: what was learned

Estimates from photos on 17 Dec 2026, before the corrective passes: about 2-3 mm of sand
on the viewer's left, 5-6 mm on the right, 8 mm or more in the bottom-right corner, where
the ball came off the magnet. On 18 Dec the user reported the right side levelling out and
the top a little thin. None of these depths were measured.

| Date | Pass | Result |
|---|---|---|
| 13-17 Dec | `Push_Left`: 7 mm raster starting on the right, advancing left | Made it worse; ball stuck in corner D |
| 17 Dec | `Push_Test`: 7 mm raster starting on the left | "Doesn't seem to be doing much", stopped at 30% |
| 17 Dec | `Push_Test_Wide`: 10.5 mm | "Some improvement" |
| 17 Dec | `Push_Graded` 10..17 mm, stopping 40 mm short of the right wall | Ran; right wall untouched |
| 17 Dec | `Push_Right_Strip(_Full)`: four lines by the right wall at F800 | Ball stayed on |
| 17-18 Dec | `Push_Graded` 10..17 wall to wall (twice), 14..23, even 18, 15..20 | Right side "starting to level out"; ball stayed on every time |
| 18 Dec | `Push_Graded_Y`: even 18 mm lines across, starting at the top | Ran; effect not yet reported |
| 18-24 Dec | Daily rotation (Hilbert, level pass, Hilbert, level pass), weighted to start left and top | 24 Dec: "the sand is no longer piled up on the right side. It is still lower on the left"; no risk of losing the ball on the right any more |

`Push_Left` and the test passes (`Push_Test*`, `Push_Right_Strip*`, `Push_Sequence`,
`Push_Graded_x2`, `Push_Even18`) were deleted from the card on 18 Dec so they cannot be
run by mistake; the local copies stay in `patterns/` for the record. `Push_Graded` (starts
on the viewer's left) and `Push_Graded_Y` (starts at the top) stay on the card as the
corrective passes.

Working conclusions (inferences from the above, not measurements):

- Closely spaced lines (7 mm) re-plough the same sand and move nothing useful. Lines
  about a ball width or more apart (17-23 mm) do move sand.
- The user's observation: the ball has to run on the far side of the ridge left by the
  previous line, and that ridge sits further out where the sand is deeper.
- A lines pass carries sand back toward the side it **started** from. To thin the right
  side, start on the left.
- Deep sand detaches the ball at full speed. F800 within 75 mm of the right wall kept
  it on while the pile was there. On 24 Dec the user reported the pile gone and asked
  for normal speed, so the slow zone was removed from `Level_*`, `Push_Graded` and
  `Push_Graded_Y`. If the ball comes off again, set `SLOW_FEED = 800` in the generators
  and rebuild.
- A stuck ball was recovered by a slow loop into the corner (`make_push_test.py`).
- Web research found no proven recipe for moving sand on an XY table. Makers suggest a
  sand depth of a quarter to a third of the ball height.

Open questions: what the spiral does to the centre, and whether the weighted rotation is
enough to finish levelling. Both wait for the check-in photos.

## Crashes

- **Idle crash, 14 Dec:** `$BS` backtrace decoded to `output_loop -> Channel::print_msg ->
  WSChannel::write -> AsyncWebSocketClient::queueLen`, a null pointer when a log line is
  sent to a WebUI client that has gone. Not Home Assistant. Workaround: close the web
  page. `$CI` lists connected channels; `websocket` in that list means a page is open.
- **After a panic** FluidNC skips the config file on purpose: `State 10 (ConfigAlarm)`
  and "SD card not configured" are safe mode, not an SD fault. A soft restart recovers
  it. `$BS` survives a soft restart but not a power cycle, so read it first.
- **Upload crash:** many uploads back to back. Hence the paced upload.
- **Crash while running, 20 Dec:** about 12:00-12:48, during the first Hilbert or the
  spiral of `Advent_1220`. `$BS`: `PC 0x400823a2, ExcCause 7`, decoded to
  `Stepper::pulse_func() src/Stepper.cpp:193`, the step interrupt. No web page was
  connected. Cause not established; code 7 is thought to be the ESP32 "cache disabled"
  fault (a flash write while stepping). The same boot log showed the OLED not answering
  on I2C. The OLED had not been fitted for over a year, so the `i2c0` and `oled`
  sections were removed (`sandtable_v09.yaml`, the active config since 20 Dec).
  Whether that polling was related to the crash is unknown.

- **Alarm in a dry run, 27 Dec (not a crash):** `$A` said `17 (GCode Error)`. A job from
  the editor had a comment of 132 characters. FluidNC 4.0.3 refuses every line over 127
  characters, comments too (`error:14`, "Line too long", in `gc_execute_line`), and when
  the line comes from a file on the card it goes into alarm. The table did not move, and
  `$X` was enough. `sandlib.comment` now breaks long notes over several lines, and
  `analyze.py` reports a line that is too long.

## Device commands

Git Bash needs `export MSYS_NO_PATHCONV=1 MSYS2_ARG_CONV_EXCL='*'` or paths in
arguments such as `$SD/Run=/x` get rewritten (`table.sh` sets it).

| What | How |
|---|---|
| State | `GET /command?plain=%24State` -> `State 0 (Idle)`, `1 (Alarm)`, `10 (ConfigAlarm)`; 503 while a job runs |
| Status line | telnet port 23, send `?` |
| Start a job | `GET /command?commandText=%5BESP220%5D%2F<file>` |
| Upload | `POST /upload` with `path=/`, `/<name>S=<size>`, `myfile[]=@file;filename=/<name>` |
| Download | `GET /SD/<name>` |
| List / delete | `GET /upload?action=list&path=/`, `GET /upload?path=/&action=delete&filename=<name>` |
| Restart | `GET /command?commandText=%5BESP444%5DRESTART` (homes and sweeps) |
| Stop a job | telnet `!`, wait 3 s, then Ctrl-X: Idle, position kept, no re-home |
| Check mode | telnet `$C` to enter and to leave; `$SD/Run=/<file>` runs without motion |
| Alarm | telnet `$A` names the active alarm, `$X` clears it without moving. Find the cause first |
| Diagnostics | `$BS` saved backtrace, `$CI` channels, `$SS` startup log |
