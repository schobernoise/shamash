param(
    [string]$Core = "$PSScriptRoot\..\..\shamash-core",
    [string]$Orogen = "$PSScriptRoot\..\..\shamash-orogen",
    [string]$NatureDynamics = "$PSScriptRoot\..\..\..\naturedynamics"
)
$ErrorActionPreference = "Stop"

function Invoke-Checked([string]$Program, [string[]]$Arguments) {
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Program failed with exit code $LASTEXITCODE" }
}

$Repo = (Resolve-Path "$PSScriptRoot\..").Path
$Venv = "$Repo\build\venv"
if (Test-Path $Venv) { Remove-Item -Recurse -Force $Venv }

Invoke-Checked uv @("venv", "-q", "--managed-python", "--python", "3.14", $Venv)
Invoke-Checked uv @("pip", "install", "-q", "--python", "$Venv\Scripts\python.exe",
    $NatureDynamics, $Orogen, $Core, "$Repo[build]")
Invoke-Checked "$Venv\Scripts\pyinstaller.exe" @("--noconfirm", "--log-level", "WARN",
    "--distpath", "$Repo\dist", "--workpath", "$Repo\build\work", "$Repo\packaging\shamash.spec")
$Licences = "$Repo\dist\licenses"
if (Test-Path $Licences) { Remove-Item -Recurse -Force $Licences }
New-Item -ItemType Directory $Licences | Out-Null
Copy-Item "$Repo\LICENSE", "$Repo\THIRD_PARTY.md" "$Repo\dist"
Copy-Item "$Repo\licenses\*.txt" $Licences
Invoke-Checked "$Venv\Scripts\python.exe" @("$Repo\packaging\collect_licences.py", "$Licences\python")
Get-Item "$Repo\dist\shamash.exe", "$Repo\dist\shamash-gui.exe"
