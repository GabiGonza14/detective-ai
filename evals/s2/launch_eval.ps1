# Detective AI - deferred launcher for the slice 2 exploratory smoke (S2-T15), qwen2.5:3b only.
# ASCII-only on purpose (Windows PowerShell 5.1 reads BOM-less files as ANSI).
#
# Usage:   launch_eval.ps1 [-ProbeIndex 1|2] [-Steps "id1,id2,..."] [-StartOllama] [-RecordMessages]
#          Smoke only, always with the exploratory RAM gate of 2.7 GB (authorized by the director
#          on 08/12/2026) and the 1.0 GB abort. The official run (102 turns) is NOT launched here.
#          -Steps: subset of the approved step ids of evals/s2/questions.json (never new text).
#          -RecordMessages: literal messages and replies in messages.jsonl, results folder only
#          (evals/s2/results/, ignored by git), for the director's quality and leak review.
#
# Flow: wait for Claude Desktop to close (max 5 min) -> wait 30 s -> report heavy processes
#       (never closes them) -> make sure Ollama answers over HTTP (never starts a second server
#       when one exists; optionally starts its own with -StartOllama) -> RAM pre-check (>= 2.7 GB)
#       -> run_eval.py smoke (its own checks and RAM gate, then the turns) -> verify unload over
#       HTTP (/api/ps and POST /api/generate keep_alive 0) -> .log and .status, always.
# The Ollama CLI is never invoked (on Windows it can start the desktop app). Every HTTP call
# has a timeout. It never closes applications and never changes thresholds.
#
# -StartOllama: starts `ollama serve` with OLLAMA_NUM_PARALLEL=1 set ONLY in the environment of
# that child process. It is started only if port 11434 is free and no ollama process exists.
# At the end it is stopped only through its own Process object (still running, same StartTime).
#
# To run it OUTSIDE the job object of Claude (so closing Claude does not kill it), create it
# through WMI from the Claude session (replace the placeholders):
#   Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{
#     CommandLine = 'powershell.exe -NoProfile -ExecutionPolicy Bypass -File "<repo>\evals\s2\launch_eval.ps1" -StartOllama -RecordMessages -Steps "..."';
#     CurrentDirectory = '<repo>\evals\s2' }
# Then close Claude Desktop; the launcher waits for it, runs, and leaves its window open.

param(
    [int]$ProbeIndex = 1,
    [string]$Steps = '',
    [switch]$StartOllama,
    [switch]$RecordMessages
)

$ErrorActionPreference = 'Stop'
$Model         = 'qwen2.5:3b'
$OllamaPort    = 11434
$OllamaUrl     = "http://127.0.0.1:$OllamaPort"
$MinAvailGB    = 2.7   # exploratory gate, director 08/12/2026 (official gate 3.6 GB unchanged)
$MaxWaitClaude = 300   # seconds
$Stabilize     = 30    # seconds
$BaseDir       = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoDir       = (Resolve-Path (Join-Path $BaseDir '..\..')).Path
$Py            = Join-Path $RepoDir 'backend\.venv\Scripts\python.exe'
$RunEval       = Join-Path $BaseDir 'run_eval.py'
$ResultsDir    = Join-Path $BaseDir 'results'
$Stamp         = Get-Date -Format 'yyyyMMdd-HHmmss'
$RunId         = "$Stamp-smoke"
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
$Host.UI.RawUI.WindowTitle = 'Detective AI - smoke S2 de interrogatorios (NO CERRAR)'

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

function Get-GatewayCount {
    $procs = @(Get-CimInstance Win32_Process -Filter "Name='python.exe'" -OperationTimeoutSec 10 -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -and $_.CommandLine -like '*gateway.server*' })
    return $procs.Count
}

function Show-FinalBanner {
    Show-Line ''
    Show-Line '================================================================'
    Show-Line ("  SMOKE S2 TERMINADO - ESTADO FINAL: {0}" -f $script:State)
    Show-Line '  Ya puede volver a abrir Claude Desktop y el navegador.'
    Show-Line '================================================================'
}

