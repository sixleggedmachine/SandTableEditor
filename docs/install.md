# Installing

- [Unraid](#unraid)
- [Docker](#docker)
- [Raspberry Pi and other ARM machines](#raspberry-pi-and-other-arm-machines)
- [Without Docker](#without-docker)
- [Settings](#settings)
- [Updating](#updating)
- [Backups](#backups)
- [Security](#security)
- [Removing it](#removing-it)

The editor is small: about 30 MB of memory when it has nothing to do. The computer it runs on must be able to reach your
table's controller on ports 80 (web) and 23 (telnet). You can also run it with no controller at
all, and download the jobs.

## Unraid

1. Copy [`editor/unraid/sand-table-editor.xml`](../editor/unraid/sand-table-editor.xml) to
   `/boot/config/plugins/dockerMan/templates-user/my-sand-table-editor.xml` on the server.
2. On the Docker page choose **Add Container**, and pick *sand-table-editor* under **Template**.
3. Set **Table address** to your controller's IP address, or leave it empty. Set a **Password**.
4. Press **Apply**, then open the page from the container's icon, or at `http://SERVER:8095`.

If port 8095 is taken, change *Web page* to another one.

**The icon.** If Unraid shows a question mark instead of the sand table, or you installed the editor
before it had an icon, the editor can supply the picture itself:

1. On the Docker page, click the container's icon and choose **Edit**.
2. Turn on **Advanced View**, at the top right.
3. Set **Icon URL** to `http://SERVER:8095/icon.png`, with your server's address, and press **Apply**.

If the old icon stays, reload the page with Ctrl+F5.

## Docker

```sh
docker run -d --name sand-table-editor --restart unless-stopped \
  -p 8095:8095 -v sand-table-editor:/data \
  -e EDITOR_PASSWORD=choose-one -e TZ=America/Chicago \
  ghcr.io/sixleggedmachine/sand-table-editor:latest
```

Or build it from a copy of this repository, with [`editor/docker-compose.yml`](../editor/docker-compose.yml):

```sh
docker compose -f editor/docker-compose.yml up -d --build
```

Every build is also tagged with the first seven characters of its commit, for example
`sand-table-editor:cddeaec`. Use such a tag to stay on, or go back to, one version.

## Raspberry Pi and other ARM machines

The published image is for 64-bit Intel and AMD only. Build your own from a copy of this
repository. It takes a minute, and there is nothing to compile:

```sh
docker build -f editor/Dockerfile -t sand-table-editor .
```

Then use the `docker run` command above with `sand-table-editor` as the last line.

## Without Docker

Python 3.13 and a copy of this repository are all it needs:

```sh
python editor/server/app.py
```

The page is at `http://localhost:8095`, and the data goes to `editor/data`. Settings are environment
variables, for example `EDITOR_PASSWORD=choose-one python editor/server/app.py`.

## Settings

All of them are optional.

| Variable | Default | |
|---|---|---|
| `EDITOR_PASSWORD` | empty | Asked for on the sign-in page. Changing it signs everyone out. Empty: no sign-in, so everyone on your network can use the editor and start the table. |
| `TABLE_HOST` | empty | Address of the first table's controller. You can also set it in the editor, which then takes precedence. |
| `TZ` | `UTC` | Your time zone, such as `Europe/Amsterdam`. It decides when a new day begins for the levelling rotation. |
| `PUID`, `PGID` | `99`, `100` | Owner of the files in `/data`. The defaults are Unraid's. |
| `PORT` | `8095` | Port inside the container |
| `DATA_DIR` | `/data` | Where everything is kept |
| `TABLE_HTTP_PORT`, `TABLE_TELNET_PORT` | `80`, `23` | Ports that go with `TABLE_HOST` |
| `TABLE_PAUSE` | `3` | Seconds to wait after each use of the SD card. Shorter pauses have crashed a controller. |

## Updating

- **Unraid:** *Check for Updates* on the Docker page, then *apply update*. If no update is offered,
  turn on *Advanced View* and choose *Force update*.
- **Docker:** `docker pull ghcr.io/sixleggedmachine/sand-table-editor:latest`, then
  `docker rm -f sand-table-editor` and the `docker run` command again. Compose: the same command as before.

Designs, jobs, tables, the GitHub connection and sign-ins are in `/data`, so an update leaves them
alone. Reload the page afterwards. The version is at the bottom of the eye button's window.

## Backups

Everything is in `/data`:

| | |
|---|---|
| `projects/` | Your designs, one file each |
| `jobs/` | Built jobs |
| `tables.json` | Table settings, once you have changed any |
| `trash/` | Deleted designs, removed tables and the jobs of those tables. Nothing here is removed by itself. |
| `secrets/` | The GitHub token and the key that signs sign-ins. **Keep this one private.** |

Copy the folder to back it up, and put it back to restore it. To restore a deleted design, move its
file from `trash/` to `projects/` and take the number out of its name.

## Security

- Set a password. Anyone who can open the page can start your table.
- The page is plain HTTP and made for a home network. To reach it from outside, use a VPN, or a
  reverse proxy that adds HTTPS. Do not forward the port. The proxy should send
  `X-Forwarded-Proto: https`, so the sign-in cookie is only ever sent over HTTPS.
- After five wrong passwords, an address has to wait 30 seconds. Behind a proxy everyone shares one address.
- A sign-in lasts 30 days with *Keep me signed in*, and otherwise until the browser closes, 12 hours at most.
- FluidNC itself has no password in its usual setup. Whoever can reach it can move the table
  without the editor.
- A GitHub token is stored on the server only, and never sent back to the page. Give it access to one repository.

To report a security problem, please use *Report a vulnerability* on the repository's Security
tab if it is there, and otherwise write an issue that says only that you found one.

## Removing it

Remove the container, and `/data` if you do not want your designs any more. Jobs that were sent
stay on the table's SD card, in the folder `/editor/`, or in the root if an older version sent them.
