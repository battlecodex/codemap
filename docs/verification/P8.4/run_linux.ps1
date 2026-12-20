# Run from the skill checkout with a local python:3.12-slim image and Linux wheels.
[CmdletBinding()]
param([switch]$Regression, [switch]$ReleaseChecks, [string]$Pattern = 'test_*.py')
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../..')).Path
$files = @(
    'skills', 'tests', 'adapters', 'LICENSE', 'THIRD_PARTY_NOTICES.txt',
    'docs/verification/P7.1/matrix.json',
    'docs/verification/P7.2/shared-100.json',
    'docs/verification/P7.2/check_results.py',
    'docs/verification/P7.3/check_results.py',
    'docs/verification/P7.3/shared-100-1.json',
    'docs/verification/P7.5/pilot.py',
    'docs/verification/P8.4/check_core.py',
    'docs/verification/P8.4/expected.json',
    'docs/verification/P8.2/check_coexistence.py',
    'docs/verification/P8.3/matrix.py',
    'docs/verification/P9.3/manifest.json',
    'docs/verification/P9.3/check_packages.py',
    'docs/verification/P9.4/regression.py',
    'docs/verification/P9.4/check_clean.py'
)
$flags = @('run', '--rm', '-i', '--pull=never', '--network', 'none', '--read-only',
           '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges', '--user', '65534:65534',
           '--tmpfs', '/tmp:rw,exec,nosuid,size=512m', '-e', 'HOME=/tmp', '-w', '/tmp')
foreach ($file in $files) {
    $source = (Resolve-Path -LiteralPath (Join-Path $root $file)).Path
    $flags += @('--mount', "type=bind,source=$source,target=/src/$file,readonly")
}
$wheels = (Resolve-Path -LiteralPath (Join-Path $root '.venv/p84-linux')).Path
$flags += @('--mount', "type=bind,source=$wheels,target=/wheels,readonly")
$flags += @('python:3.12-slim', 'python', '-I', '-B', '-')
if ($Regression) { $flags += @('--regression', $Pattern) }
if ($ReleaseChecks) { $flags += @('--release-checks') }

$OutputEncoding = [System.Text.UTF8Encoding]::new($false)
@'
import os, shutil, subprocess, sys
shutil.copytree("/src", "/tmp/check", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
os.chdir("/tmp/check")
python = "/tmp/venv/bin/python"
subprocess.run([sys.executable, "-I", "-B", "-m", "venv", "--without-pip", "/tmp/venv"], check=True)
subprocess.run([sys.executable, "-I", "-B", "-m", "pip", "--python", python, "--disable-pip-version-check",
                "install", "-q", "--no-cache-dir", "--no-compile", "--no-index", "--find-links=/wheels",
                "--only-binary=:all:", "-r", "skills/read-codebase/scripts/requirements-structural.txt"], check=True)
subprocess.run([python, "-I", "-B", "docs/verification/P8.4/check_core.py"], check=True)
if "--release-checks" in sys.argv:
    for script in ("regression.py", "check_clean.py"):
        subprocess.run([python, "-I", "-B", "docs/verification/P9.4/" + script], check=True)
elif "--regression" in sys.argv:
    subprocess.run([python, "-I", "-B", "-m", "unittest", "discover", "-s", "tests", "-p", sys.argv[2], "-v"], check=True)
'@ | docker @flags
if ($LASTEXITCODE -ne 0) { throw "Linux check failed ($LASTEXITCODE)" }
