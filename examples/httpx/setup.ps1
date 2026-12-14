# Set up the httpx example in one go on Windows: clone httpx, install it in a virtual environment, copy this tour
# into httpx\learn\, check that every breakpoint is reached, then build launch.json, the README, diagrams and the player.
#
# usage: powershell -ExecutionPolicy Bypass -File examples\httpx\setup.ps1 [target folder]      (default: .\httpx)
param([string]$Target = "httpx")
$ErrorActionPreference = "Stop"

$Here = $PSScriptRoot
$Tool = (Resolve-Path "$Here\..\..").Path
$HttpxRef = "e347fb5"          # the httpx commit this tour was written and checked against
$Py = if ($env:PYTHON) { $env:PYTHON } else { "python" }

function Run {
    & $args[0] $args[1..($args.Count - 1)]
    if ($LASTEXITCODE -ne 0) { throw "failed: $args" }
}

if (-not (Test-Path "$Target\.git")) { Run git clone --quiet https://github.com/encode/httpx $Target }
Set-Location $Target
Run git checkout --quiet $HttpxRef

if (-not (Test-Path .venv)) { Run $Py -m venv .venv }
Run .venv\Scripts\python.exe -m pip install --quiet --upgrade pip
Run .venv\Scripts\python.exe -m pip install --quiet -e .

New-Item -ItemType Directory -Force learn | Out-Null
Copy-Item "$Here\tour.json", "$Here\*.py" learn\

$T = "$Tool\scripts\tour.py"
Run $Py $T check   learn\tour.json
Run $Py $T build   learn\tour.json
Run $Py $T diagram learn\tour.json | Out-Null
Run $Py $T player  learn\tour.json

$Root = (Get-Location).Path
Write-Host ""
Write-Host "Ready."
Write-Host "  Step through it: open $Root in VS Code, pick a scenario under Run and Debug, set the breakpoints listed in"
Write-Host "                   learn\README.md and start debugging."
Write-Host "  Player:          python -m http.server 8000 --directory $Root\learn\diagrams   then open http://127.0.0.1:8000/player.html"
