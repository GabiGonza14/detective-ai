# Detective AI - deferred launcher for the slice 1 evaluation (T15-T16), qwen2.5:3b only.
# ASCII-only on purpose (Windows PowerShell 5.1 reads BOM-less files as ANSI).
#
# Usage:   launch_eval.ps1 -Mode smoke|cut|run [-ProbeIndex N] [-StartOllama] [-AllowNumParallel]
#          -ProbeIndex selects a probe seed p01..p04 (smoke default 1, cut default 2); it is
#          ignored in run mode, which uses the 10 official seeds.
#          -AllowNumParallel passes --allow-num-parallel (OLLAMA_NUM_PARALLEL != 1 is accepted).
#          -ExploratoryGate (smoke or cut only; run ends in ERROR doing nothing) lowers the
#          RAM gate from 3.6 to 2.7 GB and passes --exploratory-gate to check and the mode.
#          With it, -ProbeIndex must be 0 or 1 in smoke, and 0 or 2 in cut.
#
# Flow: wait for Claude Desktop to close (max 5 min) -> wait 30 s -> report heavy processes
#       (never closes them) -> make sure Ollama answers over HTTP (never starts a second server
#       when one exists; optionally starts its own with -StartOllama) -> run_eval.py check ->
#       RAM gate (>= 3.6 GB) -> run_eval.py <mode> -> verify unload over HTTP (/api/ps and
#       POST /api/generate keep_alive 0) -> .log and .status, always, even on Ctrl+C.
# The Ollama CLI is never invoked (on Windows it can start the desktop app). Every HTTP call
# has a timeout. It never closes applications and never changes thresholds.
#
# -StartOllama (authorized by the director): starts `ollama serve` with OLLAMA_NUM_PARALLEL=1
# set ONLY in the environment of that child process (never a global, user or machine variable).
# It is started only if port 11434 is free and no ollama process exists. At the end it is
# stopped only through its own Process object (still running, same StartTime).
#
# To run it OUTSIDE the job object of Claude (so closing Claude does not kill it), create it
# through WMI from the Claude session (replace the placeholders):
#   Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{
#     CommandLine = 'powershell.exe -NoProfile -ExecutionPolicy Bypass -File "<repo>\evals\s1\launch_eval.ps1" -Mode run';
#     CurrentDirectory = '<repo>\evals\s1' }
# Then close Claude Desktop; the launcher waits for it, runs, and leaves its window open.

param(
    [ValidateSet('smoke', 'cut', 'run')]
    [string]$Mode = 'smoke',
    [int]$ProbeIndex = 0,
    [switch]$StartOllama,
    [switch]$AllowNumParallel,
    [switch]$ExploratoryGate
)

$ErrorActionPreference = 'Stop'
$Model         = 'qwen2.5:3b'
$OllamaPort    = 11434
$OllamaUrl     = "http://127.0.0.1:$OllamaPort"
$MinAvailGB    = 3.6
if ($ExploratoryGate) { $MinAvailGB = 2.7 }   # exceptional gate, smoke (06/12/2026) and cut (07/12/2026), director
$MaxWaitClaude = 300   # seconds
$Stabilize     = 30    # seconds
$BaseDir       = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoDir       = (Resolve-Path (Join-Path $BaseDir '..\..')).Path
$Py            = Join-Path $RepoDir 'backend\.venv\Scripts\python.exe'
$RunEval       = Join-Path $BaseDir 'run_eval.py'
$ResultsDir    = Join-Path $BaseDir 'results'
$Stamp         = Get-Date -Format 'yyyyMMdd-HHmmss'
$RunId         = "$Stamp-$Mode"
$LogFile       = Join-Path $ResultsDir ("launcher_{0}.log" -f $Stamp)
$StatusFile    = Join-Path $ResultsDir ("launcher_{0}.status" -f $Stamp)
$script:OllamaProc      = $null   # set only when this launcher starts Ollama
$script:OllamaStartTime = $null
$script:State  = 'INTERRUMPIDO'
$script:Detail = 'Interrupcion antes de terminar (Ctrl+C o cierre de la ventana).'

