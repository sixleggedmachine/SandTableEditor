# Using the editor

- [A first picture](#a-first-picture)
- [Drawing](#drawing)
- [One line, and what that means](#one-line-and-what-that-means)
- [Making it show in the sand](#making-it-show-in-the-sand)
- [Jobs](#jobs)
- [Sending a job to the table](#sending-a-job-to-the-table)
- [Designs and drafts](#designs-and-drafts)
- [Files you can bring in](#files-you-can-bring-in)
- [GitHub](#github)
- [Keys](#keys)

## A first picture

1. **Designs**, then *Big number* under *Start from*.
2. Click the number on the table, and change the text on the right.
3. Switch from **Lines** to **Sand** at the top to see the result. Press play to watch it being drawn.
4. **Job** tab, *Build job*.
5. **Table** tab, *Send to table*, and when the dry run has passed, *Draw now*. Without a
   controller, press *Download*.

## Drawing

![The Job tab with a stone garden, seen as lines](images/job.jpg)

The rail on the left has the tools: select, edit points, freehand, point by point, rectangle,
ellipse, text, the gallery of shapes and patterns, and adding a file.

The **Design** tab lists the objects. The one at the top is drawn last and is on top in the sand.
Drag to change the order. Click an object for its settings:

| | |
|---|---|
| **Place** | Position, size and turn, and buttons to align to the table, or to each other when several are selected |
| **Bold line** | Turns a line into a band of this width. A single groove is easily lost among the stripes; a filled band is not. |
| **Fill** | Hatch, cross-hatch, or lines that follow the outline. *Line spacing* decides whether it reads as solid or as stripes. |
| **Earlier lines go around it** | Lines drawn before this object bend around it instead of running through. Good for stones and letters on a pattern. |
| **Repeat** | In a circle, in rows, or as a mirrored pair |
| **Ball arrives** | How the ball gets to this object: over lines that are there already, along the wall, or straight across |

A photo can become solid shapes, or waves that follow light and dark (*Draw as*).

The eye button at the top has the grid, the background stripes, snapping, the list of keys,
*Download this design* and *Sign out*.

## One line, and what that means

The ball is held by a magnet and is always in the sand, so the whole picture is one line. Between
two objects the editor looks for a way over lines that are already drawn, or along the wall, where
nobody sees it. What is left is shown as a **dashed red line**: open sand the ball has to cross.

It goes around letters and other filled shapes, on their outlines, because a second pass over a fill
leaves a band. Two things in a text cannot be hidden:

- the short links between letters, and one longer link between two rows. Less *Letter spacing* or
  *Line spacing* makes them shorter; letters that touch have none.
- in text without a fill, the step across the stroke to the closed inside of an *o*, *d* or *B*. With
  a fill it disappears.

To get rid of all of them at once, tick **Travel along the cleaning lines** in the *Job* tab. The
last cleaning pass leaves lines all over the table, and they meet at the walls. The ball slips into
one of them, follows it to the next object, by way of the wall if it has to, and comes out there.
Hidden travel is a thin dotted line in the *Lines* view. Good to know:

- The path belongs to the pass of the day in *Runs on*. Change the day or the cleaning, and the
  editor finds a new one. A job always runs the passes it was built with, so it fits on any day.
- It adds a little drawing. After *Full clean and level* that is a minute or a few for a text. After
  a single Hilbert curve, or a spiral on a round table, the way round can be much longer; the time is
  in the *Job* tab.
- A short stretch along the wall can show, where the ball goes from one line to another. Now and then
  a step of up to about 10 mm is left, where an object does not touch any cleaning line.
- It is off in a new design, and there is nothing to follow with *Cleaning* on *None*.

To get rid of a single one:

- let the two objects touch or overlap;
- let them touch a border or another line;
- change the order, so the ball passes something first;
- put it where it does not matter, such as behind a band.

## Making it show in the sand

The **Job** tab lists what is likely to go wrong. The amounts grow and shrink with your ball; these
are for a 16 mm one.

| It says | Why, and what to do |
|---|---|
| *crosses … mm of open sand* | See above |
| *runs the same way as the background stripes* | The last cleaning pass leaves stripes, and a hatch in the same direction disappears in them. Turn the hatch to 45°. |
| *has straight lines along the background stripes* | The same for single lines. Make them bold, or tilt them. |
| *is only … mm across* | Details under about 25 mm are hard to see |
| *reaches over the edge* | The part outside follows the wall. Often that is what you want. |
| *draws nothing* | It is off the table, covered by a mask, or empty |
| *steps across the table one way only* | Raked lines carry sand to one side. Turn on *Out and back*. |
| *The whole job would take … hours* | Longer than the limit in your table's settings |

None of them stops you from building the job.

## Jobs

A job is the file the table runs: cleaning first, then the picture.

| Cleaning | |
|---|---|
| **Full clean and level** | Four passes, or two spirals on a table with a turning arm. The day decides which side they start from, so over a week or two every direction is used equally. |
| **One Hilbert pass**, or **One spiral pass** | Quicker. Wipes the old picture, does little for hills. |
| **None** | Draws over what is there |

*Runs on* matters because the direction of the last pass decides the stripes under the picture. If
you build a job today for next week, choose that day.

The name becomes the file's name: letters, digits and `_`, starting with a letter, 2 to 28 long.
A job is one version of the drawing. After a change, build it again.

## Sending a job to the table

![The Table tab, with the stone garden as it will look in the sand](images/table.jpg)

For a FluidNC controller set up under the table's *Settings*:

1. **Send to table** uploads the file, reads it back to compare it, and runs it in FluidNC's check
   mode, where nothing moves.
2. **Draw now** appears when that has passed. The table starts at once, and wipes what is on it.

The bar at the top shows what the table is doing. **Stop** stops the ball where it is. A stopped
job cannot be continued; the table keeps its position, so the next job can start without homing.

The SD card is only used while the table is idle. A second page, a phone for example, sees the
same progress.

### Where jobs are on the card

The editor keeps its jobs in a folder of their own on the SD card, `/editor/`, and makes that folder
the first time it sends one. The cleaning files that jobs call (`Setup`, `Clean_…`, `Level_…`)
are in the root of the card. A job that needs one the card does not have brings it along; the
editor never replaces or deletes them.

The folder holds 60 files at most. FluidNC lists a whole folder in its memory after every upload
and delete, and a folder of more than a hundred files has crashed a controller that way. When the
folder is full, take jobs off the card that you no longer need: *Delete* on a job, then *From the
card only*.

**List files** reads the card and shows the jobs in `/editor/`, then the cleaning files and
whatever else is in the root. A file in `/editor/` whose job you deleted from the editor has a bin
beside it. Nothing in the root can be deleted from here, except a job the editor itself put there.

Older versions of the editor put their jobs in the root. Such a job still runs from there. It moves
into the folder the next time it is sent; to send one that has not changed, delete it from the card
first. Before a dry run and before drawing, the editor looks where the file is, so a job you moved
into `/editor/` by other means is found too. If the file is gone or was changed, it asks you to send
it again.

To start a job from somewhere else, such as Home Assistant, its file is `/editor/NAME.gcode`.

## Designs and drafts

*Save* keeps a design on the server, for every device. What you are drawing is also kept in the
browser, for each table separately, so closing the page loses nothing.

If the same design was changed on another device, saving asks which one to keep.

A design remembers the table it was drawn for. Opened on another table, it can be fitted or keep
its size. It then becomes a new design, and the original stays.

*Designs* also holds templates, and the patterns that come with the editor.

## Files you can bring in

Use the button at the bottom of the rail, or drop a file on the table. At most 30 MB.

| | |
|---|---|
| **SVG** | Paths and shapes. Text has to be converted to outlines first. Colours and line widths are ignored. |
| **G-code** (`.gcode`, `.nc`, `.g`) | Moves in X and Y. If the file fits your table's own coordinates, it stays where it was; otherwise it is scaled to fit. |
| **Theta-rho** (`.thr`) | From rim to rim on a round or oval table, scaled to fit on others |
| **PNG, JPG, WebP, GIF, BMP** | As solid shapes or shaded waves. High contrast works best. |
| **JSON** | A design downloaded from this editor |

Imported lines are drawn in the order of the file. Files from Sandify work as G-code, `.thr` or SVG;
export them without an erase pattern, because the job has its own cleaning.

## GitHub

Optional. It keeps every version of a design in a repository of yours.

1. On GitHub, create a repository, or pick one. Private is fine.
2. Settings, Developer settings, **Fine-grained tokens**, *Generate new token*. Under *Repository
   access* choose only that repository. Under *Permissions* set **Contents** to **Read and write**.
3. Paste the repository (`owner/name`) and the token on the **GitHub** tab.

*Save to GitHub* stores the drawing, a picture of it, and the jobs built from it, as one commit.
*Versions* opens an older one. *Disconnect* erases the token from the server, and nothing on GitHub.

Tokens expire on the date you chose when you made them. Then make a new one and connect again.

## Keys

| | |
|---|---|
| V, A, P, L, R, E, T | Select, points, freehand, point by point, rectangle, ellipse, text |
| S, I | Shapes and patterns, add a file |
| Space and drag, wheel or pinch, 0 | Move the view, zoom, show the whole table |
| Tab | Switch between lines and sand |
| Arrows, with Shift | Move 1 mm, 10 mm |
| [ and ] | Draw earlier or later |
| Shift, Alt while resizing | Stretch freely, resize from the middle |
| Alt while dragging | No snapping |
| Ctrl Z, Y, C, X, V, D, A, S | Undo, redo, copy, cut, paste, duplicate, select all, save |
| Delete, Esc, Enter | Delete, cancel, finish a line |
