# Working on the code

Problems and ideas are welcome as issues. [Asking for help](docs/troubleshooting.md#asking-for-help) lists
what to put in one. Please open an issue before a large change. The editor is under the
[MIT licence](LICENSE), and so is anything you add to it.

## Run it

Python 3.13 and a browser are enough. For the tests of the page you also need Node 22 or later.
There are no packages to install and there is no build step: change a file and reload the page.

```sh
python editor/tests/demo.py          # http://localhost:8096, with pretend tables and a pretend GitHub
python editor/server/app.py          # http://localhost:8095, data in editor/data
```

The demo's password is `raked-sand`. It cannot reach a real table, so use it for everything you try.
If its port is taken: `PORT=8097 python editor/tests/demo.py`.

## Test it

```sh
(cd editor && node --test)                      # drawing: geometry, the one line, imports, every kind of table
python -m unittest discover editor/tests        # the server, against the same pretend table and GitHub
```

Two scripts do the same faster, and find what otherwise only shows in the image. Docker is not needed:

```sh
python .claude/skills/sand-editor/scripts/run_tests.py    # both of the above, side by side: half a minute
python .claude/skills/sand-editor/scripts/as_image.py     # starts the server with only the files the image gets
```

Pushing to GitHub runs both, builds the image, starts it, signs in, and publishes it from the main
branch only. See [`.github/workflows/editor.yml`](.github/workflows/editor.yml).

## How it fits together

The page draws in millimetres, upright, as the viewer sees the table. It turns the objects into one
line and sends the points. The server adds the cleaning passes, translates to the machine's
coordinates, writes the file, reads it back, and compares.

| Server, `editor/server/` | |
|---|---|
| `app.py` | Routes, static files, limits |
| `auth.py` | Sign-in cookie |
| `tables.py` | Table settings, and from the viewer's coordinates to the machine's |
| `passes.py` | Cleaning passes for any shape of table |
| `formats.py` | Writes and reads X Y G-code, polar G-code and `.thr` |
| `jobs.py` | Builds jobs |
| `table.py` | FluidNC: upload, read back, dry run, start, stop |
| `store.py`, `github.py` | Designs, and their versions on GitHub |

| Page, `editor/web/js/` | |
|---|---|
| `boot.js`, `login.js` | Start-up: signs in, picks the table, then loads the rest for it |
| `geom.js` | The table's shape and plain geometry |
| `types.js` | Shapes and patterns |
| `compose.js`, `graph.js`, `fill.js` | Objects become one line; the way over existing lines and around filled shapes (`routing.test.mjs`); fills |
| `sim.js`, `view.js` | The sand, and the canvas |
| `check.js` | Warnings |
| `state.js` | The design, undo, older files |
| `importers.js`, `raster.js` | SVG, G-code, `.thr`, photos |
| `main.js`, `panels.js`, `tables.js`, `form.js` | Buttons, keys and forms |
| `templates.js` | Starting points |

Things that are easy to break:

- `geom.js` and `tables.py` describe the same rim and the same coordinates. `tables.test.mjs`
  compares them for every kind of table.
- The first table's jobs call files that are on the SD card already, so `passes.py` has to give the
  same lines as `fluidnc/tools` for that table. A test compares them.
- The image holds only what `.dockerignore` names, and a folder it does not name is missing without an
  error. Look there when you move files. `as_image.py` compares the image's files with yours.
- Files in `fluidnc/patterns` must keep LF line ends, because uploads are compared byte for byte.
- The SD card is never used while the table moves, one file at a time, with pauses. Jobs go into
  the folder `/editor/` on the card, 60 at most, and only the shared cleaning files into the root:
  the controller has crashed listing a folder of more than a hundred files. The pretend table in
  `tests/fakes.py` has folders too. [`fluidnc/README.md`](fluidnc/README.md) has the reasons.
- FluidNC takes at most 127 characters in a line, notes included, and goes into alarm over a longer one.
- The repository and the image are public. Keep addresses, names and tokens out of both.

## Add a shape

Add an entry to `TYPES` in `types.js`:

```js
diamond: { label: 'Diamond', group: 'Shapes', area: true, set: [mm('w', 'Width', 120, 5, 1450), mm('h', 'Height', 200, 5, 1450)],
  gen: ({ w, h }) => ring([[0, -h / 2], [w / 2, 0], [0, h / 2], [-w / 2, 0]]) },
```

`set` lists its settings: name, label, start value, lowest, highest, and if needed the step and a
hint for the mouse. `mm` grows with the table, `by` with the ball, and `num` stays as it is. `gen`
returns lines around 0, 0, with y upward. `area: true` means that its outlines are closed, do not
cross themselves, and can be filled. It then appears in the gallery. The tests try every shape on the
first table and on a round one, but only with its start values: add a test for the extremes of your
settings.

## The API

JSON over HTTP. Sign in first, and keep the cookie:

```sh
curl -c jar -H 'X-Sand-Editor: 1' -d '{"password": "raked-sand"}' http://localhost:8096/api/session
curl -b jar http://localhost:8096/api/tables
```

Everything except `GET` needs the header `X-Sand-Editor: 1`. Errors are `{"error": "a sentence"}`. Where a
table is meant, give its `id` as `?table=` or as `"table"` in the body; without it, the first one is used.

| | |
|---|---|
| `GET /api/health` | Is it running. No sign-in. |
| `GET`, `POST`, `DELETE /api/session` | Is a sign-in needed; sign in `{password, keep}`; sign out |
| `GET /api/config` | Version, tables, GitHub state |
| `GET`, `POST /api/tables`, `PUT`, `DELETE /api/tables/ID` | Table settings |
| `GET`, `POST /api/projects`, `GET`, `PUT`, `DELETE /api/projects/ID` | Designs |
| `GET /api/library`, `GET /api/library/NAME` | Patterns that come with the editor |
| `GET /api/prep?prep=rotation&date=2027-01-01` | The cleaning passes of a day |
| `GET`, `POST /api/jobs`, `DELETE /api/jobs/NAME` | Jobs; build one `{name, table, points, prep, date}` |
| `GET /api/jobs/NAME.gcode` or `.thr` | The file |
| `GET /api/table/status`, `task`, `card` | State, progress, files on the card: the editor's folder and the root |
| `POST /api/table/send`, `run`, `delete` | `{name}`. Answers at once; follow `task`. **`run` moves the table.** `delete` takes the job off the card, and also clears a file in the editor's folder that has no job any more. |
| `POST /api/table/stop` | Stops the ball where it is |
| `/api/github/...` | See `app.py` |

This is what the page itself uses, and it can change with any version.
