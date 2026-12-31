# Setting up your table

![The settings of a table](images/table-settings.jpg)

*Settings* on the **Table** tab changes the table you are drawing for. *Add a table* makes another
one. With more than one, the list at the top of the tab switches between them.

- [Size](#size)
- [Ball and sand](#ball-and-sand)
- [CoreXY and Cartesian tables](#corexy-and-cartesian-tables)
- [Tables with a turning arm](#tables-with-a-turning-arm)
- [Drawing](#drawing)
- [Controller](#controller)
- [The first run](#the-first-run)
- [Changing a table later](#changing-a-table-later)

Two words mean the same thing everywhere: **you** are the person looking at the table from the side
where pictures should stand upright, and **bottom** is the edge nearest to you.

## Size

Measure where the **middle of the ball** can go, not the glass or the frame. Usually that is the
inside of the frame less one ball. Leave a few millimetres if your frame is not quite straight.

| | |
|---|---|
| Shape | Rectangle, round or oval. A table with a turning arm is always round. |
| Width, height | As you look at the table: left to right, and bottom to top |
| Corner radius | For a rectangle with rounded corners. 0 for square ones. |

## Ball and sand

The ball's diameter and the depth of the sand decide how wide a line is. From that the editor works
out the space between cleaning lines, how dense a fill has to be, what is too small to see, and the
preview. The window shows the width of the groove as you type.

Sand of about a quarter to a third of the ball's diameter works well. Deeper, and the ball may come
off its magnet or push up high ridges. Thinner, and lines are narrow and the table shows through.

## CoreXY and Cartesian tables

Both take the same G-code in X and Y, so for the editor they are alike. The controller does the rest.

| | |
|---|---|
| Counts from | The corner where X and Y are lowest, as you look at the table |
| X runs | Left and right, or up and down |
| Area starts at X, Y | The lowest X and Y the ball may go to. Often 0; more if the home switch is outside the drawing area. |

To find out, home the table and send small moves from your controller's own page. Watch which way
the ball goes when X grows, and when Y grows. The little drawing in the window should show the same
arrows. If a test picture comes out mirrored or turned, this is the setting to change.

## Tables with a turning arm

*Its files are* depends on what your controller reads.

### Theta-rho (`.thr`)

One angle and one radius per line. Many round tables read these files, whatever drives them. Jobs
are files to download, and you put them on the table with its own app.

As usual for `.thr`, the radius runs from 0 in the centre to 1 at the rim, and the angle is in radians
and keeps counting over many turns. By default angle 0 points away from you and it turns clockwise,
which is the usual convention. If a picture comes out turned or mirrored, change *Angle 0 points* or
*It turns*.

### G-code in X and Y

For controllers that work out the angle themselves, with polar kinematics in the firmware. Set the
corner and start as for a CoreXY table. X and Y usually start at minus half the diameter, because
0, 0 is the centre.

### G-code for angle and arm

For controllers that drive the two motors as plain axes.

| | |
|---|---|
| Turning axis, arm axis | The letters your controller uses for them |
| One turn is | How far the turning axis moves for one full turn, in its own units. 360 if it is set up in degrees. |
| Centre to rim is | How far the arm axis moves from the centre to the rim, in its own units |
| Arm shift per turn | On many tables turning also moves the arm, because the arm's gear rolls along. This many arm units are added for every full turn to make up for it. 0 if yours does not do that. If a circle comes out as a spiral, this number or its sign is wrong. |
| Fastest turn | Full turns per minute. Near the centre the ball would need the arm to spin; this is the limit. |

Position 0 must be with the ball in the centre and the arm at angle 0. The speed in the file changes
with every move, so that the ball keeps its pace. A job ends with a `G92` that takes off the whole
turns it made, so the next one does not unwind them all first.

**This format has only been checked by calculation, not on a table.** Please say in an issue how it
went on yours.

## Drawing

| | |
|---|---|
| Speed | Of the ball, in mm per minute. Slower is quieter, and keeps the ball on its magnet. 1500 to 3000 is common. |
| Longest job | Longer jobs get a warning |
| Cleaning lines | Leave it on *Spaced for this ball*, unless you see ridges left between the lines. Then try less. |
| Use the cleaning files on the card | Only for a table with exactly the size and orientation of the author's. On, jobs call shared files in the root of the SD card. Off, or on any other table, each job contains its own passes. |

## Controller

**FluidNC, on the network.** Give its IP address, or a name such as `fluidnc.local` if your server
can find it by that name. A fixed address in your router saves trouble later. It needs an SD card,
and FluidNC's web server and telnet switched on, as they are by default.

FluidNC 4.0.3 is the only version this was used with. In that version, a page of FluidNC itself that
was left open could crash the controller; close it when you are done. So could a folder of more than
a hundred files on the card, which is why the editor keeps its jobs in a folder of their own,
`/editor/`, with 60 at most. See [Where jobs are on the card](using-the-editor.md#where-jobs-are-on-the-card).

**None.** Jobs are files to download. Use this for GRBL, Marlin, Klipper and others, with your own way
of sending files. The G-code is plain: `G90 G21 G94 G54`, one `F`, and `G1` moves. It does not home
the table, and does not switch anything on or off.

## The first run

1. **Look at the size.** Home the table and move the ball by hand control to all four sides, or
   around the rim. It must be free everywhere the editor thinks it can go.
2. **Turn on soft limits** in your controller, if it has them.
3. Make a small test: the *Text* tool, a large **F**, nothing else. An F shows at once if it is
   turned or mirrored, which an O or a star does not.
4. On the **Job** tab set *Cleaning* to **None**, and build it.
5. Start it with a hand near the switch or *Stop*. The first move goes straight to the first point.
6. If the F stands upright and reads properly, do the same with the *Framed* template, which follows
   the whole edge.
7. Then one with *Full clean and level*, and watch the first pass.

If the F is wrong:

| It is | Change |
|---|---|
| Mirrored | *Counts from* to the corner beside it; on a turning arm, *It turns* |
| Upside down | *Counts from* to the opposite corner; on a turning arm, *Angle 0 points* |
| On its side | *X runs*, then try again: it may be mirrored now. On a turning arm, *Angle 0 points* |
| The wrong size | *Width* and *Height*, or the steps per mm in your controller |

## Changing a table later

Changing the size, orientation, mechanism or format makes the table's old jobs unusable, and the
editor refuses to send them. Build them again. Changing the ball, sand, speed or address does not.

Your designs stay as they are. The next time you open one, you can fit it to the new size.

Removing a table moves its settings and jobs to the trash folder. The designs stay.
