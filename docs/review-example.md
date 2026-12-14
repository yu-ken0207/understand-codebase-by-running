# Example: reviewing a change with `tour.py diff`

The change: httpx commit [7b19cd5](https://github.com/encode/httpx/commit/7b19cd5), "Move utility functions from _utils.py to _client.py". The question a reviewer asks: **which of these changed lines does the tour actually run, and which would I have to verify another way?**

```bash
python3 scripts/tour.py diff httpx/learn/tour.json --commit 7b19cd5
```

`--commit` finds the lines that commit wrote in today's code (with `git blame`); for a pull request use `--base main` instead. The report, unedited:

---

Counts executable lines inside function bodies only (comments, blank lines, def headers and module-level lines are left out). A line that was not reached means the tour's scenarios never executed that change; check it another way, or ask for a scenario or test.

**Total: 2 of 6 changed lines reached** (4 not reached)

## httpx/_client.py: 2 of 6 changed lines reached (that commit added 35 lines to this file; 16 are still there, the rest were rewritten later)
(4 more lines run at import time as definitions; not counted)

- `_is_https_redirect` (3 changed): none reached
  - [71-73](https://github.com/encode/httpx/blob/e347fb5/httpx/_client.py#L71)　`and _port_or_default(url) == 80`
- `_same_origin` (1 changed): all reached
- `BaseClient._redirect_headers` (2 changed): 1 not reached
  - [553](https://github.com/encode/httpx/blob/e347fb5/httpx/_client.py#L553)　`if not _is_https_redirect(request.url, url):`

## Tests added by this change (not counted; use them to check what the tour did not reach)

- tests/test_utils.py: (helpers, no new test functions)

Note: this is whether each line ran, not whether every outcome was tried. A line can run while its condition always goes the same way (for example, a stall check that runs every tick in a scenario that never stalls).


---

## How to read it

- **Reached:** `_same_origin` ran in scenario 3, when httpx followed the 302 from `/old` to `/new`. You can set a breakpoint there and watch it with real values.
- **Not reached:** `_is_https_redirect` and line 553 only run when a redirect **leaves the origin** (for example, from `http://` to `https://`). The tour's redirect stays on the same host, so nothing here verified those lines. For a review that means: read the commit's tests for that path, or ask for a scenario that redirects from http to https.
- **Moved code looks small:** the commit added 35 lines to the file but only 6 executable lines of it are still there and counted; the rest are definitions, comments, or were rewritten by later commits.
- **Reached is not the same as correct:** a line that ran may still have only been tried one way. The report shows where the tour can help you look, not whether the change is right.
