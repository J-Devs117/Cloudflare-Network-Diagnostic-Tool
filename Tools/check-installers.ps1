#!/usr/bin/env pwsh
# Regression check for the PowerShell MCP installers.
#
# Each installer must write config files whose "command" and first "args" entry
# point at a real, absolute script that answers a JSON-RPC session.
#
# The unified installer must also refuse a Node.js older than the server's 18 floor, and
# say so with one error. A node.exe that fails the version probe stands in for Node.js 16,
# so the floor is tested on a runner whose own Node.js is new enough to install.
#
# By default the installers in this repository are checked. Pass -InstallersRoot to
# check the copy inside an extracted release archive instead. Archive mode keeps to the
# archive contract: it runs both packaged installers and handshakes what they wrote. The
# old-Node refusal check runs only against this repository, so a pack built under an earlier
# installer policy can still be verified:
#
#   python Tools/check-archive.py dist/v1.0.0/mcp-installer-pack.tar.gz --extract-to dist/pack
#   ./Tools/check-installers.ps1 -InstallersRoot dist/pack

[CmdletBinding()]
param(
    [string]$InstallersRoot
)

$ErrorActionPreference = "Stop"
$archive = $PSBoundParameters.ContainsKey("InstallersRoot")
if ($archive) {
    if ([string]::IsNullOrWhiteSpace($InstallersRoot)) {
        Write-Host "FAIL: -InstallersRoot needs a directory" -ForegroundColor Red
        exit 1
    }
    $root = (Resolve-Path -LiteralPath $InstallersRoot).Path
} else {
    $root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
}
$installersDir = Join-Path $root "installers"
$failures = @()
$expectedTools = @("dns_check", "doh_test", "export_results", "health_score", "trace_route" | Sort-Object)
$protocolVersion = "2024-11-05"

function Fail {
    param([string]$Message)

    Write-Host "FAIL: $Message" -ForegroundColor Red
    $script:failures += $Message
}

function Invoke-Session {
    param(
        [string]$Label,
        [string]$Command,
        [string[]]$Arguments,
        [hashtable]$Environment = @{}
    )

    $startInfo = [System.Diagnostics.ProcessStartInfo]::new()
    $startInfo.FileName = $Command
    foreach ($argument in $Arguments) { $startInfo.ArgumentList.Add($argument) }
    $startInfo.RedirectStandardInput = $true
    $startInfo.RedirectStandardOutput = $true
    $startInfo.RedirectStandardError = $true
    $startInfo.UseShellExecute = $false
    $startInfo.StandardOutputEncoding = [System.Text.Encoding]::UTF8
    $startInfo.StandardErrorEncoding = [System.Text.Encoding]::UTF8
    foreach ($key in $Environment.Keys) { $startInfo.Environment[$key] = [string]$Environment[$key] }

    $process = $null
    try {
        $process = [System.Diagnostics.Process]::Start($startInfo)

        $initialize = @{
            jsonrpc = "2.0"
            id      = 1
            method  = "initialize"
            params  = @{
                protocolVersion = $protocolVersion
                capabilities    = @{}
                clientInfo      = @{ name = "check-installers"; version = "0" }
            }
        }
        $process.StandardInput.WriteLine(($initialize | ConvertTo-Json -Compress -Depth 10))
        $process.StandardInput.Flush()
        $line = $process.StandardOutput.ReadLine()
        if (-not $line) {
            throw "no reply to initialize; stderr: $($process.StandardError.ReadToEnd())"
        }
        $reply = $line | ConvertFrom-Json
        if ($reply.result.protocolVersion -ne $protocolVersion) {
            throw "answered protocol '$($reply.result.protocolVersion)', expected $protocolVersion"
        }

        $process.StandardInput.WriteLine('{"jsonrpc":"2.0","method":"notifications/initialized"}')
        $process.StandardInput.Flush()

        $process.StandardInput.WriteLine('{"jsonrpc":"2.0","id":2,"method":"tools/list"}')
        $process.StandardInput.Flush()
        $line = $process.StandardOutput.ReadLine()
        if (-not $line) { throw "no reply to tools/list" }
        $actual = @(($line | ConvertFrom-Json).result.tools | ForEach-Object { $_.name } | Sort-Object)
        if (($actual -join ",") -ne ($expectedTools -join ",")) {
            throw "tools/list returned '$($actual -join ', ')', expected '$($expectedTools -join ', ')'"
        }

        $process.StandardInput.WriteLine('{"jsonrpc":"2.0","id":3,"method":"ping"}')
        $process.StandardInput.Flush()
        $line = $process.StandardOutput.ReadLine()
        if (-not $line -or $null -eq ($line | ConvertFrom-Json).result) { throw "ping failed" }

        Write-Host "ok ${Label}: $Command $($Arguments[0]) ($($actual.Count) tools)" -ForegroundColor Green
    }
    catch {
        Fail "$Label`: $($_.Exception.Message)"
    }
    finally {
        if ($process) {
            try { $process.StandardInput.Close() } catch { }
            if (-not $process.WaitForExit(15000)) {
                try { $process.Kill() } catch { }
                Fail "$Label`: did not exit after stdin closed"
            }
            elseif ($process.ExitCode -ne 0) {
                Fail "$Label`: exited with code $($process.ExitCode)"
            }
        }
    }
}

