# Unified MCP Server Installer for Windows PowerShell
# Installs Python and/or Node.js implementations when available.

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
    # A later PATH directory can hold any file named node.exe or python.exe. Check the
    # file's signature before probing it: the probe itself runs the candidate.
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

function Find-Node {
    # The server needs Node.js 18 or newer, the floor package.json asks for. Older versions
    # and unsigned files are skipped, so an old or untrusted node.exe first on PATH cannot
    # stand in for a newer signed one.
    $ErrorActionPreference = "Continue"
    foreach ($candidate in @(Get-Command node.exe -All -ErrorAction SilentlyContinue)) {
        if (-not (Test-TrustedExecutable $candidate.Source)) { continue }
        try {
            & $candidate.Source -e "process.exit(Number(process.versions.node.split('.')[0]) >= 18 ? 0 : 1)" 2>$null | Out-Null
            if ($LASTEXITCODE -eq 0) { return $candidate }
        } catch {
            continue
        }
    }
    return $null
}

$version = "1.0.2"
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$pythonSource = Join-Path $repoRoot "server\index.py"
$nodeSource = Join-Path $repoRoot "server\index.js"
$python = Find-Python
$node = Find-Node

if (-not $python -and -not $node) {
    throw "Python 3.8+ or Node.js 18+ is required. On Windows, the runtime must also have a valid Authenticode signature. Install one and retry."
}

$InstallDir = [System.IO.Path]::GetFullPath($InstallDir)
$serverRoot = Join-Path $InstallDir "server"
$configDir = Join-Path $InstallDir "config"
New-Item -ItemType Directory -Path $serverRoot, $configDir -Force | Out-Null

$serverConfig = $null
$clientConfig = $null
if ($python) {
    if (-not (Test-Path -LiteralPath $pythonSource -PathType Leaf)) { throw "Python server source not found: $pythonSource" }
    $pythonDir = Join-Path $serverRoot "python"
    New-Item -ItemType Directory -Path $pythonDir -Force | Out-Null
    $pythonDestination = Join-Path $pythonDir "index.py"
    Copy-Item -LiteralPath $pythonSource -Destination $pythonDestination -Force
    $pythonCommand = $python
    $serverConfig = @{
        name = "Cloudflare Network Diagnostic Tool"
        version = $version
        description = "MCP server for Cloudflare network diagnostics"
        type = "stdio"
        command = $pythonCommand
        args = @($pythonDestination)
        env = @{ PYTHONUNBUFFERED = "1" }
    }
    $clientConfig = @{
        name = "Cloudflare Diagnostic Client"
        version = $version
        description = "MCP Client configuration for Cloudflare Network Diagnostic Tool"
        servers = @{ "cloudflare-diagnostics" = @{ command = $pythonCommand; args = @($pythonDestination); env = @{ PYTHONUNBUFFERED = "1" } } }
    }
    Write-Host "Python server installed at $pythonDestination" -ForegroundColor Green
}

if ($node) {
    if (-not (Test-Path -LiteralPath $nodeSource -PathType Leaf)) { throw "Node server source not found: $nodeSource" }

    $nodeDir = Join-Path $serverRoot "node"
    New-Item -ItemType Directory -Path $nodeDir -Force | Out-Null
    $nodeDestination = Join-Path $nodeDir "index.js"
    Copy-Item -LiteralPath $nodeSource -Destination $nodeDestination -Force
    # The server is an ES module with no runtime dependencies, so this manifest
    # only tells Node to load index.js as a module and no npm install is needed.
    Write-JsonFile (Join-Path $nodeDir "package.json") (@{ type = "module" } | ConvertTo-Json)

    if (-not $serverConfig) {
        $serverConfig = @{
            name = "Cloudflare Network Diagnostic Tool"
            version = $version
            description = "MCP server for Cloudflare network diagnostics"
            type = "stdio"
            command = $node.Source
            args = @($nodeDestination)
        }
        $clientConfig = @{
            name = "Cloudflare Diagnostic Client"
            version = $version
            description = "MCP Client configuration for Cloudflare Network Diagnostic Tool"
            servers = @{ "cloudflare-diagnostics" = @{ command = $node.Source; args = @($nodeDestination) } }
        }
    }
    Write-Host "Node.js server files installed at $nodeDir" -ForegroundColor Green
}

Write-JsonFile (Join-Path $configDir "mcp-server.json") ($serverConfig | ConvertTo-Json -Depth 8)
Write-JsonFile (Join-Path $configDir "mcp-client.json") ($clientConfig | ConvertTo-Json -Depth 8)
Write-Host "Installation v$version complete. Configuration files: $configDir" -ForegroundColor Green
