# Build and install ROGMINAL.exe only when its previous version is closed.
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$targetExecutable = Join-Path $projectRoot 'dist\ROGMINAL.exe'

function Assert-GameClosed {
    $runningGame = Get-CimInstance Win32_Process -Filter "Name = 'ROGMINAL.exe'" |
        Where-Object { $_.ExecutablePath -eq $targetExecutable }
    if ($runningGame) {
        throw 'ROGMINAL.exe is running. Save and close the game before updating it.'
    }
}

Assert-GameClosed
$buildId = [guid]::NewGuid().ToString('N')
$stagingDirectory = Join-Path $projectRoot ('build\updates\' + $buildId)
$stagingDist = Join-Path $stagingDirectory 'dist'
$stagingWork = Join-Path $stagingDirectory 'work'

& python -m PyInstaller --noconfirm --distpath $stagingDist --workpath $stagingWork (Join-Path $projectRoot 'ROGMINAL.spec')
if ($LASTEXITCODE -ne 0) {
    throw 'Compilation failed; the installed executable was not changed.'
}

# The user may have reopened the game while compilation was in progress.
Assert-GameClosed
if (Test-Path -LiteralPath $targetExecutable) {
    $backupDirectory = Join-Path $projectRoot 'build\executable-backups'
    New-Item -ItemType Directory -Path $backupDirectory -Force | Out-Null
    Copy-Item -LiteralPath $targetExecutable -Destination (Join-Path $backupDirectory ('ROGMINAL-' + $buildId + '.exe'))
}
New-Item -ItemType Directory -Path (Split-Path -Parent $targetExecutable) -Force | Out-Null
Copy-Item -LiteralPath (Join-Path $stagingDist 'ROGMINAL.exe') -Destination $targetExecutable
Write-Output ('Updated executable: ' + $targetExecutable)
