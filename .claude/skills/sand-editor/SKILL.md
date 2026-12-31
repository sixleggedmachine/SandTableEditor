---
name: sand-editor
description: Develop, test, release and check the web editor for sand tables (the editor/ folder, its docs/, its Docker image and the public GitHub repository SandTableEditor). Use whenever the user wants something changed, added or fixed in the editor, its page, drawing tools, shapes, fonts, routing, joining lines, job building, sign-in, table settings, GitHub link, icon or documentation, says "push it", "updated", "check my example in the live editor" or "is the new version installed", asks about a failed build, the container, the image or Unraid, or about an issue or pull request on the repository, even if they do not name this skill. Pictures written in Python are the sand-picture skill, cleaning passes the sand-cleaning skill, and anything done to the table itself the sand-table skill.
---

# Sand table editor

A web page on which the user draws pictures for their sand table, and a small Python server
that turns a drawing into a job, sends it to the table and keeps designs on GitHub. It runs as
a Docker container on the user's own server. The code is public, and strangers use it too.

Read `CONTRIBUTING.md` first: it has the map of the code, the API, how to add a shape, and what
is easy to break. `references/decisions.md` in this skill has what the user decided and why, what
went wrong before, and what has never been tried on a real table. Read it before changing the
routing, the table link, the sign-in or the way jobs are built.

## What the user cares about

- **No joining lines.** The ball never lifts, and the user looks for its travel between objects
  first. Hide it on lines that are there, along the wall, or in the grooves of the last cleaning
  pass. After any change to drawing, compare the number and length of the joins with before,
  and those of a new shape with a similar one. A single join, the way in from the wall, is normal.
- **New behaviour is a choice.** They asked for travel along the cleaning lines "as an option
  (like a checkbox)". A design saved earlier must still draw the same line.
- **Documentation that answers questions before they are asked**: "so I don't get a bunch of
  comments about it". Every change that someone can see goes into `docs/` in the same commit.
- **A cause, not a workaround.** When something fails on the table, find out why.
- They try things in the live editor themselves and say "check my example". Look at that design.

## Change something

1. `git status` first. Other sessions work in this folder too. Leave files you did not change alone.
2. Make the change. Plain JavaScript modules and the Python standard library: no packages, no
   build step. Keep it that way, because the image is small and works without internet.
3. Add a test beside those in `editor/tests/`. A mistake that reached the user gets a test that
   fails without the fix. `fakes.py` is the pretend table and GitHub. When the real controller does
   something the pretend one does not (refuse a line, go into alarm), teach it that first.
4. Look at it in the demo (below), at a narrow window too when the page changed.
5. Update `docs/`, and `CONTRIBUTING.md` when files, the API or the rules changed.
6. Run both of these. Together they take about half a minute, and they can run side by side:

   ```
   python .claude/skills/sand-editor/scripts/run_tests.py
   python .claude/skills/sand-editor/scripts/as_image.py
   ```

   `run_tests.py alarm folder` runs only the server tests with one of those words in their names.
   `as_image.py` starts the server with only the files that the Docker image would hold.

**When files move or a new folder is needed, look at `.dockerignore`.** It names what may go into
the image and shuts out everything else without a word. The build of 30 December 2026 failed that
way: the pictures had moved into folders it did not name. `as_image.py` finds this in ten seconds.

## Try it in the browser

Start `sand-editor-demo` with the built-in browser's `preview_start` (it is in
`.claude/launch.json`). The password is `raked-sand`. It has three pretend tables and cannot reach
a real one, so send, dry-run, run and stop as you like. A change to the page needs a reload, a
change to the server a restart. If another session has the demo open on port 8096, start your own with
`PORT=8097 python editor/tests/demo.py`.

The page's modules can be imported in its console, which is quicker than clicking. Send this as one
piece, because names do not last from one call to the next:

```js
const { S, openDoc, commit } = await import('/js/state.js'), { TEMPLATES } = await import('/js/templates.js');
openDoc({ doc: TEMPLATES.find(t => t.name === 'Name plate').make(), name: 'Try' });   // or a saved design's doc
commit({ ...S.doc, ride: true });                       // travel along the cleaning lines
await new Promise(r => setTimeout(r, 2500));            // the cleaning pass is fetched, then the line worked out
({ joins: S.comp.joins.map(j => Math.round(j.mm)), metres: S.comp.mm / 1000, ms: S.ms })
```