function Complete-Run {
    Write-Log '----------------------------------------------------------------'
    $unloaded = $null
    try { $unloaded = Confirm-Unload } catch { Write-Log ("Error al verificar la descarga: " + $_.Exception.Message) }
    Stop-OwnOllama
    $text = if ($unloaded -eq $true) { 'SI' } elseif ($unloaded -eq $false) { 'NO - revisar manualmente' } else { 'NO VERIFICABLE' }
    $gateways = -1
    try { $gateways = Get-GatewayCount } catch { Write-Log ("No se pudo contar procesos gateway: " + $_.Exception.Message) }
    Write-Log ("MODELO DESCARGADO (/api/ps): " + $text)
    Write-Log ("PROCESOS gateway.server RESTANTES: {0}" -f $gateways)
    Write-Log ("ESTADO FINAL: {0} - {1}" -f $script:State, $script:Detail)
    Write-Log ("Resultados: {0}" -f (Join-Path $ResultsDir $RunId))
    Write-Log ("Log: {0}" -f $LogFile)
    try {
        Set-Content -Path $StatusFile -Value ("{0}`n{1}`nmodelo_descargado={2}`ngateways_restantes={3}`nrun_id={4}`nfin={5}" -f $script:State, $script:Detail, $text, $gateways, $RunId, (Get-Date -Format s)) -Encoding UTF8
    } catch {
        Show-Line ("No se pudo escribir el .status: " + $_.Exception.Message)
    }
    Show-FinalBanner
}

try {
    Write-Log ("Launcher S2 iniciado. PID {0}. Smoke exploratorio. Modelo {1}. Puerta de RAM {2} GB. Aborto 1.0 GB. Run {3}." -f $PID, $Model, $MinAvailGB, $RunId)
    Write-Log ("Sonda {0}. Pasos: {1}. Registro de mensajes: {2}." -f $ProbeIndex, $(if ($Steps) { $Steps } else { 'todos' }), [bool]$RecordMessages)
    if ($ProbeIndex -ne 1 -and $ProbeIndex -ne 2) { Set-Result 'ERROR' '-ProbeIndex debe ser 1 o 2. No se hizo nada.'; Stop-Run }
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
        Write-Log 'Ollama ya estaba en ejecucion (se usa el existente; run_eval.py comprueba OLLAMA_NUM_PARALLEL).'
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

    # 5) RAM pre-check before the harness (run_eval.py applies the same gate again).
    $avail = Get-AvailableGB
    Write-Log ("RAM disponible antes de cargar: {0} GB (minimo {1} GB)" -f $avail, $MinAvailGB)
    if ($avail -lt $MinAvailGB) {
        Set-Result 'RAM INSUFICIENTE' ("Disponible {0} GB < {1} GB. No se cargo ningun modelo." -f $avail, $MinAvailGB)
        Stop-Run
    }

    # 6) The exploratory smoke (its own checks, RAM gate, 1.0 GB abort and unload).
    $evalArgs = @('smoke', '--run-id', $RunId, '--exploratory-gate', '--probe-index', [string]$ProbeIndex)
    if ($Steps) { $evalArgs += @('--steps', $Steps) }
    if ($RecordMessages) { $evalArgs += '--record-messages' }
    Write-Log ("Ejecutando run_eval.py {0} ..." -f ($evalArgs -join ' '))
    $code = Invoke-Logged $evalArgs
    switch ($code) {
        0 { Set-Result 'COMPLETADO' 'run_eval.py termino sin interrupcion. Revisar summary.md; faltan la rubrica y la confirmacion de fugas del director.' }
        2 { Set-Result 'ERROR' 'Uso incorrecto de run_eval.py (codigo 2). No se cargo ningun modelo.' }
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
