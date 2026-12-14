# Recording the demo video

The demo is recorded from a browser build of VS Code (openvscode-server) driven by a script, so it can be re-recorded whenever the UI changes. The cursor, click ripples, captions and title cards are drawn by the page itself; the frames are cut into an mp4 afterwards.

## Setup (once)

1. **httpx with the example tour.** Clone https://github.com/encode/httpx, create `.venv` and `pip install -e .`, copy [`examples/httpx`](../examples/httpx) into `httpx/learn/`, then run `scripts/tour.py build` and `scripts/tour.py player` on `httpx/learn/tour.json`.
2. **Workspace settings** in `httpx/.vscode/settings.json`, so the recording is clean:
   ```json
   {
     "workbench.colorTheme": "Default Dark Modern",
     "workbench.startupEditor": "none",
     "workbench.secondarySideBar.defaultVisibility": "hidden",
     "chat.disableAIFeatures": true,
     "debug.internalConsoleOptions": "neverOpen",
     "editor.fontSize": 15,
     "editor.minimap.enabled": false,
     "breadcrumbs.enabled": false,
     "git.enabled": false
   }
   ```
3. **openvscode-server** from https://github.com/gitpod-io/openvscode-server/releases, with the Python debugger and this extension:
   ```bash
   OVS=<openvscode-server>/bin/openvscode-server
   $OVS --extensions-dir ~/.ucbr-demo/ext --server-data-dir ~/.ucbr-demo/data \
        --install-extension ms-python.python --install-extension ms-python.debugpy
   python3 scripts/build_vsix.py vscode /tmp/ucbr.vsix
   $OVS --extensions-dir ~/.ucbr-demo/ext --server-data-dir ~/.ucbr-demo/data --install-extension /tmp/ucbr.vsix
   ```
4. **playwright-core** (`npm i playwright-core`) and a Chrome or Chromium.

## Record

```bash
$OVS --host 127.0.0.1 --port 3010 --without-connection-token \
     --extensions-dir ~/.ucbr-demo/ext --server-data-dir ~/.ucbr-demo/data &
UCBR_WORKSPACE=/path/to/httpx UCBR_CHROME=/usr/bin/google-chrome node demo/record.js /tmp/demo-rec
python3 demo/cut.py /tmp/demo-rec demo.mp4
```

The example tour sets `"debug_console": "internalConsole"`, so no terminal (and no shell prompt with your user, host and path) appears on screen. Check the frames before publishing anyway.

`record.js` resets the workspace each run (breakpoints, open editors, panels), so it can be run again until the take looks right. Stop the server when you are done.
