# The editor

A web page for drawing on a sand table, and the small server behind it. It needs nothing but
Python 3.13 (no packages) and a browser. The Docker image is that, this folder, and the cleaning
passes and patterns from `../fluidnc`.

    python editor/server/app.py          # http://localhost:8095, data in editor/data
    python editor/tests/demo.py          # http://localhost:8096, pretend tables, password raked-sand

- [Installing](../docs/install.md), with Unraid, updating and all settings
- [Using the editor](../docs/using-the-editor.md)
- [Setting up your table](../docs/tables.md)
- [Troubleshooting](../docs/troubleshooting.md)
- [Working on the code](../CONTRIBUTING.md)

| | |
|---|---|
| `server/` | The Python side |
| `web/` | The page |
| `tests/` | Tests, and the pretend table and GitHub they use |
| `Dockerfile`, `docker-compose.yml` | Build it from the top folder of the repository |
| `unraid/` | Template for Unraid |
