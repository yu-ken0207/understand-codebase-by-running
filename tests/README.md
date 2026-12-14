# Tests

## follow_debugger.js: does the panel follow the debugger?

`tour.py check` proves every breakpoint is reached. This test covers the rest of the path: when the debugger stops, does the VS Code extension build the right message, and does the player place the stop on the diagram?

It runs without opening a VS Code window, so it works over ssh and in CI:

1. Runs each configuration in `<project>/.vscode/launch.json` under the real debugpy adapter, with a breakpoint on every stop that `tour.py check` reports.
2. Passes the adapter's messages to [`vscode/extension.js`](../vscode/extension.js) itself; only the `vscode` module is faked (on Windows it uses a lower-case drive letter, as VS Code does).
3. Sends the resulting messages to `learn/diagrams/player.html` in headless Chrome and reads what the panel shows.

It fails when a stop is missing, a frame does not come back as the breakpoint's file and line, the panel switches to the wrong scenario, or the panel cannot place a stop.

```bash
# once: build the example (examples/httpx/setup.sh or setup.ps1), then
httpx/.venv/bin/pip install debugpy      # Windows: httpx\.venv\Scripts\python.exe -m pip install debugpy
npm install playwright-core              # or point PLAYWRIGHT_CORE at an existing copy

node tests/follow_debugger.js httpx
```

Chrome must be installed; set `UCBR_CHROME` to use another Chrome or Chromium executable. Checked on Linux and Windows with the httpx example: 18 stops in 3 scenarios.
