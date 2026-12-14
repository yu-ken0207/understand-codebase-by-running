# understand-codebase-by-running

[繁體中文](README.zh-TW.md)

Understand a Python codebase by running it, step by step.

Your AI coding agent writes a **tour**: a few small runnable scenarios plus the breakpoints worth stopping at, with a note on what to look at in each. You step through it in your debugger, and a diagram of what actually ran follows along.

**[Try it in your browser](https://yu-ken0207.github.io/understand-codebase-by-running/)** (step through httpx retrying a request after a 401, nothing to install) · **[Watch the 47-second demo](docs/demo.mp4)**

![The debugger stops in httpx and the diagram beside it jumps to the matching step](docs/images/follow.gif)

## Why

Reading code tells you what *could* happen. Running it shows what *does* happen: which object calls which, on which thread, in what order, and where an exception really goes. This project builds that view from real runs instead of guessing from the source.

It is useful when you need to understand code you did not write, including code an AI assistant wrote for you, and when you review a change and want to know whether the changed lines are ever executed.

## What it does

- **Runnable tours.** For a chosen scenario it writes a small script, replaces outside services (LLM APIs, networks, robots, databases) with scripted stand-ins so every run is offline and identical, and lists breakpoints with what to look at in each one.
- **Checked breakpoints.** `tour.py check` runs every scenario and confirms each breakpoint is actually reached, in order. Stops that are never hit are reported, not guessed.
- **Runtime sequence diagrams.** `tour.py diagram` records the real calls and draws them: one color per thread, repeated sections folded into `×N`, stand-ins marked, exceptions drawn as dashed lines, and generator hand-offs (`.send()`) shown as "continue" steps.
- **Interactive player.** `tour.py player` writes one HTML file: step forward and back, overview or detail, sequence or timeline (shows what runs at the same time), and a note on every step.
- **Follows your debugger.** The VS Code extension opens the player next to the editor. When the debugger stops, the diagram jumps to the matching step and marks where you are; clicking a step opens its source.
- **Change coverage for reviews.** `tour.py diff --base main` lists which changed lines the scenarios executed and which they never reached.

![Runtime sequence diagram of httpx retrying a request after a 401 Digest challenge](docs/images/sequence-diagram.png)

![The player stepping through the httpx Digest auth scenario](docs/images/player.png)

## How it compares

| Tool | How it builds its view | Runs the code | Follows your debugger |
|---|---|---|---|
| [CodeTour](https://github.com/microsoft/codetour) | Tours written by hand | No | No |
| [archify](https://github.com/tt-a1i/archify) | AI reads the repo and draws diagrams; PR walkthroughs | No | No |
| [Understand-Anything](https://github.com/Egonex-AI/Understand-Anything) | AI knowledge graph, guided tours, diff impact | No | No |
| [noodles](https://github.com/unslop-xyz/noodles) | tree-sitter call graph and LLM diagrams | No | No |
| understand-codebase-by-running | Runs scenarios with stand-ins and records real calls | Yes | Yes (VS Code) |

The static tools cover a whole repository quickly. This one covers fewer paths, but every step on its diagrams really happened.

## Quick start

**Run the example first** (clones httpx, installs it in a virtual environment, checks every breakpoint, builds the player):

```bash
git clone https://github.com/yu-ken0207/understand-codebase-by-running
bash understand-codebase-by-running/examples/httpx/setup.sh
```

**Then for your own project.** Requirements: Python 3.11 or newer for the target project, and VS Code with the Python extension if you want to debug and use the panel.

1. **Write a tour.** With [Claude Code](https://docs.anthropic.com/en/docs/claude-code), install the skill by copying or linking this folder to `~/.claude/skills/understand-codebase-by-running`, open the project you want to learn, and ask for a runnable tour. The skill writes `learn/` (scenario scripts, stand-ins, `tour.json`). You can also write `tour.json` by hand; see [`examples/`](examples/).
2. **Check and build.**
   ```bash
   python3 scripts/tour.py check   <project>/learn/tour.json   # every breakpoint is reached?
   python3 scripts/tour.py build   <project>/learn/tour.json   # learn/README.md and .vscode/launch.json
   python3 scripts/tour.py diagram <project>/learn/tour.json   # sequence diagrams (SVG and Mermaid)
   python3 scripts/tour.py player  <project>/learn/tour.json   # learn/diagrams/player.html
   ```
3. **Debug.** Open the project in VS Code, pick a scenario under Run and Debug, set the listed breakpoints, and start debugging.
4. **Panel (optional).** Run `Developer: Install Extension from Location...` and choose the [`vscode/`](vscode/) folder. The player opens next to the editor whenever the debugger stops. To get an installable file instead, run `python3 scripts/build_vsix.py vscode understand-codebase-by-running.vsix` (no Node needed).

## Examples

- [`examples/httpx`](examples/httpx): a GET request, Digest auth retried after a 401, and a redirect that ends in an error. Uses httpx's own `MockTransport`.
- [`examples/mini-swe-agent`](examples/mini-swe-agent): an agent loop driven by a scripted model, including a format error and the submit path.

## Status and limits

- Early. Tested on three projects (a coding agent, an HTTP client and a ROS 2 robot client).
- Python only (`sys.settrace`).
- The player, diagrams, generated README and command-line messages come in English and Traditional Chinese (`lang` in `tour.json`). The agent skill writes tours in your language.
- Some projects need their own noise rules (`diagram.hide`, `overview_hide`) before diagrams read well.
- Timers in your code keep running while you sit at a breakpoint; a long pause can trigger the project's own timeouts.

## License

[Apache-2.0](LICENSE)
