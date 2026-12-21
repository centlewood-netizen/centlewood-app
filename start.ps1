$ErrorActionPreference = 'Stop'

$projectRoot = $PSScriptRoot
$python = Join-Path $projectRoot 'env\Scripts\python.exe'
$managePy = Join-Path $projectRoot 'manage.py'
$backendUrl = 'http://127.0.0.1:8000/healthz/'
$backendProcess = $null
$backendReady = $false

if (!(Test-Path $python)) {
    throw "Python introuvable dans l'environnement virtuel : $python"
}
if (!(Test-Path $managePy)) {
    throw "manage.py introuvable : $managePy"
}

try {
    $null = Invoke-WebRequest -Uri $backendUrl -UseBasicParsing -TimeoutSec 2
    $backendReady = $true
}
catch {
    $env:DJANGO_DEBUG = 'true'
    $backendProcess = Start-Process `
        -FilePath $python `
        -ArgumentList ('"{0}" runserver' -f $managePy) `
        -WorkingDirectory $projectRoot `
        -PassThru

    for ($attempt = 0; $attempt -lt 30; $attempt++) {
        if ($backendProcess.HasExited) {
            throw 'Le serveur Django s’est arrêté avant d’être prêt.'
        }

        try {
            $null = Invoke-WebRequest -Uri $backendUrl -UseBasicParsing -TimeoutSec 2
            $backendReady = $true
            break
        }
        catch {
            Start-Sleep -Seconds 1
        }
    }
}

if (!$backendReady) {
    if ($backendProcess -and !$backendProcess.HasExited) {
        Stop-Process -Id $backendProcess.Id
    }
    throw "Django et sa base de données ne sont pas devenus disponibles via $backendUrl"
}

& $python $managePy migrate --fake-initial --noinput
if ($LASTEXITCODE -ne 0) {
    throw 'Impossible d’appliquer les migrations Django. Consulte les erreurs de base de données ci-dessus.'
}

Start-Process `
    -FilePath 'npm.cmd' `
    -ArgumentList '--prefix frontend run dev:next' `
    -WorkingDirectory $projectRoot
