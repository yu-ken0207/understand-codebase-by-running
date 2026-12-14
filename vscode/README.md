# Understand Codebase by Running

Step through a Python codebase in the debugger and see where you are on a runtime sequence diagram. When a debug session stops at a breakpoint, the diagram beside the editor jumps to the matching step and marks "you are here". Click a step to open its source.

![The diagram follows the debugger](https://raw.githubusercontent.com/yu-ken0207/understand-codebase-by-running/master/docs/images/follow.gif)

This extension is the panel of [understand-codebase-by-running](https://github.com/yu-ken0207/understand-codebase-by-running), which builds tours you can step through: scenarios that run offline with stand-ins for outside services, breakpoints checked to be reached in order, and diagrams recorded from the real calls.

## Getting started

1. Install the command line tool and write a tour into `<project>/learn/tour.json`, by hand or with the Claude Code plugin. See [Quick start](https://github.com/yu-ken0207/understand-codebase-by-running#quick-start).
   ```bash
   pip install understand-codebase-by-running
   ```
2. Build the debug configurations and the diagram:
   ```bash
   ucbr check  learn/tour.json   # every breakpoint is reached, in order
   ucbr build  learn/tour.json   # .vscode/launch.json and learn/README.md
   ucbr player learn/tour.json   # learn/diagrams/player.html
   ```
3. In VS Code, pick a scenario under Run and Debug, set the breakpoints listed in `learn/README.md`, and start debugging. The diagram opens beside the editor at the first stop.

Want to look before installing anything? [Try the player in your browser](https://yu-ken0207.github.io/understand-codebase-by-running/).

## Commands

- **Understand Codebase by Running: Open the Run Diagram**
- **Understand Codebase by Running: Reload the Run Diagram** (after running `ucbr player` again)

## Settings

- `ucbr.playerPath`: the player file, relative to the workspace folder. Default `learn/diagrams/player.html`.
- `ucbr.openOnStop`: open the diagram when the debugger stops. Default `true`.

## Requirements

- A Python debugger (the Python extension's debugpy). The panel reads standard debug adapter messages and does not change how debugging works.
- Python 3.9 or newer for the tool. Linux, macOS and Windows.

The interface is in English and Traditional Chinese, following the tour's `lang` setting.
