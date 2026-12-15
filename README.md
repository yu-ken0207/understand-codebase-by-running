# understand-codebase-by-running

[繁體中文](README.zh-TW.md)

**Turn a Python codebase you do not understand into a tour you can step through, with a diagram of what actually ran.**

A *tour* is a few small scenarios that run the real code, plus the breakpoints worth stopping at and a note on what to look at in each. Outside services such as LLM APIs or databases are replaced by *stand-ins*: small fakes that answer from a script, so every run is offline and gives the same result. An AI coding agent writes it for you; you step through it in your debugger.

### ▶ [Try the example in your browser](https://yu-ken0207.github.io/understand-codebase-by-running/)

Step through httpx retrying a request after a 401 without installing anything, or [watch the 47-second demo](docs/demo.mp4). Using it on your own code needs Python and, for the debugger panel, VS Code.

![The debugger stops in httpx and the diagram beside it jumps to the matching step](docs/images/follow.gif)

*Above: the debugger stops inside httpx, and the diagram on the right jumps to the matching step and marks where you are.*

## Why

Reading code tells you what *could* happen. Running it shows what *does* happen: which object calls which, on which thread, in what order, and where an exception really goes. This project builds that view from real runs instead of guessing from the source.

It is useful when you need to understand code you did not write, including code an AI assistant wrote for you, and when you review a change and want to know whether the changed lines are ever executed.

## What it does

