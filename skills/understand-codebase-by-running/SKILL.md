---
name: understand-codebase-by-running
description: Builds a runnable, step-through tour of a codebase so the user can understand its architecture (especially code an AI wrote) by debugging it. Finds the main path, replaces outside dependencies (LLMs, databases, networks, hardware) with scripted stand-ins so every run is offline and identical, writes a VS Code launch.json and a list of breakpoints with notes, and runs every scenario to confirm each breakpoint is reached. Also draws runtime sequence diagrams, builds an interactive player, and reports which changed lines a tour executes. Use when the user says "walk me through this codebase with the debugger", "understand codebase by running", "tour this repo", "I want to see how this code runs step by step", "help me understand this repo's architecture (by running it)", or in Traditional Chinese 「帶我用偵錯模式看懂這個專案」「導覽這個專案」「我想一步一步看程式怎麼跑」. Python only for now.
---

# understand-codebase-by-running: tours you can step through

The goal is not to debug for the user. It is to **let them start the debugger, step through, read the variables, and understand the architecture themselves**. You only pave the way: it runs, it stops in the right places, and every stop says what to look at.

**Conversation first, documents second.** The user should understand without opening files. Explain the architecture, the flow and each scenario in the conversation with diagrams and tables; `learn/README.md` is a reference for later.

The tool is `scripts/tour.py` at the root of this repository, two folders up from this skill's folder: resolve the skill folder's real path first (it may be a link), then use `../../scripts/tour.py` (written `TOUR` below). Full examples are in `../../examples/`. `TOUR` needs Python 3.9 or newer; on Windows use `python` where this file says `python3`.

## Steps

1. **Understand it before designing the tour** (read it yourself; do not ask the user to read it).
   - Language, entry points (CLI, `main`, example scripts), the core loop or main path, how the parts pass data.
   - List outside dependencies: LLMs and APIs, databases, network services, the file system, hardware, time and randomness.
   - First give the user a 5 to 10 line overview in text (a table of the parts plus one pass through the main path) so they know what they are about to see.

2. **Pick the routes**: one main path plus one or two branches.
   - Main path: the shortest scenario that still passes through every core part.
   - Branches: error handling, end conditions, retries. These are key to the design, but a real run may never reach them, so script them so they always happen.

3. **Make stand-ins so runs are offline and identical** (the most important step; see `references/stubs.md`).
   - Look for the project's own first: fake models, fixtures, mocks, helpers under `test_*`. The project's own stand-ins mark a boundary the maintainers accept.
   - Only if there are none, write the smallest stand-in inside `learn/`. **Never change the project's source.**
   - Scenario 1 is always offline; a version with real dependencies can be scenario 2.

4. **Environment.** If the project already has an environment setup (conda, an `env.sh`, ROS, anything you must source), use it: write `learn/python.sh` that sources it and then runs `exec python "$@"`, and point `python` in `tour.json` at it; the editor and `check` both use it. Otherwise create `.venv` in the project and `pip install -e .`.
   - Add generated files to `.git/info/exclude`; do not touch `.gitignore`. In the user's own repo, exclude `learn/` at first and ask whether to commit it.

5. **Write the tour**: `learn/0N_<name>.py` (one script per scenario, with a docstring listing the turns it goes through) plus `learn/tour.json`.
   - Each stop is located by `file` plus `match` (a piece of text on that line), not by line number; add `nth` when the text appears more than once.
   - `look` says which variables to look at and what they mean; `next` names the debugger action ("Step over", "Step into", "Continue"), never a key, because keys differ between editors (the README has a key table).
   - 5 to 8 stops per scenario. Split into two scenarios if there are more.
   - Put stops on lines *inside* a branch, not on a condition that every loop iteration evaluates (such as `if cancel_event.is_set()`): the condition is hit on the first iteration, so the order is wrong and the user keeps stopping.
   - `nth` counts occurrences in file order, not by function. If unsure, run `check`; it will tell you.

6. **Verify** (after every change, without waiting to be asked).
   ```bash
   python3 TOUR check learn/tour.json   # runs every scenario: each stop reached, in order
   python3 TOUR build learn/tour.json   # writes learn/README.md and .vscode/launch.json
   ```
   - `check` reports "hit N times". When N is more than 1, think about how often the user will stop there and say so in the note (for example, an `except` clause also stops when a different exception is checked against it).
   - On "missed" or "reorder", fix the script or move the stop; do not just change the note.
   - With threads, hit counts vary with timing; write a range, not an exact number.
   - Finally run once under debugpy (the one bundled with the VS Code Python extension) to confirm the path from the editor works too:
     `PYTHONPATH=<debugpy bundled libs> <python> -m debugpy --listen 127.0.0.1:5899 <script>`

7. **Deliver in the conversation.**
   - Run `TOUR diagram learn/tour.json` first (it caches the recorded calls and draws the full diagrams for the README).
   - Fold the participants into 6 to 8 boxes with `diagram.groups` in `tour.json` and draw an overview: `TOUR diagram learn/tour.json --scenario 01 --overview --max 40 --title "Overview: ..." --out <tmp>/overview.svg`.
   - Show the diagram to the user if your environment can display images, and paste the table the tool prints, adding one "why" per row.
   - After the overview, zoom into the key part of the scenario: `--threads`, `--after name#n`, `--until`, `--hide noisy,functions`; at most 15 steps and 8 participants per diagram.
   - Only then say which breakpoints to set and which configuration to run; the full notes are in `learn/README.md`. Tell the user they can paste variables when stopped and you will explain them against the source.
   - When the user later asks "how does this part run", answer the same way with a slice and a table; do not send them to the files.
   - Without a way to show images (a plain terminal), paste only the table; it must make sense on its own.

