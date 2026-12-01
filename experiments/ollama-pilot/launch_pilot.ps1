# Detective AI - deferred launcher for the Ollama pilot (qwen2.5:3b only).
# ASCII-only on purpose (Windows PowerShell 5.1 reads BOM-less files as ANSI).
#
# Flow: wait for Claude Desktop to close (max 5 min) -> wait 30 s ->
#       pilot.py --check -> RAM gate (>= 3.6 GB) -> pilot.py --model qwen2.5:3b
#       -> verify unload with `ollama ps` -> final state.
# It never closes applications, never changes thresholds, never runs qwen3:4b.

$ErrorActionPreference = 'Stop'
$Model         = 'qwen2.5:3b'
$MinAvailGB    = 3.6
$MaxWaitClaude = 300   # seconds
$Stabilize     = 30    # seconds
$BaseDir       = Split-Path -Parent $MyInvocation.MyCommand.Path
$RunsDir       = Join-Path $BaseDir 'runs'
$Py            = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python313\python.exe'
$Stamp         = Get-Date -Format 'yyyyMMdd-HHmmss'
$LogFile       = Join-Path $RunsDir ("launcher_{0}.log" -f $Stamp)
$StatusFile    = Join-Path $RunsDir ("launcher_{0}.status" -f $Stamp)

New-Item -ItemType Directory -Force -Path $RunsDir | Out-Null
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONIOENCODING = 'utf-8'
$env:PYTHONUNBUFFERED = '1'
$Host.UI.RawUI.WindowTitle = 'Detective AI - piloto Ollama (NO CERRAR)'

function Write-Log([string]$Message) {
    $line = '{0}  {1}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $Message
    Write-Host $line
    Add-Content -Path $LogFile -Value $line -Encoding UTF8
}

function Get-AvailableGB {
    $out = & $Py -I -c "import psutil; print(round(psutil.virtual_memory().available/2**30, 3))"
    return [double]::Parse(($out | Select-Object -Last 1).Trim(), [Globalization.CultureInfo]::InvariantCulture)
}

function Invoke-Logged([string[]]$PyArgs) {
    # Runs python with the given args, streaming every line to console and log.
    $prev = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    & $Py -I -u @PyArgs 2>&1 | ForEach-Object { Write-Log ("  | " + $_.ToString()) }
    $code = $LASTEXITCODE
    $ErrorActionPreference = $prev
    return $code
}

function Test-ModelLoaded {
    $ps = (& ollama ps 2>&1 | Out-String)
    return @{ Loaded = ($ps -match [regex]::Escape($Model)); Text = $ps.Trim() }
}

function Finish([string]$State, [string]$Detail) {
    Write-Log '----------------------------------------------------------------'
    try {
        $chk = Test-ModelLoaded
        Write-Log ("ollama ps:`n" + $chk.Text)
        if ($chk.Loaded) {
            Write-Log "El modelo sigue cargado: ejecutando 'ollama stop $Model'"
            & ollama stop $Model 2>&1 | ForEach-Object { Write-Log ("  | " + $_) }
            Start-Sleep -Seconds 5
            $chk = Test-ModelLoaded
            Write-Log ("ollama ps (tras stop):`n" + $chk.Text)
        }
        $unloaded = -not $chk.Loaded
    } catch {
        $unloaded = $false
        Write-Log ("No se pudo consultar ollama ps: " + $_.Exception.Message)
    }
    Write-Log ("MODELO DESCARGADO (ollama ps): " + $(if ($unloaded) { 'SI' } else { 'NO - revisar manualmente' }))
    Write-Log ("ESTADO FINAL: {0} - {1}" -f $State, $Detail)
    Write-Log ("Log: {0}" -f $LogFile)
    Set-Content -Path $StatusFile -Value ("{0}`n{1}`nmodelo_descargado={2}`nfin={3}" -f $State, $Detail, $unloaded, (Get-Date -Format s)) -Encoding UTF8
    Write-Host ''
    Write-Host '================================================================'
    Write-Host ("  PILOTO TERMINADO - ESTADO FINAL: {0}" -f $State)
    Write-Host '  Ya puede volver a abrir Claude Desktop.'
    Write-Host '================================================================'
    Read-Host 'Pulse Enter para cerrar esta ventana'
    exit 0
}

