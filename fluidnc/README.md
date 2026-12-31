# Sand table: FluidNC jobs, tools and notes

Everything in this folder is for the author's own sand table (CoreXY, ESP32-DevKitC on a
bdring FluidNC "TMC2209 Pen/Laser" board, FluidNC v4.0.3). The tools read the table's address
from `table_address.txt` in this folder, which is not in git: one line, for example `192.168.1.50`.
Beside this folder are the web editor (`../editor/`, below) and the original p5.js pattern maker,
which these jobs do not use.

Last updated 31 December 2026.

Four skills in `.claude/skills/` hold the procedures: `sand-table` (operating the table),
`sand-picture` (designing a picture and building its job), `sand-cleaning` (cleaning and
levelling passes, uneven sand) and `sand-editor` (the web editor). This file is the record of
the table that they all read.

`../editor/` is a web editor for drawing pictures by hand and running them. It builds its jobs
with the tools in this folder, so a change to a cleaning or levelling pass reaches it too.
Its first job on this table, `MSTE`, ran on 27 December 2026 for about 3 h 48 min and finished.

## Hard rules

1. **The glass does not come off.** It weighs 186 lb. Levelling sand by hand is not an
   option unless the bed is unrecoverable. Sand problems are solved with patterns.
2. **Never touch the SD card while a job runs** (no upload, list, download or delete).
3. **Pace uploads:** one file at a time, Idle check before each, a pause after the upload
   and after the read-back, and compare the read-back with the local file. Back-to-back
   uploads have crashed the controller. `tools/table.sh upload` does all of this.
   **Keep every folder on the card small**, the root above all: a new series of files goes
   in its own folder (`patterns/<folder>/` locally; the upload mirrors it). The controller
   builds the listing of a whole folder in memory after each upload and delete, and crashed
   on that twice with 100 to 130 files in the root (see "Crashes", 30 Dec).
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
| `patterns/` | Generated G-code, the local copy of what is on the card, in the same folders as on the card (next section) |
| `previews/` | Simulated pictures of the jobs |
| `sd_backup*/`, `sd_fixed/` | Copies of the card at various dates; `sd_backup_2026-12-13_selfcontained` is the last set of self-contained jobs. `sd_fixed/` holds the only local copies of the older patterns that are on the card but not in `patterns/` (`compare` lists them as "only on the card"); `sd_backup_2026-12-30/MSTE.gcode` is a copy of the editor's job `MSTE`, which had none outside the editor |
| `flash_backup_2026-12-13/` | Controller flash files (config, WebUI) before the firmware work |
| `sandtable_v0x.yaml`, `home.g` | Controller config versions and the homing macro |
| `firmware/` | Downloaded FluidNC releases (not in version control) |

## What is where on the card (since 30 Dec 2026)

The card has the same folders as `patterns/`, and `tools/table.sh upload` puts a file where
its local folder says. `sandlib.folder_of(name)` decides the folder for the builders.

