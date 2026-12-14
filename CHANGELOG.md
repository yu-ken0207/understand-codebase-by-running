# Changelog

## 0.3.1

- VS Code extension on the Visual Studio Marketplace and Open VSX: English commands and settings with Traditional Chinese translations, an icon, a store page. Each release attaches the `.vsix` and publishes it to both stores by trusted publishing.

## 0.3.0 (2026-12-14)

First release on PyPI: `pip install understand-codebase-by-running`, then `ucbr check|build|diagram|player|diff`.

- Claude Code plugin with a marketplace entry: `/plugin install understand-codebase-by-running --marketplace yu-ken0207/understand-codebase-by-running`.
- Python 3.9 and 3.10 supported (3.11+ before); diagrams are the same on every version.
- Windows supported: `.venv\Scripts\python.exe`, UTF-8 files, case-insensitive paths, `examples/httpx/setup.ps1`.
- `tests/follow_debugger.js`: end-to-end test that the panel follows the debugger, without opening VS Code.
