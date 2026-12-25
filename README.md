<p align="center">
  <img src="docs/images/icon.svg" width="180" alt="A sand table seen from above: a steel ball at the end of one line that forms a flower">
</p>

<h1 align="center">Sand table editor</h1>

Draw pictures for a sand table in your browser, see how they will look in the sand, and send them
to the table.

![The editor with a mandala on a round table, shown as it will look in the sand](docs/images/round-table.jpg)

- **Draw** shapes, text, patterns and freehand lines, or bring in SVG, photos, G-code and `.thr` files.
- **See the sand** before the ball moves: grooves, ridges and the stripes the cleaning leaves.
- **One line.** The ball can never be lifted, so everything becomes one continuous line, hidden
  under lines that are already there where possible. With one checkbox it also travels in the lines
  the cleaning leaves, so nothing joins your objects. The editor shows where it cannot be hidden.
- **Any table**: CoreXY, Cartesian or polar; rectangular, rounded, round or oval; any size of table,
  ball and depth of sand.
- **Clean sand first.** Each job starts with cleaning and levelling passes made for your table's
  shape and ball, from a different side every day so the sand does not pile up.
- **Checked twice.** Every job is read back and compared before it is saved, and again after it is
  sent. With a FluidNC controller it does a dry run before you can start it.
- **Versions on GitHub**, if you want them, in a repository of your own.

It runs on your own server or PC and needs no account and no cloud.

## Quick start

With Docker, on a 64-bit Intel or AMD machine:

```sh
docker run -d --name sand-table-editor --restart unless-stopped \
  -p 8095:8095 -v sand-table-editor:/data \
  -e EDITOR_PASSWORD=choose-one -e TZ=America/Chicago \
  ghcr.io/sixleggedmachine/sand-table-editor:latest
```

Open `http://SERVER:8095`, sign in, go to the **Table** tab, and describe your table under *Settings*.

Without Docker, with Python 3.13 and a copy of this repository: `python editor/server/app.py`.

To look around without a table, run `python editor/tests/demo.py`. It pretends to be three tables.

## Documentation

| | |
|---|---|
| [Installing](docs/install.md) | Unraid, Docker, Raspberry Pi, plain Python; updating, backups, settings, security |
| [Using the editor](docs/using-the-editor.md) | Drawing, warnings, jobs, files, GitHub, keys |
| [Setting up your table](docs/tables.md) | Every setting explained, for each kind of table, and how to test it safely |
| [Troubleshooting](docs/troubleshooting.md) | What each message means, and common questions |
| [Working on the code](CONTRIBUTING.md) | How it is built, tests, the API, adding a shape |

## What has been tried, and what has not

| | |
|---|---|
| CoreXY table, 840 × 1450 mm, FluidNC 4.0.3 | The table this was made for. Its jobs have run on the machine. |
| Other sizes and shapes, X and Y G-code | Tested by calculation and against a pretend controller |
| `.thr` files | Tested by calculation; not yet run on a table |
| G-code for a turning arm | Tested by calculation; **not yet run on a table** |
| Other FluidNC versions | Not tried |
| Controllers other than FluidNC | Not supported directly. Download the job and use your own sender. |

Whatever your table is, do the [first run](docs/tables.md#the-first-run) with a hand near the switch.

## What is in this repository

| Folder | |
|---|---|
| `editor/` | The editor: a Python server and a web page, with no other packages |
| `docs/` | The documentation |
| `fluidnc/` | The author's own table: cleaning passes, patterns, scripts, notes and backups. The editor uses its `tools` and `patterns`. |
| `index.html`, `assets/`, `libraries/` | The original [Sand Table Pattern Maker](docs/original-pattern-maker.md) by Mark Roland |
| `.claude/` | Notes that let Claude Code help with the author's table |

## Credits and licence

The editor, its documentation and the `fluidnc` folder are under the [MIT licence](LICENSE): use,
change and share them freely, as long as you keep the copyright notice. These parts belong to
others, and keep their own licences:

- **Sand Table Pattern Maker.** This repository began as a copy of
  [Sand Table Pattern Maker](https://github.com/markroland/sand-table-pattern-maker) by
  [Mark Roland](https://markroland.com/portfolio/sand-table), licensed
  [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/), which does not allow
  commercial use. That licence applies to `index.html`, `assets/`, `sketch.properties`,
  `sand_table_pattern_maker.jpg` and [its documentation](docs/original-pattern-maker.md).
- **[p5.js](https://p5js.org)** in `libraries/` is under the LGPL.
- **The controller's web page**, `index.html.gz` and `favicon.ico` in
  `fluidnc/flash_backup_2026-12-13/`, is [ESP3D-WEBUI](https://github.com/MitchBradley/ESP3D-WEBUI),
  as it comes with [FluidNC](https://github.com/bdring/FluidNC).

The editor uses none of these files.
