<#
.SYNOPSIS
    Run evolving-kg-drift checks inside WSL2 (bypasses Windows Smart App Control
    blocking unsigned pyarrow/parquet.dll on the Windows host without changing
    any security policy).

.EXAMPLE
    .\scripts\run_tests_wsl.ps1
    .\scripts\run_tests_wsl.ps1 -All
    .\scripts\run_tests_wsl.ps1 -PytestArgs "tests/scientific -q"
#>
[CmdletBinding()]
param(
    [string]$Distro = "Ubuntu",
    [string]$VenvPath = "~/.venv-evolving-kg",
    [switch]$All,
    [switch]$VerifyG1,
    [switch]$Ruff,
    [string]$PytestArgs = "-q --tb=short"
)

$ErrorActionPreference = "Stop"

$RepoWin = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$RepoWsl = (wsl -d $Distro -- wslpath -a $RepoWin).Trim()
if (-not $RepoWsl) {
    throw "Failed to translate repo path via wslpath in distro '$Distro'."
}

$RunG1 = $All -or $VerifyG1
$RunRuff = $All -or $Ruff

$Script = @"
set -euo pipefail
VENV=$VenvPath
PY="`$VENV/bin/python"
if [ ! -x "`$PY" ]; then
    echo "[ERROR] Missing WSL venv at `$PY" >&2
    echo "Create it with:" >&2
    echo "  ~/.local/bin/python3.11 -m venv ~/.venv-evolving-kg" >&2
    echo "  ~/.venv-evolving-kg/bin/python -m pip install -r '$RepoWsl/requirements.lock.txt'" >&2
    exit 2
fi
cd '$RepoWsl'
if [ "$($RunG1.ToString().ToLower())" = "true" ]; then
    echo "=== verify_g1.py --ci --code-checks ==="
    "`$PY" scripts/verify_g1.py --ci --code-checks
fi
if [ "$($RunRuff.ToString().ToLower())" = "true" ]; then
    echo "=== ruff check . ==="
    "`$PY" -m ruff check .
fi
echo "=== pytest $PytestArgs ==="
"`$PY" -m pytest $PytestArgs
"@

$Script = $Script -replace "`r", ""
$ScriptB64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($Script))
wsl -d $Distro -- bash -c "echo $ScriptB64 | base64 -d | bash"
exit $LASTEXITCODE
