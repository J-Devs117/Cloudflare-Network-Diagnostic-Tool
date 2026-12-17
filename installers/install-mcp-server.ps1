# Python-specific MCP Server Installer for Windows

[CmdletBinding()]
param(
    [string]$InstallDir = (Join-Path $env:APPDATA "Cloudflare-MCP")
)

$ErrorActionPreference = "Stop"

function Write-JsonFile {
    # Windows PowerShell 5.1 writes a byte order mark for `Set-Content -Encoding utf8`, and
    # JSON parsers (Node's JSON.parse, Python's json) reject a file that starts with one.
    param([string]$Path, [string]$Json)
    [System.IO.File]::WriteAllText($Path, $Json + [Environment]::NewLine, (New-Object System.Text.UTF8Encoding($false)))
}

function Test-TrustedExecutable {
    # A later PATH directory can hold any file named python.exe. Check the file's
    # signature before probing it: the probe itself runs the candidate.
    param([string]$Path)
    try {
        $signature = Get-AuthenticodeSignature -LiteralPath $Path -ErrorAction Stop
        return $signature.Status -eq "Valid"
    }
    catch {
        return $false
    }
}

function Find-Python {
    # `python.exe` on a stock Windows PATH is often the Microsoft Store alias, which prints a
    # notice and exits non-zero instead of running Python. Take the first python.exe or
    # py.exe with a valid Authenticode signature that really runs Python 3.8 or newer, the
    # version the server needs. A py.exe launcher can resolve a different interpreter from
    # the one probed, so resolve sys.executable, check its signature too, and return the
    # interpreter path that goes into the configs.
    $ErrorActionPreference = "Continue"
    foreach ($name in @("python.exe", "py.exe")) {
        foreach ($candidate in @(Get-Command $name -All -ErrorAction SilentlyContinue)) {
            if (-not (Test-TrustedExecutable $candidate.Source)) { continue }
            try {
                & $candidate.Source -c "import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)" 2>$null | Out-Null
                if ($LASTEXITCODE -ne 0) { continue }
                # ASCII-escaped JSON survives a pipe whose ANSI code page cannot carry a
                # Unicode path; ConvertFrom-Json restores the original characters.
                $resolvedJson = (& $candidate.Source -c "import json, sys; print(json.dumps(sys.executable))" 2>$null | Out-String).Trim()
                if ($LASTEXITCODE -ne 0 -or -not $resolvedJson) { continue }
                $resolved = $resolvedJson | ConvertFrom-Json
                if (-not $resolved) { continue }
                if (-not (Test-Path -LiteralPath $resolved -PathType Leaf)) { continue }
                if (-not (Test-TrustedExecutable $resolved)) { continue }
                & $resolved -c "import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)" 2>$null | Out-Null
                if ($LASTEXITCODE -eq 0) { return [System.IO.Path]::GetFullPath($resolved) }
            } catch {
                continue
            }
        }
    }
    return $null
}

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$source = Join-Path $repoRoot "server\index.py"
if (-not (Test-Path -LiteralPath $source -PathType Leaf)) {
    throw "Python server source not found: $source"
}

$python = Find-Python
if (-not $python) { throw "Python 3.8 or newer with a valid Authenticode signature is required but was not found on PATH (the Microsoft Store python.exe alias does not count)." }

$InstallDir = [System.IO.Path]::GetFullPath($InstallDir)
$serverDir = Join-Path $InstallDir "server"
$configDir = Join-Path $InstallDir "config"
New-Item -ItemType Directory -Path $serverDir, $configDir -Force | Out-Null
$destination = Join-Path $serverDir "index.py"
Copy-Item -LiteralPath $source -Destination $destination -Force

$pythonCommand = $python
$serverConfig = @{
    name = "Cloudflare Network Diagnostic Tool"
    version = "1.0.2"
    description = "MCP server for Cloudflare network diagnostics"
    type = "stdio"
    command = $pythonCommand
    args = @($destination)
    env = @{ PYTHONUNBUFFERED = "1" }
}
$clientConfig = @{
    name = "Cloudflare Diagnostic Client"
    version = "1.0.2"
    description = "MCP Client configuration for Cloudflare Network Diagnostic Tool"
    servers = @{
        "cloudflare-diagnostics" = @{
            command = $pythonCommand
            args = @($destination)
            env = @{ PYTHONUNBUFFERED = "1" }
        }
    }
}
Write-JsonFile (Join-Path $configDir "mcp-server.json") ($serverConfig | ConvertTo-Json -Depth 8)
Write-JsonFile (Join-Path $configDir "mcp-client.json") ($clientConfig | ConvertTo-Json -Depth 8)
Write-Host "Python MCP server installed at $destination" -ForegroundColor Green
Write-Host "MCP configuration files are in $configDir" -ForegroundColor Green
