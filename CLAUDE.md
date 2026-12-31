# Sand table

Two things live here: a web editor for sand tables that anyone can use (`editor/`, `docs/`), and the
author's own table (`fluidnc/`). "The user" in the notes is the author. The repository is public.

## Which skill

| For | Skill | Record it reads and keeps |
|---|---|---|
| The web editor: page, server, image, docs, releases, GitHub | `sand-editor` | `CONTRIBUTING.md`, `.claude/skills/sand-editor/references/decisions.md` |
| Anything on the table: state, upload, run, stop, card, schedule, crash | `sand-table` | `fluidnc/README.md` |
| A picture written in Python, or a file made into a job | `sand-picture` | `.claude/skills/sand-picture/references/toolkit.md` |
| Cleaning and levelling passes, uneven sand, the ball coming off | `sand-cleaning` | `fluidnc/README.md` |

Load the skill before the work. When a fact changes, change it in its record in the same piece of work.

## Rules that hold everywhere

- **The SD card is never touched unless the table is Idle**: no list, upload, compare, backup, move,
  delete, dry run or start. `fluidnc/tools/table.sh status` is safe at any time. A picture runs every
  day from 03:00 to about 20:25, so the free time is from then until 03:00.
- **Nothing moves the table without the user's word**, or without a checked file and a dry run.
- **The glass weighs 186 lb and stays on.** Never suggest lifting it or levelling by hand.
- **Everything committed is public**: no addresses, names, email or tokens. The table's address is in
  `fluidnc/table_address.txt`, which git ignores. Run
  `python .claude/skills/sand-editor/scripts/before_push.py` after `git add` and before the commit.
- **Commit and push only when asked, and stage by name.** `end-table-designer/` and
  `fluidnc/sd_backup_2026-12-30/` stay out. The branch `private-history` and the remote `private` never
  go to `origin`.
- Several sessions may work in this folder. Look at `git status` first, and leave alone what you did not change.

## Tests

`python .claude/skills/sand-editor/scripts/run_tests.py` runs all of them in half a minute, and
`as_image.py` beside it checks what the Docker image would hold. The editor uses `fluidnc/tools` and
`fluidnc/patterns`, so run both after a change there too.