function Check-Config {
    param(
        [string]$Label,
        [string]$ConfigPath,
        [string[]]$PathKeys
    )

    if (-not (Test-Path -LiteralPath $ConfigPath -PathType Leaf)) {
        Fail "$Label`: $ConfigPath was not written"
        return
    }

    # ConvertFrom-Json accepts a byte order mark that Node and Python reject, so look at the bytes.
    $head = @([System.IO.File]::ReadAllBytes($ConfigPath) | Select-Object -First 3)
    if ($head.Count -eq 3 -and $head[0] -eq 0xEF -and $head[1] -eq 0xBB -and $head[2] -eq 0xBF) {
        Fail "$Label`: $ConfigPath starts with a UTF-8 byte order mark, which JSON parsers reject"
        return
    }
    $entry = Get-Content -LiteralPath $ConfigPath -Raw | ConvertFrom-Json
    foreach ($key in $PathKeys) {
        $entry = $entry.$key
    }

    $launcher = $entry.command
    $serverScript = @($entry.args)[0]

    if (-not [System.IO.Path]::IsPathRooted($serverScript)) {
        Fail "$Label`: args[0] must be an absolute path, got '$serverScript'"
        return
    }
    if (-not (Test-Path -LiteralPath $serverScript -PathType Leaf)) {
        Fail "$Label`: args[0] does not exist: $serverScript"
        return
    }
    if (-not [System.IO.Path]::IsPathRooted($launcher) -or -not (Test-Path -LiteralPath $launcher -PathType Leaf)) {
        Fail "$Label`: command is not an absolute executable: '$launcher'"
        return
    }

    $environment = @{}
    if ($entry.env) {
        $entry.env.PSObject.Properties | ForEach-Object { $environment[$_.Name] = $_.Value }
    }
    Invoke-Session -Label $Label -Command $launcher -Arguments @($serverScript) -Environment $environment
}

function Invoke-Installer {
    param(
        [string]$Label,
        [string]$Installer,
        [string]$InstallDir
    )

    try {
        & $Installer -InstallDir $InstallDir | Out-Null
    }
    catch {
        Fail "$Label`: installer failed: $($_.Exception.Message)"
        return
    }

    Check-Config -Label "$Label server config" -ConfigPath (Join-Path (Join-Path $InstallDir "config") "mcp-server.json") -PathKeys @()
    Check-Config -Label "$Label client config" -ConfigPath (Join-Path (Join-Path $InstallDir "config") "mcp-client.json") -PathKeys @("servers", "cloudflare-diagnostics")
}

function Invoke-OldNodeRefusal {
    # A `node.exe` that fails the version probe must not be configured. A copy of where.exe
    # under that name stands in for Node.js 16: it exits non-zero for the probe, like an old
    # Node.js. PATH holds only that folder, so the runner's real Node.js cannot answer for it.
    param(
        [string]$Installer,
        [string]$WorkDir
    )

    $label = "install-mcp-unified.ps1 with Node.js 16"
    $fakeDir = Join-Path $WorkDir "node-16\bin"
    New-Item -ItemType Directory -Path $fakeDir -Force | Out-Null
    $fake = Join-Path $env:SystemRoot "System32\where.exe"
    if (-not (Test-Path -LiteralPath $fake -PathType Leaf)) {
        Write-Host "-- ${label}: $fake is missing, so there is no stand-in for an old Node.js"
        return
    }
    Copy-Item -LiteralPath $fake -Destination (Join-Path $fakeDir "node.exe") -Force

    $installDir = Join-Path $WorkDir "node-16\install"
    $savedPath = $env:PATH
    try {
        $env:PATH = $fakeDir
        try {
            & $Installer -InstallDir $installDir | Out-Null
        }
        catch {
            $message = $_.Exception.Message
            if ($message -notmatch "Python 3\.8\+" -or $message -notmatch "Node\.js 18\+") {
                Fail "${label}: it refused the old Node.js with a different error: '$message'"
                return
            }
            if (Test-Path -LiteralPath (Join-Path $installDir "config")) {
                Fail "${label}: it wrote config files for a runtime that cannot run"
                return
            }
            Write-Host "ok ${label}: it refused the old Node.js and printed the no-runtime error" -ForegroundColor Green
            return
        }
        Fail "${label}: the installer accepted the old Node.js"
    }
    finally {
        $env:PATH = $savedPath
        # The probe exits non-zero on purpose, and `pwsh -Command` reports the last native
        # exit code. Clear it, or a clean run fails the step after every check passes.
        $global:LASTEXITCODE = 0
    }
}

if (-not (Test-Path -LiteralPath $installersDir -PathType Container)) {
    Write-Host "FAIL: $root has no installers directory" -ForegroundColor Red
    exit 1
}
Write-Host "checking installers in $root"

$workDir = Join-Path ([System.IO.Path]::GetTempPath()) ("mcp-installer-check-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $workDir -Force | Out-Null

try {
    Invoke-Installer -Label "install-mcp-unified.ps1" -Installer (Join-Path $installersDir "install-mcp-unified.ps1") -InstallDir (Join-Path $workDir "unified")
    Invoke-Installer -Label "install-mcp-server.ps1" -Installer (Join-Path $installersDir "install-mcp-server.ps1") -InstallDir (Join-Path $workDir "server")
    if (-not $archive) {
        Invoke-OldNodeRefusal -Installer (Join-Path $installersDir "install-mcp-unified.ps1") -WorkDir $workDir
    }
}
finally {
    Remove-Item -LiteralPath $workDir -Recurse -Force -ErrorAction SilentlyContinue
}

if ($failures.Count -gt 0) {
    Write-Host "$($failures.Count) installer check(s) failed" -ForegroundColor Red
    exit 1
}

Write-Host "All PowerShell installer configs point at a launchable server" -ForegroundColor Green
