# Windows PowerShell 5.1. Fichier ASCII pour les PC sans PowerShell 7.
[CmdletBinding()]
param([string]$ModelDir, [switch]$CheckOnly)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$cache = Join-Path $PSScriptRoot 'Installateurs'
$config = Join-Path $PSScriptRoot 'install\models.txt'
$curl = "$env:SystemRoot\System32\curl.exe"
$tar = "$env:SystemRoot\System32\tar.exe"
$manifest = Get-Content -LiteralPath "$PSScriptRoot\downloads.json" -Raw | ConvertFrom-Json

function Test-Asset($File, $Entry) {
    if (!(Test-Path -LiteralPath $File -PathType Leaf)) { return $false }
    if ((Get-Item -LiteralPath $File).Length -ne $Entry.size) { return $false }
    $sha = [Security.Cryptography.SHA256]::Create()
    $stream = [IO.File]::OpenRead($File)
    try {
        $digest = [BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-', '')
        return $digest -eq $Entry.sha256
    } finally {
        $stream.Dispose()
        $sha.Dispose()
    }
}

function Save-InvalidFile($File) {
    $backup = "$File.invalide-$([Guid]::NewGuid().ToString('N'))"
    [IO.File]::Move($File, $backup)
    Write-Warning "Fichier incorrect conserve sous $backup"
}

function Get-Asset($Entry, $File) {
    Write-Host "  $($Entry.path)"
    if (Test-Asset $File $Entry) { return }
    if ($CheckOnly) { throw "Absent ou SHA-256 incorrect : $File" }
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($File))
    $part = "$File.part"
    # Un ancien fragment incorrect peut rendre la reprise inutilisable.
    for ($pass = 0; $pass -lt 2; $pass++) {
        $size = if (Test-Path -LiteralPath $part) { (Get-Item -LiteralPath $part).Length } else { 0 }
        if ($size -lt $Entry.size) {
            $code = 0
            for ($attempt = 0; $attempt -lt 4; $attempt++) {
                & $curl --proto '=https' --proto-redir '=https' -fL --progress-bar --connect-timeout 30 --speed-limit 1024 --speed-time 90 -C - -o $part $Entry.url
                $code = $LASTEXITCODE
                if ($code -eq 0 -or $code -eq 33) { break }
                if ($attempt -lt 3) { Start-Sleep -Seconds (2 * ($attempt + 1)) }
            }
            if ($code -ne 0 -and $code -ne 33) { throw "curl ($code) : reprise possible en relancant le script. $File" }
        }
        if (Test-Asset $part $Entry) {
            if (Test-Path -LiteralPath $File) { Save-InvalidFile $File }
            [IO.File]::Move($part, $File)
            return
        }
        if (Test-Path -LiteralPath $part) { Save-InvalidFile $part }
    }
    throw "Le fichier ne correspond pas au SHA-256 attendu : $File"
}

function Install-VCRuntime {
    $vc = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64' -ErrorAction SilentlyContinue
    if ($vc.Installed -eq 1 -and $vc.Minor -ge 40) { return }
    if ($CheckOnly) { throw 'Redistribuable Microsoft Visual C++ x64 requis.' }
    Write-Host 'Installation de Microsoft Visual C++ x64. Windows peut demander une confirmation.'
    $exe = Join-Path $cache 'vc_redist.x64.exe'
    & $curl --proto '=https' --proto-redir '=https' -fL --retry 3 -o $exe 'https://aka.ms/vc14/vc_redist.x64.exe'
    if ($LASTEXITCODE) { throw 'Echec du telechargement Visual C++.' }
    $signature = Get-AuthenticodeSignature -LiteralPath $exe
    if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch '(^|, )CN=Microsoft Corporation(,|$)') {
        throw 'Signature Microsoft non valide. Installation annulee.'
    }
    $proc = Start-Process -FilePath $exe -ArgumentList '/install','/passive','/norestart' -Wait -PassThru
    if ($proc.ExitCode -eq 3010) { throw 'Redemarre Windows puis relance Installer IA.cmd.' }
    if ($proc.ExitCode -ne 0) { throw "Erreur Visual C++ $($proc.ExitCode)" }
}