New-Item -ItemType Directory -Force -Path $ResultsDir | Out-Null
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONIOENCODING = 'utf-8'
$env:PYTHONUNBUFFERED = '1'
$Host.UI.RawUI.WindowTitle = "Detective AI - evaluacion S1 ($Mode) (NO CERRAR)"

function Show-Line([string]$Text) {
    Write-Host $Text
}

function Write-Log([string]$Message) {
    $line = '{0}  {1}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $Message
    Show-Line $line
    Add-Content -Path $LogFile -Value $line -Encoding UTF8
}

function Set-Result([string]$State, [string]$Detail) {
    $script:State = $State
    $script:Detail = $Detail
}

function Stop-Run {
    # Leaves the main block; the finally block still writes the status and stops our Ollama.
    throw 'LAUNCHER_STOP'
}

function Get-AvailableGB {
    $out = & $Py -I -X utf8 -c "import psutil; print(round(psutil.virtual_memory().available/2**30, 3))"
    return [double]::Parse(($out | Select-Object -Last 1).Trim(), [Globalization.CultureInfo]::InvariantCulture)
}

function Invoke-Logged([string[]]$PyArgs) {
    # Runs run_eval.py with the given args, streaming every line to console and log.
    $prev = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    & $Py -I -X utf8 -u $RunEval @PyArgs 2>&1 | ForEach-Object { Write-Log ("  | " + $_.ToString()) }
    $code = $LASTEXITCODE
    $ErrorActionPreference = $prev
    return $code
}

# ---- Ollama over HTTP only, every call bounded ----------------------------------------------
function Test-OllamaUp {
    try {
        $null = Invoke-RestMethod -Uri "$OllamaUrl/api/version" -TimeoutSec 5
        return $true
    } catch {
        return $false
    }
}

function Get-OllamaPs {
    # Returns the list of loaded models, or $null when the server does not answer.
    try {
        $r = Invoke-RestMethod -Uri "$OllamaUrl/api/ps" -TimeoutSec 5
        return , @($r.models | Where-Object { $_ })
    } catch {
        return $null
    }
}

function Invoke-OllamaUnload {
    $body = @{ model = $Model; keep_alive = 0; stream = $false } | ConvertTo-Json -Compress
    $null = Invoke-RestMethod -Method Post -Uri "$OllamaUrl/api/generate" -Body $body -ContentType 'application/json' -TimeoutSec 30
}

function Get-PortOwner {
    $c = @(Get-NetTCPConnection -LocalPort $OllamaPort -State Listen -ErrorAction SilentlyContinue)
    if ($c.Count -gt 0) { return [int]$c[0].OwningProcess }
    return 0
}

function Get-ChildPids([int]$ParentId) {
    $found = @()
    $kids = @(Get-CimInstance Win32_Process -Filter "ParentProcessId=$ParentId" -OperationTimeoutSec 10 -ErrorAction SilentlyContinue)
    foreach ($k in $kids) {
        $found += [int]$k.ProcessId
        $found += Get-ChildPids ([int]$k.ProcessId)
    }
    return $found
}

function Start-OwnOllama {
    # OLLAMA_NUM_PARALLEL=1 only in the environment of this child process.
    $exe = (Get-Command ollama -ErrorAction Stop).Source
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $exe
    $psi.Arguments = 'serve'
    $psi.UseShellExecute = $false
    $psi.CreateNoWindow = $true
    $psi.EnvironmentVariables['OLLAMA_NUM_PARALLEL'] = '1'
    $proc = [System.Diagnostics.Process]::Start($psi)
    $script:OllamaStartTime = $proc.StartTime
    Write-Log ("Ollama propio iniciado. PID {0}. OLLAMA_NUM_PARALLEL=1 solo en ese proceso." -f $proc.Id)
    return $proc
}

