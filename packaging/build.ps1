$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
$root = (Get-Location).Path
function Check-Exit($step) {
    if ($LASTEXITCODE -ne 0) { throw "$step failed with exit code $LASTEXITCODE" }
}
python -m pip install -r requirements.lock
Check-Exit 'Dependency setup'
python -m PyInstaller --clean --noconfirm --onedir --windowed --name Rill-AI --icon packaging/rill.ico --add-data 'ui;ui' --add-data 'notices;notices' --add-data 'speech_worker.py;.' --collect-all ddgs --copy-metadata ddgs --hidden-import psutil --hidden-import pypdf app.py
Check-Exit 'Application packaging'
$portable = Join-Path $root 'dist/Rill-AI'
Copy-Item *.md $portable
Copy-Item -Recurse notices $portable
python -m pip freeze | Out-File (Join-Path $portable 'windows-resolved.lock') -Encoding ascii
$check = Start-Process -FilePath (Join-Path $portable 'Rill-AI.exe') -ArgumentList '--self-test' -Wait -PassThru
if ($check.ExitCode -ne 0) { throw "Packaged application self-test failed: $($check.ExitCode)" }
Compress-Archive -Path "$portable/*" -DestinationPath 'dist/Rill-AI-Portable.zip' -Force
git archive --format zip --output dist/Rill-AI-Source-Code.zip HEAD
Check-Exit 'Source archive'
$compiler = Get-Command ISCC.exe -ErrorAction SilentlyContinue
if ($compiler) { $iscc = $compiler.Source }
else { $iscc = Join-Path ([Environment]::GetFolderPath('ProgramFilesX86')) 'Inno Setup 6/ISCC.exe' }
if (-not (Test-Path $iscc)) { throw 'Install Inno Setup 6 from jrsoftware.org and rerun the build.' }
& $iscc packaging/Rill.iss
Check-Exit 'Installer compilation'
$tempRoot = if ($env:RUNNER_TEMP) { $env:RUNNER_TEMP } else { $env:TEMP }
$testInstall = Join-Path $tempRoot ('rill-install-' + [guid]::NewGuid())
$install = Start-Process -FilePath 'dist/Rill-AI-Setup.exe' -ArgumentList "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /TASKS= /DIR=`"$testInstall`"" -Wait -PassThru
if ($install.ExitCode -ne 0) { throw 'Silent install failed.' }
$check = Start-Process -FilePath (Join-Path $testInstall 'Rill-AI.exe') -ArgumentList '--self-test' -Wait -PassThru
if ($check.ExitCode -ne 0) { throw 'Installed self-test failed.' }
$uninstall = Start-Process -FilePath (Join-Path $testInstall 'unins000.exe') -ArgumentList '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART' -Wait -PassThru
if ($uninstall.ExitCode -ne 0 -or (Test-Path (Join-Path $testInstall 'Rill-AI.exe'))) { throw 'Uninstall verification failed.' }
Get-ChildItem 'dist/Rill-AI-*.zip','dist/Rill-AI-Setup.exe' | Get-FileHash -Algorithm SHA256 | ForEach-Object {
    $_.Hash.ToLower() + '  ' + [IO.Path]::GetFileName($_.Path)
} | Set-Content dist/SHA256SUMS.txt -Encoding ascii