function Assert-DiskSpace($Entries) {
    $needed = @{}
    foreach ($dir in @($PSScriptRoot, $ModelDir)) {
        $drive = [IO.DriveInfo]::new([IO.Path]::GetPathRoot($dir))
        if (!$drive.IsReady -or $drive.DriveFormat -eq 'FAT32') { throw "Disque incompatible : $dir" }
        $needed[$drive.Name] = 0L
    }
    # Marge pour les composants extraits, puis les fichiers de travail Qwen4.
    $needed[[IO.Path]::GetPathRoot($PSScriptRoot)] += 8GB
    $needed[[IO.Path]::GetPathRoot($ModelDir)] += 9GB
    foreach ($item in $Entries) {
        $dest = $item.destination
        $bytes = 0L
        if (Test-Path -LiteralPath $dest) {
            if ((Get-Item -LiteralPath $dest).Length -eq $item.size) { continue }
        }
        if (Test-Path -LiteralPath "$dest.part") { $bytes = (Get-Item -LiteralPath "$dest.part").Length }
        if ($bytes -gt $item.size) { $bytes = 0L }
        $needed[[IO.Path]::GetPathRoot($dest)] += $item.size - $bytes
    }
    foreach ($key in $needed.Keys) {
        $drive = [IO.DriveInfo]::new($key)
        if ($drive.AvailableFreeSpace -lt $needed[$key]) {
            throw "Espace insuffisant sur $key. Prevoir $([math]::Ceiling($needed[$key] / 1GB)) Gio libres. Utilise -ModelDir pour choisir un autre disque."
        }
    }
}