- **Runnable tours.** For a chosen scenario it writes a small script, replaces outside services (LLM APIs, networks, robots, databases) with scripted stand-ins so every run is offline and identical, and lists breakpoints with what to look at in each one.
- **Checked breakpoints.** `tour.py check` runs every scenario and confirms each breakpoint is actually reached, in order. Stops that are never hit are reported, not guessed.
- **Runtime sequence diagrams.** `tour.py diagram` records the real calls and draws them: one color per thread, repeated sections folded into `×N`, stand-ins marked, exceptions drawn as dashed lines, and code that passes control back and forth with a generator (as httpx's auth does) shown as "resumed" steps.
- **Interactive player.** `tour.py player` writes one HTML file: step forward and back, overview or detail, sequence or timeline (shows what runs at the same time), and a note on every step.
- **Follows your debugger.** The VS Code extension opens the player next to the editor. When the debugger stops, the diagram jumps to the matching step and marks where you are; clicking a step opens its source.
- **Change coverage for reviews.** `tour.py diff --base main` lists which changed lines the scenarios executed and which they never reached. [See a real example on an httpx commit](docs/review-example.md).

![Runtime sequence diagram of httpx retrying a request after a 401 Digest challenge](docs/images/sequence-diagram.png)

![The player stepping through the httpx Digest auth scenario](docs/images/player.png)

## How it compares

| Tool | How it builds its view | Covers a whole repo quickly | Setup per project | For code review | Runs the code | Follows your debugger |
|---|---|---|---|---|---|---|
| [CodeTour](https://github.com/microsoft/codetour) | Tours written by hand | No | Writing tours by hand | No | No | No |
| [archify](https://github.com/tt-a1i/archify) | AI reads the repo and draws diagrams | Yes | Point it at the repo | PR walkthroughs on the diagram | No | No |
| [Understand-Anything](https://github.com/Egonex-AI/Understand-Anything) | AI knowledge graph and guided tours | Yes | Run one command on the repo | Diff impact on the graph | No | No |
| [noodles](https://github.com/unslop-xyz/noodles) | tree-sitter call graph and LLM diagrams | Yes | Point it at the repo | PR analysis | No | No |
| understand-codebase-by-running | Runs scenarios with stand-ins and records real calls | No, only the paths you script | Scenarios and stand-ins for outside services | Which changed lines the scenarios run | Yes | Yes (VS Code) |

**Use a static tool** to get a map of a whole repository fast, especially a large one. **Use this one** for the few paths you need to really understand or review: it covers far less, but every step on its diagrams happened, with real values you can inspect in the debugger. They work well together.

## Reviewing a change

```bash
python3 scripts/tour.py diff <project>/learn/tour.json --base main
```

The report lists each changed function and which of its changed lines the scenarios ran. Lines that were not reached were not verified by the tour; check them with tests or ask for a scenario. Reached does not mean correct: a line can run while its condition only ever goes one way. [A real example, with how to read it](docs/review-example.md).

## Cost and trust

- **Is it worth it for your project?** Count the outside things your main path touches (databases, HTTP APIs, LLMs, queues, hardware, the clock). For each one, check whether the project's tests already fake it; those are nearly free. Each one without a fake needs a stand-in, and that is most of the work. [How to make each kind](skills/understand-codebase-by-running/references/stubs.md).
- **Writing a tour.** The slow part is stand-ins for outside services. A library that ships its own test doubles (httpx has `MockTransport`) is quick; a robot client that talks to ROS and a simulator took much longer. An AI agent does most of the writing, but you should read the scenario scripts and stand-ins.
- **What `check` proves.** It runs every scenario and confirms each breakpoint is reached in order. It does not prove the notes are right; notes written by an AI need a human read.
- **CI.** `tour.py check` exits non-zero when a stop is missed or out of order, so it can run in CI and catch a tour that no longer matches the code.
- **Speed.** Tracing slows every Python line. In the httpx example, a 0.05 s run takes about 0.4 s under `check` and 0.5 s while recording calls (8 to 10 times slower), so keep scenarios short.

## Quick start

**Run the example first** (clones httpx, installs it in a virtual environment, checks every breakpoint, builds the player):

```bash
git clone https://github.com/yu-ken0207/understand-codebase-by-running
bash understand-codebase-by-running/examples/httpx/setup.sh
```

On Windows (PowerShell), run the second line as `powershell -ExecutionPolicy Bypass -File understand-codebase-by-running\examples\httpx\setup.ps1`, and use `python` wherever this page says `python3`.

**Then for your own project.** Requirements: Python 3.9 or newer, on Linux, macOS or Windows, and VS Code with the Python extension if you want to debug and use the panel.

1. **Write a tour** into `<project>/learn/`, one of three ways:
   - **Claude Code**: install the plugin, then open your project and ask for a runnable tour.
     ```
     /plugin install understand-codebase-by-running --marketplace yu-ken0207/understand-codebase-by-running
     ```
     On versions before 2.1.275, run `/plugin marketplace add yu-ken0207/understand-codebase-by-running` first, then `/plugin install understand-codebase-by-running@understand-codebase-by-running`.
   - **Another AI assistant** (Cursor, Copilot, Codex and so on): give it [`SKILL.md`](skills/understand-codebase-by-running/SKILL.md) as instructions and ask it to follow them for your project.
   - **By hand**: write one small script per scenario and a `tour.json` like this:
     ```json
     {
       "title": "Understand myproject by running it",
       "lang": "en",
       "python": ".venv/bin/python",
       "scenarios": [
         {"id": "01", "name": "Scenario 1: one request", "script": "learn/01_one_request.py"}
       ],
       "stops": [
         {"scenario": "01", "file": "myproject/server.py", "match": "response = self.handle(request)",
          "look": "what `request` holds before it is handled", "next": "Step into"}
       ]
     }
     ```
     `script` runs one scenario; `match` is text on the line to stop at (no line numbers, so the tour survives edits). For databases, HTTP APIs, LLMs or hardware, see [how to make stand-ins](skills/understand-codebase-by-running/references/stubs.md). Full examples: [`examples/`](examples/).
2. **Check and build.** The tool needs nothing beyond Python. Run it from this repository as below, or `pip install understand-codebase-by-running` and type `ucbr` in place of `python3 scripts/tour.py`.
   ```bash
   # every breakpoint is reached, in order?
   python3 scripts/tour.py check   <project>/learn/tour.json
   # learn/README.md and .vscode/launch.json
   python3 scripts/tour.py build   <project>/learn/tour.json
   # sequence diagrams (SVG and Mermaid)
   python3 scripts/tour.py diagram <project>/learn/tour.json
   # learn/diagrams/player.html
   python3 scripts/tour.py player  <project>/learn/tour.json
   ```
3. **Debug.** Open the project in VS Code, pick a scenario under Run and Debug, set the listed breakpoints, and start debugging.
4. **Panel (optional).** Install [Understand Codebase by Running](https://marketplace.visualstudio.com/items?itemName=yu-ken0207.understand-codebase-by-running) from the Visual Studio Marketplace, or search for it in the VS Code Extensions view. The player opens next to the editor whenever the debugger stops. Each [release](https://github.com/yu-ken0207/understand-codebase-by-running/releases) also has the `.vsix` file for installing offline.

## Examples

- [`examples/httpx`](examples/httpx): a GET request, Digest auth retried after a 401, and a redirect that ends in an error. Uses httpx's own `MockTransport`.
- [`examples/mini-swe-agent`](examples/mini-swe-agent): an agent loop driven by a scripted model, including a format error and the submit path.

## Status and limits

- Early. Tested on three projects (a coding agent, an HTTP client and a ROS 2 robot client).
- Python only (`sys.settrace`). Threads are followed, each in its own color; for `asyncio` code, a coroutine is drawn when it starts, not every time it resumes after `await`. Child processes are not traced.
- The player, diagrams, generated README and command-line messages come in English and Traditional Chinese (`lang` in `tour.json`). The agent skill writes tours in your language.
- Libraries with many small data objects (such as httpx's URL and Headers) produce noisy diagrams; special methods and properties are hidden by default, and `diagram.hide` and `overview_hide` in `tour.json` hide the rest.
- Timers in your code keep running while you sit at a breakpoint; a long pause can trigger the project's own timeouts.

## License

[Apache-2.0](LICENSE)