function Stop-OwnOllama {
    # Only through the own Process object: still running and same StartTime (no loose PIDs).
    $p = $script:OllamaProc
    if ($null -eq $p) { return }
    try {
        $p.Refresh()
        if ($p.HasExited) {
            Write-Log 'El Ollama propio ya habia terminado; no se detiene nada.'
            return
        }
        if ($p.StartTime -ne $script:OllamaStartTime) {
            Write-Log 'AVISO: el PID ya no corresponde al Ollama propio (StartTime distinto); no se detiene nada.'
            return
        }
        foreach ($childId in (Get-ChildPids $p.Id)) {
            Stop-Process -Id $childId -Force -ErrorAction SilentlyContinue
        }
        $p.Kill()
        Write-Log 'Ollama propio detenido.'
    } catch {
        Write-Log ("No se pudo detener el Ollama propio: " + $_.Exception.Message)
    }
}

function Confirm-Unload {
    # $true = unloaded, $false = still loaded, $null = server does not answer (not verifiable).
    $models = Get-OllamaPs
    if ($null -eq $models) {
        Write-Log 'El servidor Ollama no responde: no se puede verificar la descarga (no se invoca el CLI).'
        return $null
    }
    $names = @($models | ForEach-Object { $_.name })
    Write-Log ("/api/ps: {0}" -f $(if ($names.Count -eq 0) { 'vacio' } else { $names -join ', ' }))
    if (-not ($names -contains $Model)) { return $true }
    Write-Log "El modelo sigue cargado: POST /api/generate con keep_alive 0"
    try { Invoke-OllamaUnload } catch { Write-Log ("Fallo la descarga por HTTP: " + $_.Exception.Message) }
    for ($i = 0; $i -lt 30; $i++) {
        Start-Sleep -Seconds 1
        $models = Get-OllamaPs
        if ($null -eq $models) { return $null }
        if (-not (@($models | ForEach-Object { $_.name }) -contains $Model)) { return $true }
    }
    return $false
}

function Show-FinalBanner {
    Show-Line ''
    Show-Line '================================================================'
    Show-Line ("  EVALUACION TERMINADA ({0}) - ESTADO FINAL: {1}" -f $Mode, $script:State)
    Show-Line '  Ya puede volver a abrir Claude Desktop.'
    Show-Line '================================================================'
}

function Complete-Run {
    Write-Log '----------------------------------------------------------------'
    $unloaded = $null
    try { $unloaded = Confirm-Unload } catch { Write-Log ("Error al verificar la descarga: " + $_.Exception.Message) }
    Stop-OwnOllama
    $text = if ($unloaded -eq $true) { 'SI' } elseif ($unloaded -eq $false) { 'NO - revisar manualmente' } else { 'NO VERIFICABLE' }
    Write-Log ("MODELO DESCARGADO (/api/ps): " + $text)
    Write-Log ("ESTADO FINAL: {0} - {1}" -f $script:State, $script:Detail)
    Write-Log ("Resultados: {0}" -f (Join-Path $ResultsDir $RunId))
    Write-Log ("Log: {0}" -f $LogFile)
    try {
        Set-Content -Path $StatusFile -Value ("{0}`n{1}`nmodelo_descargado={2}`nrun_id={3}`nfin={4}" -f $script:State, $script:Detail, $text, $RunId, (Get-Date -Format s)) -Encoding UTF8
    } catch {
        Show-Line ("No se pudo escribir el .status: " + $_.Exception.Message)
    }
    Show-FinalBanner
}