function Invoke-Installation {
    if (![Environment]::Is64BitProcess -or $env:PROCESSOR_ARCHITECTURE -ne 'AMD64') { throw 'Windows x64 est requis.' }
    foreach ($cmd in @($curl, $tar, 'nvidia-smi.exe')) {
        if (!(Get-Command $cmd -ErrorAction SilentlyContinue)) { throw "$cmd introuvable. Verifie Windows et le pilote NVIDIA." }
    }
    $gpu = @(nvidia-smi.exe --query-gpu=name,driver_version,memory.total --format=csv,noheader,nounits)
    if ($LASTEXITCODE -or !$gpu.Count) { throw 'Carte NVIDIA inaccessible. Verifie le pilote.' }
    $driver = ($gpu[0] -split ',\s*')[-2]
    if ([version]$driver -lt [version]'551.61') { throw 'Mets a jour le pilote NVIDIA avant de continuer (CUDA 12.4 ou 13.5).' }
    $cuda = if ([version]$driver -ge [version]'580.0') { '13.5' } else { '12.4' }
    Write-Host "Pilote NVIDIA $driver, CUDA $cuda"
    Write-Host "Dossier des modeles : $ModelDir"
    $entries = @($manifest | Where-Object { !$_.cuda -or $_.cuda -eq $cuda })
    foreach ($entry in $entries) {
        $dir = if ($entry.folder) { $cache } else { $ModelDir }
        $entry | Add-Member -NotePropertyName destination -NotePropertyValue (Join-Path $dir $entry.path)
    }
    if (!$CheckOnly) {
        foreach ($port in 8091,8092) {
            if ([Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners().Port -contains $port) {
                throw "Port $port occupe. Arrete les serveurs IA avant de relancer."
            }
        }
        Assert-DiskSpace $entries
        [void][IO.Directory]::CreateDirectory($cache)
    }
    Write-Host '[1/4] Prerequis Windows et moteurs portables'
    Install-VCRuntime
    foreach ($entry in $entries) {
        if (!$entry.folder) { continue }
        Get-Asset $entry $entry.destination
        if (!$CheckOnly) {
            $dir = Join-Path $PSScriptRoot $entry.folder
            [void][IO.Directory]::CreateDirectory($dir)
            & $tar -xf $entry.destination -C $dir
            if ($LASTEXITCODE) { throw "Extraction impossible : $($entry.path)" }
        }
    }
    $devices = & "$PSScriptRoot\llama\llama-server.exe" --list-devices 2>&1
    if ($LASTEXITCODE -or ($devices -join ' ') -notmatch 'CUDA\d+:') { throw "CUDA indisponible : $devices" }
    & "$PSScriptRoot\Strata\python\python.exe" -I -c 'import PIL,requests,numpy,psutil'
    if ($LASTEXITCODE) { throw 'Python portable de Strata incomplet.' }
    $python = "$PSScriptRoot\Strata\python\python.exe"
    $hardware = "$PSScriptRoot\hardware.py"
    & $python -I -X utf8 $hardware
    if ($LASTEXITCODE) { throw 'Impossible de detecter la configuration.' }
    Write-Host '[2/4] Modeles et vision (environ 38 Go au premier telechargement). Verification SHA-256.'
    foreach ($entry in $entries) {
        if (!$entry.folder) { Get-Asset $entry $entry.destination }
    }
    Write-Host '[3/4] Configuration de Strata et du profil Qwen4'
    $env:STRATA_PYTHON = $null
    $env:STRATA_COMPONENTS_DIR = "$PSScriptRoot\Strata-components"
    $env:STRATA_INSTALL_DIR = "$PSScriptRoot\install"
    $env:STRATA_DATA_DIR = Join-Path $ModelDir 'Strata'
    $env:STRATA_PROFILE_DIR = "$PSScriptRoot\install\profiles"
    $env:STRATA_SETTINGS_FILE = "$PSScriptRoot\install\settings.json"
    $strata = "$PSScriptRoot\Strata\bin\strata.cmd"
    $model = Join-Path $env:STRATA_DATA_DIR 'Qwen4-Compact-Uncensored\Qwen4-35B-A3B-Compact-Uncensored.strata'
    $preset = 'Qwen4-3060-UC'
    if ($CheckOnly) {
        if (!(Test-Path -LiteralPath $config)) {
            $env:STRATA_PROFILE_DIR = $null
            $env:STRATA_SETTINGS_FILE = $null
        }
        & $python -I -X utf8 $hardware strata --preset $preset --plan
        if ($LASTEXITCODE) { throw 'Profil absent ou incomplet.' }
        Write-Host '[4/4] Verification terminee sans demarrer de serveur.'
        return
    }

    [void][IO.Directory]::CreateDirectory($env:STRATA_INSTALL_DIR)
    & $python -I -X utf8 $hardware strata --model-path $model --custom-label Qwen4-Compact-Uncensored --data-dir $env:STRATA_DATA_DIR --port 8092 --ple q4 --access local --mtp off --effort off --save-preset $preset --no-tui --yes
    if ($LASTEXITCODE) { throw 'Echec de la preparation de Qwen4. Consulter le message de Strata ci-dessus.' }
    try {
        Write-Host '[4/4] Controle du serveur local Qwen4 et arret'
        $info = Invoke-RestMethod -Uri 'http://127.0.0.1:8092/v1/models' -TimeoutSec 30
        if ($info.data[0].id -notlike '*qwen4*uncensored*') { throw 'Modele Strata inattendu.' }
    } finally {
        & $strata launch --stop --preset $preset
        if ($LASTEXITCODE) { throw 'Arret incomplet. Verifie le serveur Strata sur le port 8092.' }
    }
    [IO.File]::WriteAllText($config, $ModelDir)
    Write-Host 'Installation terminee. Ouvre Lancer IA.cmd.' -ForegroundColor Green
}

try {
    Set-Location -LiteralPath $PSScriptRoot
    if (!$ModelDir) {
        if (Test-Path -LiteralPath $config) { $ModelDir = [IO.File]::ReadAllText($config).Trim() }
        elseif (Test-Path -LiteralPath 'E:\LocalAI-Lab\models\Qwen-3060\Huihui-Qwen3.5-9B-abliterated.Q5_K_M.gguf') {
            $ModelDir = 'E:\LocalAI-Lab\models'
        } else { $ModelDir = Join-Path $PSScriptRoot 'models' }
    }
    $ModelDir = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($ModelDir)
    if ($ModelDir -notmatch '^[a-zA-Z]:\\' -or $ModelDir.TrimEnd('\') -eq $PSScriptRoot.TrimEnd('\')) {
        throw 'Choisis un dossier local de modeles distinct de la racine du depot.'
    }
    Invoke-Installation
    exit 0
} catch {
    Write-Host "Erreur ligne $($_.InvocationInfo.ScriptLineNumber) : $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