try {
    Write-Log ("Launcher iniciado. PID {0}. Modelo {1}. Puerta de RAM {2} GB. Contexto 4096 (fijo en pilot.py)." -f $PID, $Model, $MinAvailGB)
    if (-not (Test-Path $Py)) { Finish 'ERROR' "No se encuentra Python en $Py" }
    Set-Location $BaseDir

    # 1) Wait for Claude Desktop (all 'claude' processes) to close, max 5 min.
    Write-Log 'Esperando a que cierre Claude Desktop (todos los procesos claude), maximo 5 minutos...'
    $deadline = (Get-Date).AddSeconds($MaxWaitClaude)
    $lastReport = Get-Date
    while ($true) {
        $procs = @(Get-Process -Name 'claude' -ErrorAction SilentlyContinue)
        if ($procs.Count -eq 0) { break }
        if ((Get-Date) -gt $deadline) {
            Finish 'INTERRUMPIDO' ("Claude Desktop no se cerro en {0} s ({1} procesos claude activos). No se cargo ningun modelo." -f $MaxWaitClaude, $procs.Count)
        }
        if (((Get-Date) - $lastReport).TotalSeconds -ge 15) {
            $left = [int]($deadline - (Get-Date)).TotalSeconds
            Write-Log ("  {0} procesos claude activos; quedan {1} s de espera" -f $procs.Count, $left)
            $lastReport = Get-Date
        }
        Start-Sleep -Seconds 2
    }
    Write-Log 'Claude Desktop cerrado: no quedan procesos claude.'

    # 2) Stabilize memory.
    Write-Log ("Esperando {0} s para estabilizar la memoria..." -f $Stabilize)
    Start-Sleep -Seconds $Stabilize

    # 3) Environment check (no model is loaded).
    Write-Log 'Ejecutando pilot.py --check (no carga modelos)...'
    $checkCode = Invoke-Logged @('pilot.py', '--check')
    if ($checkCode -ne 0) { Finish 'ERROR' "pilot.py --check termino con codigo $checkCode (Ollama no responde o hay modelos cargados). No se cargo ningun modelo." }

    # 4) RAM gate before loading.
    $avail = Get-AvailableGB
    Write-Log ("RAM disponible antes de cargar: {0} GB (minimo {1} GB)" -f $avail, $MinAvailGB)
    if ($avail -lt $MinAvailGB) {
        Finish 'RAM INSUFICIENTE' ("Disponible {0} GB < {1} GB. No se cargo ningun modelo." -f $avail, $MinAvailGB)
    }

    # 5) Pilot.
    Write-Log "Ejecutando pilot.py --model $Model ..."
    $pilotCode = Invoke-Logged @('pilot.py', '--model', $Model)
    $logText = Get-Content -Path $LogFile -Raw -Encoding UTF8
    switch ($pilotCode) {
        0 { Finish 'COMPLETADO' 'pilot.py termino sin interrupcion. Revisar summary.md y review.md.' }
        1 { Finish 'INTERRUMPIDO' 'pilot.py registro una interrupcion (ver pilot.log y summary.md). Resultados parciales conservados.' }
        2 {
            if ($logText -match 'Memoria insuficiente') { Finish 'RAM INSUFICIENTE' 'La puerta de memoria de pilot.py no se cumplio. No se cargo el modelo.' }
            else { Finish 'ERROR' 'pilot.py no pudo iniciar (codigo 2). Ver pilot.log.' }
        }
        default { Finish 'ERROR' "pilot.py termino con codigo $pilotCode." }
    }
} catch {
    Write-Log ("Excepcion en el launcher: " + $_.Exception.Message)
    Finish 'ERROR' ("Excepcion: " + $_.Exception.Message)
}