## Runtime sequence diagrams

```bash
python3 TOUR diagram learn/tour.json    # runs each scenario and draws learn/diagrams/<id>.svg (and .mmd); build embeds them in the README
```

- The diagram comes from what actually ran: only calls between participants (module plus class) are drawn, repeats are folded into `×N`, one color per thread, stand-ins get dashed boxes, exceptions are red dashed lines ("raises X").
- `diagram` settings in `tour.json`: `start_at` (start drawing at this call, including it) or `start_after` (start after this function, to skip setup), `overview_hide` (groups left out of the overview and treated as transparent, such as URL, encoding, utilities), `hide` (participants or function names left out and treated as transparent: arrows connect to their caller), `threads` (thread name prefix to display name), `stub_dirs`, `skip_dirs`.
- Left out by default as noise: special methods (`__bool__`, `__str__` and so on; `__init__` and `__call__` stay), property access (`@property`), and KeyError, IndexError or AttributeError raised inside a special method and caught. Libraries with many data objects (such as httpx's URL and Headers) are unreadable without this.
- A plain generator woken by `next()` or `.send()` is drawn as "name (resumed)" (for example httpx's auth flow, where the client hands a 401 back to the auth generator); async coroutines resuming after `await` are not drawn.
- `notes` keys are matched in order: full function name (`Request.__init__`, `sync_auth_flow (resumed)`), `Participant.function`, function name.
- Draw once and count the participants; above 15, hide helpers (logging, config, time functions) with `hide`. Convert to PNG and look at it yourself (`rsvg-convert`).
- Recorded calls are cached (`learn/diagrams/<id>.calls.json`, excluded from git); add `--refresh` after changing the code or a scenario.
- `groups` keys match name prefixes in order: put specific ones (classes) before broad ones (folders).
- Static architecture diagrams are out of scope; static tools do that well. These diagrams add what they cannot show: how it actually ran and how threads hand work to each other.

## Interactive player

```bash
python3 TOUR player learn/tour.json     # writes learn/diagrams/player.html, one tab per scenario
```

- Overview (`diagram.groups`) or detail; clicking a box in the overview switches to detail and highlights what is inside. Sequence or timeline (the timeline shows what runs at the same time). Threads can be hidden. Previous, next, play, a slider, arrow keys and space.
- Under each step: who calls whom, why (`diagram.notes`; keys can be function names or `Class.function`), thread, time, source location; functions that contain a tour stop are marked ★.
- Write `notes` while building the tour (one "why" for every function that appears) and ask the user to review them; the tables in the conversation use the same text.
- To open it: in the editor's terminal run `python3 -m http.server 8977 --bind 127.0.0.1` in `learn/diagrams`, then in VS Code run `Simple Browser: Show` with `http://127.0.0.1:8977/player.html`; stop the server afterwards. Over a remote connection VS Code forwards the port, so a local browser works too.
- Keep the layout compact: one header row (title, scenario menu, toggles, threads); the diagram gets at least 60% of the height.
- After changing it, click through it in a headless browser (tabs, timeline, a box, the last step), take screenshots and check that the console has no errors.

## Following the debugger (VS Code extension, `vscode/`)

- Once installed, a debug stop opens `learn/diagrams/player.html` beside the editor and jumps to the step for the function that stopped, marked "you are here". A later line in the same function means the same call (stay); the same or an earlier line means a new call (move to the next one). When the stopped function is not drawn, it marks the step that function is calling on that line. Clicking a step opens its source.
- The debug configuration's `program` selects the scenario, so use the launch.json that `tour.py build` writes.
- Commands: "Understand Codebase by Running: open the run diagram" and "... reload the run diagram" (after regenerating player.html). `scripts/build_vsix.py` packages the extension without Node.

## Reviewing a change

Once a tour exists, it can show whether a change is executed by the scenarios:

```bash
python3 TOUR diff learn/tour.json --base main            # a PR: working tree vs main
python3 TOUR diff learn/tour.json --commit abc123         # a past commit: found in today's code with git blame
python3 TOUR diff learn/tour.json --base main --md learn/out/review.md
```

- Counts executable lines inside function bodies only; test files are listed separately as "tests added by this change".
- Tell the user plainly about changed lines that were not reached: the tour did not verify them; look at tests or add a scenario.
- "All reached" does not mean every outcome was tried (lines, not both sides of a condition); say so when delivering.

## Rules

- Language: `lang` in `tour.json` (`en` or `zh-TW`) sets the language of the player, diagram labels, generated README and command-line messages. Write the tour content (scenario names, stop notes, notes, group names) in the user's language; examples meant for the public are in English.
- Public text (notes, README, player) never names editor keys: say "start debugging", "Continue", "Step over", "Step into"; keys appear only in the README's key table.
- For screenshots or videos, set `"debug_console": "internalConsole"` in `tour.json` so debugging does not open a terminal whose prompt shows the user name, host name and path.
- Never change the project's source; everything lives in `learn/` and `.vscode/`.
- Scenario 1 must not need a network, an API key or special hardware.
- Never say "it stops here" without having run it.
- Leave deleting folders such as `learn/sandbox/` to the user; never `rm -rf` with wildcards.
