---
name: sand-table
description: Operate the user's FluidNC sand table - check its state, upload, dry-run, run, stop, schedule and delete jobs, compare or back up the SD card, and diagnose a crash or a job that did not start. Use whenever the user mentions the sand table, the Christmas countdown or Advent jobs, the table's controller, firmware or SD card, Home Assistant starting the table, or asks whether a job ran, even if they do not name this skill. Drawing a new picture is the sand-picture skill and cleaning or levelling passes and uneven sand are the sand-cleaning skill; both come back here for anything that touches the table.
---

# Sand table

Read `fluidnc/README.md` first. It holds the machine facts, orientation, job structure,
levelling rotation, sand-transport history, crash notes and raw device commands. The table's
address is in `fluidnc/table_address.txt`, which stays out of git. This file
is the procedure and the rules that cost the most when broken.

| The user wants | Use |
|---|---|
| A new or changed picture, a countdown, a file turned into a job | `sand-picture` skill |
| Uneven sand, the ball coming off, a new or changed cleaning or levelling pass, the rotation | `sand-cleaning` skill |
| Anything on the table itself: state, upload, run, stop, card, schedule, crash | this file |

## Rules

- **Never suggest lifting the glass or levelling by hand.** The glass is 186 lb and the
  user will not move it unless the bed is unrecoverable. Fix sand problems with patterns,
  and avoid anything that could strand the ball or pile sand in one place.
- **Never touch the SD card while a job runs.** Uploads, lists, compares, backups and
  deletes wait for Idle. If a change is asked for mid-run, build and check it locally,
  start a background `tools/table.sh wait`, and do the card work when it reports idle.
- **Pace uploads and verify by read-back.** Use `tools/table.sh upload`; do not write
  your own loop. Back-to-back uploads have crashed the controller.
- **Check before the table moves.** A job must pass `analyze.py` (exit 0, nothing outside
  the pattern area) and a `dryrun` before it is started or scheduled.
- **Watch the clock.** While a daily automation is active (12:00 during the countdown), a
  start request that arrives while another job is running is refused and that day is
  skipped, so anything run by hand has to finish before then.
- **Do not leave the table's web page open**, and ask the user to close it if `$CI` shows
  a `websocket` channel: it crashes this firmware while idle.
- **Viewer orientation:** top = Y min, bottom = Y max, left = X max, right = X min. Say
  "your left/right/top/bottom" to the user and convert in the code.

## The helper

All commands from `fluidnc/` in Git Bash. `tools/table.sh` with no arguments lists them.

| Command | What it does |
|---|---|
| `tools/table.sh status` | State, position and running file. Safe at any time |
| `tools/table.sh wait` | Blocks until Idle and prints the end state; exits 1 if the job stopped in Alarm. Run it in the background |
| `tools/table.sh list` | Files on the card with sizes |
| `tools/table.sh compare` | Card against `patterns/`: files that differ, exist only on the card, or only locally. Exit 1 if any differ |
| `tools/table.sh upload patterns/X.gcode ...` | One file at a time, Idle check, pause, read-back compare. Expect `DONE n of n verified` |
| `tools/table.sh dryrun X.gcode ...` | Check-mode run without motion. Expect `PASS` and `errs=[]`. A missing file, or a missing file called from the job, is `error:66` |
| `tools/table.sh run X.gcode` | Starts the job and confirms it is running |
| `tools/table.sh stop` | Feed hold then reset: the job stops, position is kept, no re-home |
| `tools/table.sh delete X.gcode ...` | Deletes from the card and confirms |
| `tools/table.sh backup [X.gcode ...]` | Copies the card (or the named files) to `sd_backup_<date>/`, paced |

## Procedure for any new or changed job

1. Build it. Pictures: `python tools/make_job.py NAME SOURCE --date YYYY-MM-DD` (it runs
   the checker itself). Levelling passes: `python tools/make_level.py`. Countdown days:
   `python tools/make_advent.py MMDD ...`.
2. `python tools/analyze.py patterns/<file>.gcode ...` if the builder did not: read
   start, end, feeds and the "outside" line.
3. `tools/table.sh status`. If it shows Run, wait (see the rules).
4. `tools/table.sh upload patterns/<file>.gcode ...`. Shared files (passes, `Setup`)
   go up before the jobs that call them.
5. `tools/table.sh dryrun <file>.gcode ...`.
6. To run now: `tools/table.sh run <file>.gcode`, then a background `tools/table.sh wait`
   so the end is reported. Tell the user the expected finish time.
7. Report plainly what was checked. The sand and the ball cannot be seen from here: ask
   the user whether the ball stayed on rather than assuming it.

After a batch of changes, `tools/table.sh compare` shows at a glance whether the card
matches `patterns/`.

## Scheduling

Home Assistant starts jobs through `rest_command.sand_table_start` (variable `file`). The
countdown automation, `automation.sand_table_christmas_countdown`, is the model: it sends
the start, then repeats it every 30 s until the table refuses with HTTP 503 "Try again
when not moving", which is the only proof on this firmware that a job is running, and
raises a notification if that never happens. It matches only `Advent_MMDD.gcode` from 6 to
25 December 2026, so a new series needs a new automation (or a changed one). Load the
Home Assistant best-practices guide (`ha_get_skill_guide`) before editing automations, and
get the user's agreement on the time: it decides when the table moves by itself.

## When the table misbehaves

- Did not start, or answers oddly: `tools/table.sh status`, then the state over HTTP
  (README, "Device commands"). `ConfigAlarm` with "SD card not configured" after a crash
  is safe mode, not a card fault. Read the saved backtrace first
  (`python tools/tn.py '$BS@3' '$SS@4'` with `MSYS_NO_PATHCONV=1` set), because it does
  not survive a power cycle, then restart. A restart homes and sweeps along one wall,
  which marks the picture.
- Idle crashes: check `$CI` for a `websocket` channel and ask the user to close the page.
- Ball stuck or off the magnet: `tools/table.sh stop`, then the `sand-cleaning` skill.
- New crash: decode `$BS` with `tools/decode_backtrace.py` and add it to "Crashes" in the
  README with the date and what was running.

## Keeping the notes true

`fluidnc/README.md` is the record. When a fact in it changes (speed, config version,
rotation, a new crash, a result the user reported), change it there in the same piece of
work, quoting the user for anything they observed. Depth figures and causes are estimates
unless measured; say which.