| Folder | Holds | Files |
|---|---|---|
| `/` (root) | Only what other jobs call by name or the controller needs: `Setup`, `home.g` (the config's `after_reset` runs it from the root), `Clean_*`, `Comb_*`, `Level_*`, `Push_*`, `Leveler*`, `SpaceFiller_*`. Plus `MSTE`, a job the web editor sent before it had a folder of its own | 33 |
| `/advent/` | The finished Christmas countdown, `Advent_1206` to `Advent_1225` | 20 |
| `/pictures/` | Standalone pictures and their Show jobs, and new jobs from `make_job.py` | 17 |
| `/week/<Day>/` | The picture of the day: one picture and eight start jobs per weekday | 9 each |
| `/editor/` | Jobs sent by the web editor. It makes the folder at its first upload and refuses a new job when the folder holds 60. Not on the card yet on 30 Dec | 0 |

Why: the controller builds the listing of a whole folder in memory after every upload,
delete and list of it, and crashed twice doing that for a root of 100 to 130 files
("Crashes", 30 Dec). Rules that follow:

- **Nothing new in the root** except a pass that jobs call by name. Jobs written by this
  project, the editor's and the finished Advent jobs all call the passes as
  `$SD/Run=/Clean_Hilbert.gcode`, so the passes stay where they are.
- **A new series gets its own folder**, and no folder should pass about 40 files.
  `table.sh upload` refuses to add a new file to a folder that holds 60 (`FOLDER_MAX`; my
  margin below the 100 where it first crashed, not a measured limit).
- A job in a folder is named with its folder everywhere: `tools/table.sh dryrun
  pictures/NewYear.gcode`, `$SD/Run=/pictures/Guilloche.gcode` inside a job,
  `week/Thu/Week_Thu_s5.gcode` in Home Assistant's start command.
- Moving a file on the card: `tools/table.sh move FOLDER NAME...` (the controller's
  `$SD/Rename`, no data is transferred; it answers `[MSG:Files changed]`). Then move the
  local file the same way and run `compare`.
- **The web editor** (`editor/`) keeps its jobs in `/editor/` and the shared passes in the
  root, since a change made in this repository on 30 Dec 2026 (`docs/using-the-editor.md`,
  "Where jobs are on the card"). **The editor installed on Unraid is older until its
  container is updated, and that one still uploads to the root.** On 31 Dec there was no image
  with the change yet, because its build had failed (`.claude/skills/sand-editor/references/decisions.md`).
  A job from before, such as `MSTE`, keeps working from the root; after the update it can be moved with
  `tools/table.sh move editor MSTE.gcode`, or sent again from the editor, which puts it in
  `/editor/` and deletes its copy in the root. `compare` lists the editor's jobs as "only on
  the card", because they have no copy in `patterns/`.

## Tools

| Tool | Use |
|---|---|
| `tools/table.sh` | `status`, `wait`, `list [folder]`, `compare`, `backup`, `upload`, `dryrun`, `run`, `delete`, `move`, `stop` for the table. The card mirrors `patterns/`: `patterns/week/Mon/x.gcode` goes to `/week/Mon/x.gcode`, folders are made when missing, and `compare` and `backup` read the folders too. `upload` refuses to fill a folder past 60 files |
| `tools/make_job.py NAME SOURCE` | Builds a job from any picture: prep (Hilbert, level, Hilbert, level) then the picture, preview, and the check. `--draft` previews the picture alone, `--list` shows existing pictures, `--helpers` the drawing helpers, `--jobs` the jobs built with it and whether their passes still match the rotation |
| `tools/pic_example.py`, `tools/pic_birthday.py` | A minimal picture to copy for a new one (`pic_<name>.py`), and a full scene as a worked example |
| `tools/analyze.py FILE...` | Limits, length, time, calls and feeds of a job. Exit 0 = nothing outside the pattern area or soft limits |
| `tools/sandlib.py` | Table constants, `orient`, `finish` (writes G-code and preview) |
| `tools/make_backgrounds.py` | Hilbert, combs, `wall_route`, `assemble` (shared-file calls) |
| `tools/make_level.py` | The sixteen rotating levelling passes and their schedule. `--schedule [DATE]` prints the rotation in the viewer's words with dates and weighting |
| `tools/make_week.py [Day ...] [--hours 17.5] [--film]` | The week of layered pictures (`pic_week.py`, Monday's is `pic_carpet.py`). Per day, in `patterns/week/<Day>/`: the picture `Week_<Day>.gcode` (five layers at a slow feed) and eight jobs `Week_<Day>_s0..s7`, one per step of the levelling rotation (cleaning, then the picture). `--film` writes `previews/Week_<Day>.gif`, a picture per layer and `previews/Week.png` |
| `tools/make_advent.py MMDD...` | Christmas countdown jobs, e.g. `python make_advent.py 1220 1222` |
| `tools/make_push_graded.py`, `make_push_graded_y.py` | The two directional corrective passes |
| `tools/make_push*.py` (others) | Experiments of 13-18 Dec, kept for the record |
| `tools/make_patterns.py`, `make_christmas.py`, `make_scenes.py`, `make_starwars.py` | Show pieces |
| `tools/tn.py`, `tools/dry.py`, `tools/card.py` | Telnet session, check-mode dry run and card listing (used by `table.sh`) |
| `tools/decode_backtrace.py` | Turns a `$BS` crash backtrace into function names, given the release's `firmware.addrinfo`. Use the map of the build that is installed: `wifi/firmware.addrinfo` for this table. The `bt` map gives names that make no sense |
| `tools/probe.py STEP ...` | Does card operations one at a time (list, download, upload, delete, make a folder) and prints the controller's free memory and its low-water mark after each (`$Heap/Show`). For finding out what an operation costs before relying on it |

A new picture, from this folder in Git Bash:

```
python tools/make_job.py NewYear pic_newyear:picture --draft --date 2027-01-01   # previews/NewYear_draft.png, on that day's background
python tools/make_job.py NewYear pic_newyear:picture --date 2027-01-01 # job + preview + check; prints READY
tools/table.sh status                            # must be Idle
tools/table.sh upload patterns/pictures/NewYear.gcode   # goes to /pictures/ on the card
tools/table.sh dryrun pictures/NewYear.gcode     # PASS, errs=[]
tools/table.sh compare                           # card and patterns/ agree
```

The last levelling pass leaves stripes 18 mm apart, up and down on one day and left to
right on the next, and a single line along the stripes disappears; hence the dated draft.
`--date` picks the levelling passes: one rotation step per day, continuing from step 0 on
18 December 2026 (`make_level.step_for`). A countdown day is rebuilt with
`python tools/make_advent.py 1220` (it lands in `patterns/advent/`).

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

Home Assistant automation `automation.sand_table_christmas_countdown` started
`Advent_MMDD.gcode` at 12:00 from 6 to 25 December 2026 through
`rest_command.sand_table_start`. (It is finished: its condition can never be true again, and
the jobs are in `/advent/` since 30 Dec while it still names the root. It can be deleted.) On v4.0.3 a start answers HTTP 200 with an empty body
whether or not it worked, so the automation repeats the request until it is refused with
HTTP 503 "Try again when not moving", which proves the job is running; otherwise it
raises the notification "Sand table did not start".

## Picture of the day (since 31 Dec 2026)

Seven layered pictures, one per weekday (`tools/pic_week.py`): Mon Carpet, Tue Cathedral,
Wed Paisley, Thu Tiles, Fri Tree, Sat Peacock, Sun Lace. Home Assistant automation
`automation.sand_table_picture_of_the_day` starts `week/<Day>/Week_<Day>_s<step>.gcode` at
03:00 every day (the user asked for the cleaning to start at 03:00 and the picture to be done
by 21:00). `<step>` is the day's step of the levelling rotation, worked out in the automation
the way `make_level.step_for` does, so the rotation carries on unchanged.

Each job: the standard cleaning (about 2 h 50 min at F1750), then the picture file
`week/<Day>/Week_<Day>.gcode`, five layers one after another at a slow feed (F295 to F485, set
per day by `make_week.py --hours 17.5` so every day ends about 20:25). Layer 1 is a fine
ground over the whole table, so the picture does not depend on which way that day's levelling
stripes run. The slow feeds were new on 31 Dec: only F800 and F1750 had been run before.
The first one (Thursday, F445) started by itself at 03:00 on 31 Dec and was still drawing at 15:03,
at 67 % of its file.
Turn the automation off to stop the daily pictures; anything run by hand has to be finished
before 03:00.

Each day has its own folder of nine files on the card. That is deliberate (see "Crashes",
30 Dec): the first layout, 91 files in the root, crashed the controller twice.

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
- **Upload crashes, 30 Dec (two, same cause):** uploading 91 files to the root, which already
  held 69. The first came on the 34th file (about 102 files in the root), the second after a
  restart on the 22nd file of a run of five-file batches with two-minute rests (about 126
  files). `$BS` both times: `PC 0x400853b0, ExcCause 29`, decoded with the `wifi` map to
  `handle_direct_SDFileList -> handleFileOps (WebUIServer.cpp:983) -> JSONencoder::add ->
  std::string grow -> operator new -> std::terminate`. The controller answers every upload,
  delete and list with a JSON listing of the whole folder, built in one string in memory;
  the allocation for a longer string failed and nothing catches that. The listing is about
  120 bytes a file. Measured afterwards with `tools/probe.py` (free heap about 82 KB idle; the
  low-water mark falls to about 40 KB during any large upload or download, in a folder or
  not): an upload into a small folder is answered with that folder's short listing only.
  Why the allocation failed at 12 to 15 KB of listing with 80 KB free is not measured;
  fragmentation of the heap after many transfers is my guess. Pacing does not prevent it
  (hence the second crash). **Remedy: small folders.** The week now lives in
  `/week/<Day>/`, nine files each, and went up without trouble (63 files, one folder at a
  time with a minute's rest between folders; free heap stayed at about 80 KB). The same
  evening the finished Advent jobs and the standalone pictures were moved out of the root
  ("What is where on the card"): 33 files and a 4.5 KB listing instead of 69 and 8.7 KB.
  Also learned: a job in a folder runs and can call files in the root and in folders
  (`$SD/Run=/week/Thu/x.gcode`), Home Assistant's start command takes `week/Thu/x.gcode`, and
  a missing folder lists without a `files` key (and still says `"status":"Ok"`).
- **Crash while running, 20 Dec:** about 12:00-12:48, during the first Hilbert or the
  spiral of `Advent_1220`. `$BS`: `PC 0x400823a2, ExcCause 7`, decoded to
  `Stepper::pulse_func() src/Stepper.cpp:193`, the step interrupt. No web page was
  connected. Cause not established; code 7 is thought to be the ESP32 "cache disabled"
  fault (a flash write while stepping). The same boot log showed the OLED not answering
  on I2C. The OLED had not been fitted for over a year, so the `i2c0` and `oled`
  sections were removed (`sandtable_v09.yaml`, the active config since 20 Dec).
  Whether that polling was related to the crash is unknown.

- **Alarm in a dry run, 27 Dec (not a crash):** `$A` said `17 (GCode Error)`. A job from
  the editor (`MFSTE`) had a comment of 132 characters. FluidNC 4.0.3 refuses every line over 127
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
| Upload | `POST /upload` with `path=/`, `/<name>S=<size>`, `myfile[]=@file;filename=/<name>`. Into a folder: `path=/week/Thu/` and `<name>` = `week/Thu/x.gcode`. The answer is the folder's listing |
| Download | `GET /SD/<name>` |
| List / delete | `GET /upload?action=list&path=/`, `GET /upload?path=/&action=delete&filename=<name>` (`path=/week/Thu/` for a folder) |
| Folders | `GET /upload?action=createdir&path=/&filename=<folder>`, `action=deletedir` for an empty one |
| Free memory | telnet `$Heap/Show` -> `Heap free: 82556 min: 34068` (min = lowest since boot) |
| Restart | `GET /command?commandText=%5BESP444%5DRESTART` (homes and sweeps) |
| Stop a job | telnet `!`, wait 3 s, then Ctrl-X: Idle, position kept, no re-home |
| Check mode | telnet `$C` to enter and to leave; `$SD/Run=/<file>` runs without motion |
| Alarm | telnet `$A` names the active alarm, `$X` clears it without moving. Find the cause first |
| Diagnostics | `$BS` saved backtrace, `$CI` channels, `$SS` startup log |
