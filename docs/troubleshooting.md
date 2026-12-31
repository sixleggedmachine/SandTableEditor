# Troubleshooting

- [Opening the page and signing in](#opening-the-page-and-signing-in)
- [Reaching the table](#reaching-the-table)
- [Sending and running a job](#sending-and-running-a-job)
- [The picture in the sand](#the-picture-in-the-sand)
- [Files](#files)
- [GitHub](#github)
- [Common questions](#common-questions)
- [Asking for help](#asking-for-help)

The container's log says what the server did: `docker logs sand-table-editor`, or *Logs* in the
container's menu on Unraid.

## Opening the page and signing in

| | |
|---|---|
| The page does not open | Is the container running? Is the port the one you chose? Open `http://SERVER:8095/api/health`; it should say `{"ok": true}`. |
| *The editor's server did not answer* | The page is open, but the server is gone or restarting. Your drawing is still in the browser. |
| *That password is not right* | It is the value of `EDITOR_PASSWORD`. If you forgot it, set a new one in the container's settings and restart it. |
| *Too many wrong passwords* | Wait the number of seconds it says |
| A browser pop-up asks for a user name | That is a version from before 25 December 2026. [Update](install.md#updating), then reload the page. |
| It asks again and again | The browser refuses cookies for this address, or a proxy removes them |
| The page looks wrong after an update | Reload it with Ctrl F5 |

## Reaching the table

| | |
|---|---|
| *No address is set* | Put your controller's address in the table's *Settings*, or choose *None* under *Kind* |
| *The table did not answer*, *Not answering* | Is it on, and is the address right? Can the server reach it: `ping` it from there. The editor uses the web port (80) and the telnet port (23); both have to be on in FluidNC. A name that ends in `.local` often does not work inside a container, so try the IP address. |
| *Safe mode* | FluidNC restarted after a crash and waits. Restart the controller. |
| *Alarm* | The controller stopped for a reason of its own, such as a limit switch. Clear it on the controller's own page (*Unlock*, or the command `$X`), home the table, and try again. After an alarm in a dry run nothing has moved, so clearing it is enough. Close the controller's page afterwards. |
| *The table is not idle*, *The table is drawing* | The SD card is left alone while the table moves. Wait, or press *Stop*. |
| *The controller cannot read its SD card* | Take the card out and in, and check that it is FAT32 |

## Sending and running a job

| | |
|---|---|
| *did not read back the same* | The upload was damaged, so do not run the file. Send it again. If it happens often, check the Wi-Fi signal, or raise `TABLE_PAUSE`. |
| *The dry run failed* with `error:…` or `ALARM:…` | The number is FluidNC's. A limit error means that the area in the table's settings is larger than the soft limits in the controller. |
| *The dry run stopped at line …* | The controller refused that line of the file named, for the reason given, and went into alarm. Nothing moved. Clear the alarm (see *Alarm* above). If the file is your job, build it again. If that does not help, it is a mistake in the editor: please [write an issue](#asking-for-help) with the message. |
| *is longer than the controller accepts* | FluidNC takes at most 127 characters in a line, and jobs built with an editor from before 27 December 2026 can have a longer one. Build the job again. |
| *The dry run did not finish in 10 minutes*, and the table shows *Alarm* | An editor from before 27 December 2026. Update it, clear the alarm and build the job again. |
| *a file it calls is missing from the card* | The job uses the shared cleaning files. Send the job again, which adds missing ones. Or turn off *Use the cleaning files on the card*. |
| *was built for another table, or before this table's settings were changed* | Build it again on the Job tab |
| *The editor's folder on the card holds 60 files* | `/editor/` is kept small, because a very full folder has crashed a controller. Take jobs off the card that you no longer need: *Delete* on a job, then *From the card only*. *List files* shows what is in the folder, with a bin beside files whose job is gone. |
| *is not on the card as it was sent* | Something else removed, moved or changed the file on the card. Send the job again. |
| *The folder /editor/ could not be made on the card* | Is the card full or write-protected, or is there a file called `editor` in its root? |
| A job is still in the root of the card | An older version of the editor sent it there, and it runs from there. See [Where jobs are on the card](using-the-editor.md#where-jobs-are-on-the-card) for moving it. |
| *The table took the request but did not start moving* | Look at the controller's own page. Often it has to be homed first. |
| *would look like one of the shared files* | Choose a name that does not begin like `Clean_`, `Level_` or `Setup` |
| *The finished job did not pass its check, so it was not kept* | A mistake in the editor, and not yours. Please [write an issue](#asking-for-help) with the design. |
| The job stopped halfway | It cannot be continued. Check the controller's page for the reason, then draw it again. |

## The picture in the sand

| | |
|---|---|
| Mirrored, upside down, on its side | See the table at the end of [The first run](tables.md#the-first-run) |
| Shifted, or cut off at one side | *Area starts at X, Y* or the size is not right |
| A line runs through the picture | The ball had to cross open sand. See [One line](using-the-editor.md#one-line-and-what-that-means). |
| A band runs through filled letters | The job was built by an older version. Update the container, open the design and build the job again. |
| Lines are hard to see | Make them bold and filled, and not in the direction of the stripes |
| The preview is much sharper than the sand | Check the ball and sand in the settings. Fine sand shows more than coarse sand. |
| Ridges are left between the cleaning lines | Give *Cleaning lines* your own, smaller spacing |
| Sand piles up on one side | Use *Full clean and level*, and build each job for the day it runs, so the direction changes. A table that is not level also does this. |
| The ball comes off its magnet | Less sand, a lower speed, or both |
| A circle becomes a spiral on a turning arm | *Arm shift per turn* |

## Files

| | |
|---|---|
| *This SVG holds only text* | Convert the text to outlines in the program it came from, or type it with the *Text* tool |
| An SVG comes in empty or partly | Bitmaps, patterns and clipped parts inside an SVG are left out |
| G-code comes in smaller than it was | It did not fit this table's coordinates, so it was scaled. Set its size under *Place*. |
| A photo is one dark patch | Change *Threshold*, or choose *Shaded waves* under *Draw as* |
| *Not a readable SVG*, *No moves were found* | The file is damaged, or something else than its name says |

## GitHub

| | |
|---|---|
| *GitHub did not accept the token* | It is mistyped, expired or revoked. Make a new one. |
| *GitHub cannot find that with this token* | Write the repository as `owner/name`, and check that the token covers it |
| *can read … but not write to it*, *GitHub refused* | The token needs *Contents: Read and write* |
| *The repository was renamed or moved* | Connect again with its new name |

## Common questions

**Does it work with my controller?** With FluidNC it can send and start jobs. With all others you
download the job, and send it your own way. See [Controller](tables.md#controller).

**Can it drive servos, lights or a second ball?** No.

**Can I use inches?** No. Everything is in millimetres; one inch is 25.4 mm.

**Can several people use it at once?** Yes. When two change the same design, the second is asked
which one to keep. The table does one thing at a time.

**Can it start a job at a set time?** No. Once a job is on the card, anything that can start a file on
FluidNC can do it, such as Home Assistant. The file is `/editor/NAME.gcode`. Older versions of the
editor put it in the root of the card, so a job that is sent again has to be started from its new place.

**Can it play a list of patterns?** No. One job is one picture.

**Does it work on a phone or tablet?** Yes, with the panels under the table. Drawing is easier with
a mouse or a pen.

**Which browsers?** Current versions of Chrome, Edge, Firefox and Safari should all do. It has been
tested in Chrome's engine only.

**Why does a different day give another picture of the sand?** The direction of the cleaning
passes depends on the date. Choose the day under *Runs on*.

**Does it send anything to the internet?** Only to GitHub, and only after you connect it.

**Is there a version for a Raspberry Pi?** You can [build it](install.md#raspberry-pi-and-other-arm-machines) in a minute.

## Asking for help

Please look through this page first. Then write an issue with:

- the version, at the bottom of the eye button's window;
- your table's settings: shape, size, mechanism, format, controller and its version;
- what you did, what you expected, and what happened, with the message word for word;
- the design, from the eye button and *Download this design*, if it is about a drawing;
- the container's log, if it is about sending or running a job. Read it first, and take out addresses you do not want to share.

Never post a password or a GitHub token.