try {
    Write-Log ("Launcher iniciado. PID {0}. Modo {1}. Modelo {2}. Puerta de RAM {3} GB. Run {4}." -f $PID, $Mode, $Model, $MinAvailGB, $RunId)
    if ($ExploratoryGate -and $Mode -notin @('smoke', 'cut')) {
        Set-Result 'ERROR' '-ExploratoryGate solo es valido con -Mode smoke o cut. No se hizo nada.'
        Stop-Run
    }
    if ($ExploratoryGate -and $AllowNumParallel) {
        Set-Result 'ERROR' '-ExploratoryGate no se combina con -AllowNumParallel. No se hizo nada.'
        Stop-Run
    }
    if ($ExploratoryGate -and $Mode -eq 'smoke' -and $ProbeIndex -ne 0 -and $ProbeIndex -ne 1) {
        Set-Result 'ERROR' '-ExploratoryGate en smoke solo admite -ProbeIndex 0 o 1. No se hizo nada.'
        Stop-Run
    }
    if ($ExploratoryGate -and $Mode -eq 'cut' -and $ProbeIndex -ne 0 -and $ProbeIndex -ne 2) {
        Set-Result 'ERROR' '-ExploratoryGate en cut solo admite -ProbeIndex 0 o 2. No se hizo nada.'
        Stop-Run
    }
    if ($ExploratoryGate) {
        Write-Log ("{0} EXPLORATORIO: puerta excepcional de 2.7 GB (autorizada por el director). No es la evaluacion oficial NFR-6." -f $Mode.ToUpper())
    }
    if (-not (Test-Path $Py)) { Set-Result 'ERROR' "No se encuentra Python del backend en $Py"; Stop-Run }
    Set-Location $BaseDir

    # 1) Wait for Claude Desktop (all 'claude' processes) to close, max 5 min.
    Write-Log 'Esperando a que cierre Claude Desktop (todos los procesos claude), maximo 5 minutos...'
    $deadline = (Get-Date).AddSeconds($MaxWaitClaude)
    $lastReport = Get-Date
    while ($true) {
        $procs = @(Get-Process -Name 'claude' -ErrorAction SilentlyContinue)
        if ($procs.Count -eq 0) { break }
        if ((Get-Date) -gt $deadline) {
            Set-Result 'INTERRUMPIDO' ("Claude Desktop no se cerro en {0} s ({1} procesos claude activos). No se cargo ningun modelo." -f $MaxWaitClaude, $procs.Count)
            Stop-Run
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

    # 3) Report (never close) other heavy processes.
    foreach ($name in @('brave', 'msedge', 'chrome', 'firefox', 'ms-teams', 'Teams', 'OUTLOOK', 'Code')) {
        $p = @(Get-Process -Name $name -ErrorAction SilentlyContinue)
        if ($p.Count -gt 0) {
            $mb = [int](($p | Measure-Object -Property WorkingSet64 -Sum).Sum / 1MB)
            Write-Log ("  AVISO: {0}: {1} procesos, {2} MB en uso. No se cierran; cierrelos manualmente si la RAM no alcanza." -f $name, $p.Count, $mb)
        }
    }

    # 4) Ollama must answer over HTTP. Never start a second server when one exists.
    if (Test-OllamaUp) {
        Write-Log 'Ollama ya estaba en ejecucion (se usa el existente; run_eval.py check informa OLLAMA_NUM_PARALLEL).'
    } else {
        $owner = Get-PortOwner
        $existing = @(Get-Process -Name 'ollama*' -ErrorAction SilentlyContinue)
        if ($owner -ne 0 -or $existing.Count -gt 0) {
            Write-Log ("AVISO: hay un Ollama existente (puerto {0} PID {1}; {2} procesos ollama) que aun no responde. No se arranca otro; espero hasta 30 s." -f $OllamaPort, $owner, $existing.Count)
            $up = $false
            for ($i = 0; $i -lt 30; $i++) {
                Start-Sleep -Seconds 1
                if (Test-OllamaUp) { $up = $true; break }
            }
            if (-not $up) { Set-Result 'ERROR' 'El Ollama existente no responde por HTTP tras 30 s. No se arranco otro.'; Stop-Run }
        } elseif ($StartOllama) {
            $script:OllamaProc = Start-OwnOllama
            $up = $false
            for ($i = 0; $i -lt 30; $i++) {
                Start-Sleep -Seconds 1
                $script:OllamaProc.Refresh()
                if ($script:OllamaProc.HasExited) { break }
                if (Test-OllamaUp) { $up = $true; break }
            }
            if ($script:OllamaProc.HasExited) { Set-Result 'ERROR' 'El ollama serve propio termino (puerto ocupado o fallo de arranque).'; Stop-Run }
            if (-not $up) { Set-Result 'ERROR' 'Ollama no respondio tras 30 s desde su inicio.'; Stop-Run }
            $portOwner = Get-PortOwner
            $family = @($script:OllamaProc.Id) + @(Get-ChildPids $script:OllamaProc.Id)
            if ($family -notcontains $portOwner) { Set-Result 'ERROR' 'El dueno del puerto 11434 no es el ollama serve propio ni un hijo suyo.'; Stop-Run }
        } else {
            Set-Result 'ERROR' 'Ollama no esta en ejecucion. Inicielo o use -StartOllama.'
            Stop-Run
        }
    }

    $extra = @()
    if ($AllowNumParallel) { $extra += '--allow-num-parallel' }
    if ($ExploratoryGate) { $extra += '--exploratory-gate' }

    # 5) Environment check (no model is loaded).
    Write-Log 'Ejecutando run_eval.py check (no carga modelos)...'
    $checkCode = Invoke-Logged (@('check') + $extra)
    if ($checkCode -ne 0) { Set-Result 'ERROR' "run_eval.py check termino con codigo $checkCode. No se cargo ningun modelo."; Stop-Run }

    # 6) RAM gate before loading.
    $avail = Get-AvailableGB
    Write-Log ("RAM disponible antes de cargar: {0} GB (minimo {1} GB)" -f $avail, $MinAvailGB)
    if ($avail -lt $MinAvailGB) {
        Set-Result 'RAM INSUFICIENTE' ("Disponible {0} GB < {1} GB. No se cargo ningun modelo." -f $avail, $MinAvailGB)
        Stop-Run
    }

    # 7) The evaluation itself.
    $evalArgs = @($Mode, '--run-id', $RunId) + $extra
    if ($Mode -ne 'run') {
        $probe = $ProbeIndex
        if ($probe -le 0) { $probe = $(if ($Mode -eq 'cut') { 2 } else { 1 }) }
        $evalArgs += @('--probe-index', [string]$probe)
    }
    Write-Log ("Ejecutando run_eval.py {0} ..." -f ($evalArgs -join ' '))
    $code = Invoke-Logged $evalArgs
    switch ($code) {
        0 { Set-Result 'COMPLETADO' 'run_eval.py termino sin interrupcion. Revisar summary.md; faltan la rubrica y la confirmacion de filtraciones del director.' }
        3 { Set-Result 'RAM INSUFICIENTE' 'La puerta de RAM de run_eval.py no se cumplio. No se llamo a Ollama.' }
        4 { Set-Result 'INTERRUMPIDO' 'Aborto controlado por RAM disponible < 1,0 GB. Resultados parciales conservados.' }
        5 { Set-Result 'INTERRUMPIDO' 'run_eval.py fue interrumpido (codigo 5). Resultados parciales conservados.' }
        default { Set-Result 'ERROR' "run_eval.py termino con codigo $code. Ver el log y status.json del run." }
    }
} catch {
    if ($_.Exception.Message -ne 'LAUNCHER_STOP') {
        Write-Log ("Excepcion en el launcher: " + $_.Exception.Message)
        Set-Result 'ERROR' ("Excepcion: " + $_.Exception.Message)
    }
} finally {
    Complete-Run
}
Read-Host 'Pulse Enter para cerrar esta ventana'
exit 0
