# Stand-ins: offline, identical runs

## Principles

- Plug stand-ins into **the project's own interfaces** (protocols, abstract classes, constructor arguments, class names in config files), not by monkeypatching deep functions. Plugged into an interface, the stand-in also teaches the user "this is the part you can swap".
- Script the branches so they **always** happen: errors, retries, the end condition, timeouts.
- Keep stand-ins as small as possible, inside the scripts in `learn/`, with a docstring saying what they replace.
- Stand-ins must return what the real thing returns (the same dict fields, the same exception classes); otherwise the variables the user inspects are fake.
- **Stand-ins must not run ahead while the user sits at a breakpoint**: advance them by how many times they are called, not by wall-clock time (for example, a fake navigation action moves one step each time `done()` is asked). If the project's own watchdogs or timeouts use wall-clock time, a long pause can still trigger them; state that limit at the top of the tour.

## Common dependencies

| Dependency | How |
|---|---|
| LLM | A model class that answers from a script. To simulate a format error, raise the project's own exception on that turn (do not put exception objects in config that gets serialized) |
| HTTP API | If the project uses requests or httpx, use `responses` or `respx` (only if the project already depends on them), httpx's own `MockTransport`, or a client at the interface that returns fixed JSON |
| Database | An in-memory SQLite database with a few rows created by the script; for ORM projects, their test settings |
| File system | Use `learn/sandbox/` as the working directory; its contents must be predictable before each run |
| Time, randomness | Fixed seeds; inject a clock if the project allows it, otherwise accept varying times but never write exact times in the notes |
| ROS actions (Nav2 and similar) | Replace the action client: `wait_for_server` and `send_goal_async` return completed futures (the goal handle); `get_result_async` returns a future that moves one step each time it is asked and calls the feedback callback; `cancel_goal_async` sets the result to CANCELED |
| Hardware, ROS, simulators | Replace the top-level interface (MCP tools, driver classes) with a stand-in that returns recorded data; if that is not possible, say honestly that this part can only be read, not run |

## Examples

- mini-swe-agent ships `DeterministicToolcallModel` for its tests; the tour uses it directly and subclasses it to raise `FormatError` in `query()` on one turn. See `examples/mini-swe-agent/01_scripted.py` at the repository root.
- httpx ships `MockTransport`; the tour plugs a scripted fake server into it. See `examples/httpx/fake_server.py` at the repository root.
