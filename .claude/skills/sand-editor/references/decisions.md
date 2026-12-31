# What was decided, what went wrong, what was never tried

Add to this when the user decides something or a real table teaches something. Date it, and quote
the user where their words matter.

## Decided

| | Why |
|---|---|
| A sign-in page, not the browser's own password window (25 Dec 2026) | The user asked for "a login screen that is supported in your browser". Files of the page are served to anyone, everything under `/api/` needs the sign-in |
| Any table, not only theirs (25 Dec) | "add support for different tables (corexy, polar, different sizes, ball sizes, sand depth, etc.)". Sizes in the code grow with the table (`SIZE`) or with the ball (`UNIT`), see `geom.js` |
| Two kinds of job | The first table has the cleaning passes on its card, so its jobs are short and call them. Every other table gets one file with everything in it |
| The way between objects follows drawn lines, the wall, or an outline (25 Dec) | "fix the routing so it doesn't overlap characters". A second pass over the hatch inside a letter leaves a band, so the inside is dear and the outline cheap (`COST` in `graph.js`) |
| Travel along the last cleaning pass is a checkbox, off at first (25 Dec) | "as an option (like a checkbox)". It depends on the pass of the day the job runs, so the page fetches that pass before it works out the line |
| Text is traced once and kept in the design | It then looks the same on a device without that font, and the server needs no fonts |
| Designs go to GitHub with a fine-grained token for one repository | It can do nothing else if it leaks. Designs saved to this repository start no build |
| MIT licence, one clean commit to start with (25 Dec) | The user's choice. The original pattern maker in the root (`index.html`, `libraries/`, `assets/`) stays CC BY-NC-SA, by Mark Roland |
| Jobs in `/editor/` on the card, 60 at most (30 Dec) | The controller crashed listing a folder of more than a hundred files |
| Private vulnerability reporting is on, and the user watches all activity (29 Dec) | Reports and issues reach them by email. Answer issues only when they ask |

## Went wrong

- **Alarm in the first real dry run (27 Dec, job `MFSTE`).** Nothing moved. It is the only alarm from a job on
  record; crashes of the controller are in `fluidnc/README.md`. A note in the job was 132 characters long. FluidNC 4.0.3
  takes at most 127 in a line, notes included. `sandlib.comment` breaks them, the checks refuse longer
  ones, and the pretend table now refuses them too. The editor had waited ten minutes for a dry run that
  was long over, so it now looks for an alarm while it waits.
- **The build of commit `3aa4e53` failed (30 Dec)**, and nobody noticed until the next day. See
  "When files move" in the skill. Fixed in `8815e98` on 31 December. Watch the build after every push.
- **A blank answer means nothing.** This firmware answers 200 to a start it then ignores. A job counts as
  running only when the table says so.
- **A web page that goes away can crash the firmware**, so the editor never opens a websocket, and the
  table's own page should not stay open.

## Known, not fixed

- Settings in percent (*Inner size* of a star, *Petal depth*, *Fade*, ...) do not show a `%`. In `types.js` it
  stands in the place of the hint, so it only appears when the mouse rests on them.

## Never tried on a real table

As of 31 December 2026. Say so when one of these comes up, and take it off the list when it has worked.

- **Stop** from the editor. It has only stopped the pretend table.
- Connecting a real GitHub account in the editor. The user has to paste the token.
- `.thr` files, polar G-code, and every table except the first one. "The first run" in `docs/tables.md` leads
  an owner through a careful first test.
- The version with the `/editor/` folder on the card, published on 31 December as `8815e98`.

Worked on the real table: sign-in, drawing, building, the state, sending with read-back, a dry run, a start.
The first job drawn in the editor, `MSTE`, ran for about 3 h 48 min on 27 December and finished. It was the first
with travel along the cleaning lines. How it looked in the sand, the user has not said.