`S.comp` is the finished line: `pts`, `spans` (what is drawing and what is travel), `joins` (every
stretch over open sand). Take these numbers before and after a change to the routing, and look at the
**Sand** view as well. Then use the real buttons at least once for what you changed.

To follow a transfer: `POST /api/table/send`, then `GET /api/table/task` until `running` is false;
`ok` and the last lines of `log` say how it ended.

**Never test on the user's table.** The live editor and `python editor/server/app.py` with a table
address both reach it. Sending a job writes to its SD card and starting one moves it, so both need the
user's word, and the rules of the `sand-table` skill apply: only when Idle, never while it draws.

## Release

Commit and push only when the user asks. Then:

1. **Stage by name**, never `git add -A`: `end-table-designer/` and some backups lie in this folder
   and are not part of the project.
2. **Check what would become public:** `python .claude/skills/sand-editor/scripts/before_push.py`.
   The repository and the image are open to everyone: no addresses, names, email or tokens. Use the
   GitHub no-reply address that is set in the repository.
3. Commit. Say in plain words what changes for someone who uses it, and why.
4. **Push from the Terminal panel:** `git push origin master`, through `run_in_terminal`. The Bash
   tool cannot, because Git asks for the sign-in in a window. Read the result with `read_terminal`.
   The remote `private` and the branch `private-history` hold the history from before the project was
   public, with the user's address and email. Never push them to `origin` and never merge them.
5. **Watch the build**, about two minutes:
   `python .claude/skills/sand-editor/scripts/build_status.py --wait 420` in the background. It says
   which step failed, and whether `latest` really is this commit. Changes to `docs/`, `.claude/` and
   other notes alone start no build, and need none. If one is needed anyway, the user can start
   *Editor* on the repository's Actions page.
6. **Tell the user to update the container**: on Unraid *Check for Updates*, then *apply update*.
   Only they do this.
7. When they say it is updated, check it without signing in:
   `python .claude/skills/sand-editor/scripts/installed.py http://SERVER:8095`. The address is in
   memory, not in this repository. It compares the page's files, so two versions that differ only in
   the server look alike; the exact one is at the bottom of the eye button's window, after signing in.
8. **Look at it live.** Open it in the built-in browser and let the user sign in. Never type their
   password. Reload once, so that the page is not the old one. Read their design and try the change
   on it without saving over it. Take anything you made away again.
9. Update the notes: `references/decisions.md` if something was decided or learned, the memory note
   about the editor for what is installed.

### When the build fails

Nothing is broken for anyone: `latest` stays the last good image. `build_status.py` names the job and
step. The log needs a sign-in to GitHub, which the built-in browser often has. If the step is "Start it
and look", run `as_image.py`: it makes the same checks here. Fix, commit and push again. Do not take a
check out of the workflow to get past it.

Tell the user, also when you only find it by chance: they may be waiting for an update that will not come.
To go back to an older version, put its 7-character tag in place of `latest` in the container's settings.

## When something goes wrong with a real job

The `sand-table` skill has the order of work: read the state, do not clear anything yet. For the
editor's side, look at the job itself (`GET /api/jobs/NAME.gcode` after the user signed in), run
`python fluidnc/tools/analyze.py` on it, and ask the user for the container's log (*Logs* in its menu on
Unraid), which has every step of a transfer. Teach
`fakes.py` what the controller did, so that the test fails, and then fix it.

## Good to know

- Git Bash changes arguments that look like paths. Put `MSYS_NO_PATHCONV=1` in front of
  `git show COMMIT:path` and of anything with `$SD/...`.
- There is no Docker and no `gh` on the user's computer. That is what the scripts are for.
- The files under `fluidnc/patterns` keep LF line ends, or read-back compares fail.
- `scripts/make_icon.py` and `make_tab_icon.py` draw the two icons again, if they should change.
- `docs/images/*.jpg` are pictures of the demo. Take new ones when the page looks different.
