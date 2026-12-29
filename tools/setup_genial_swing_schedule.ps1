<#
.SYNOPSIS
    Configura o agendamento silencioso (pythonw.exe) do robo Swing Trade B3
    (Estrategia Campea LIVE + Estrategia Anterior PAPER) no MT5 da Genial em qualquer maquina Windows.

    Tarefas criadas:
      1) GenialSwingMT5_Scan_1720             (Seg-Sex 18:15): scan LIVE (CAX + Vol + 2 Andares + LFTB11)
      2) GenialSwingMT5_Execute_1002          (Seg-Sex 10:02): execute LIVE
      3) GenialSwingMT5_LegacyPaper_Scan_1816 (Seg-Sex 18:16): scan LEGACY PAPER (paralelo)
      4) GenialSwingMT5_LegacyPaper_Exec_1003 (Seg-Sex 10:03): execute LEGACY PAPER (paralelo)

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File tools/setup_genial_swing_schedule.ps1 -Action Status
    powershell -ExecutionPolicy Bypass -File tools/setup_genial_swing_schedule.ps1 -Action InstallLive -TerminalPath "C:\MT5\Genial\terminal64.exe"
#>
param(
    [ValidateSet("Status", "InstallPaper", "InstallLive", "Remove")]
    [string]$Action = "Status",
    [string]$TerminalPath = ""
)

$ErrorActionPreference = "Stop"
$Workspace = Split-Path -Parent $PSScriptRoot
$PythonExe = (python -c "import sys; print(sys.executable)").Trim()
$PythonW = Join-Path (Split-Path $PythonExe -Parent) "pythonw.exe"
if (-not (Test-Path $PythonW)) { $PythonW = $PythonExe }

$BotScript = Join-Path $Workspace "tools\swing_mt5_bot.py"
$StateDir = Join-Path $Workspace "state"
$LogDir = Join-Path $StateDir "logs"
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null

$AllTasks = @(
    "GenialSwingMT5_Scan_1720",
    "GenialSwingMT5_Execute_1002",
    "GenialSwingMT5_LegacyPaper_Scan_1816",
    "GenialSwingMT5_LegacyPaper_Exec_1003"
)

if ($Action -eq "Status") {
    Write-Host "=== STATUS AGENDAMENTO GENIAL MT5 SWING (WORKSPACE: $Workspace) ==="
    Write-Host ("  MT5_TERMINAL_PATH      : {0}" -f ([Environment]::GetEnvironmentVariable("MT5_TERMINAL_PATH", "User")))
    Write-Host ("  GENIAL_LIVE_AUTHORIZED : {0}" -f ([Environment]::GetEnvironmentVariable("GENIAL_LIVE_AUTHORIZED", "User")))
    foreach ($t in $AllTasks) {
        $existing = Get-ScheduledTask -TaskName $t -ErrorAction SilentlyContinue
        if ($null -eq $existing) {
            Write-Host ("  [{0}] NAO INSTALADO" -f $t)
        } else {
            Write-Host ("  [{0}] Estado: {1} | Acao: {2} {3}" -f $t, $existing.State, $existing.Actions[0].Execute, $existing.Actions[0].Arguments)
        }
    }
    exit 0
}

if ($Action -eq "Remove") {
    foreach ($t in $AllTasks) {
        Unregister-ScheduledTask -TaskName $t -Confirm:$false -ErrorAction SilentlyContinue
        Write-Host ("  [REMOVIDO] {0}" -f $t)
    }
    exit 0
}

if ($TerminalPath -ne "") {
    if (-not (Test-Path $TerminalPath)) {
        throw "Terminal MT5 nao encontrado em: $TerminalPath"
    }
    [Environment]::SetEnvironmentVariable("MT5_TERMINAL_PATH", $TerminalPath, "User")
    Write-Host "[OK] MT5_TERMINAL_PATH configurado para: $TerminalPath"
}

# Restaura snapshot inicial de migracao se state/ ainda estiver vazio nesta maquina
$SeedDir = Join-Path $Workspace "config\migracao_estado"
if (Test-Path $SeedDir) {
    foreach ($f in @("placar_inicio.json", "placar_historico.jsonl", "swing_mt5_risk_state.json", "swing_mt5_legacy_paper.json")) {
        $src = Join-Path $SeedDir $f
        $dst = Join-Path $StateDir $f
        if ((Test-Path $src) -and (-not (Test-Path $dst))) {
            Copy-Item $src $dst
            Write-Host "[OK] Estado restaurado para migracao: state\$f"
        }
    }
}

$LiveFlag = if ($Action -eq "InstallLive") { " --live" } else { "" }
if ($Action -eq "InstallLive") {
    [Environment]::SetEnvironmentVariable("GENIAL_LIVE_AUTHORIZED", "1", "User")
}

$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -DontStopIfGoingOnBatteries -AllowStartIfOnBatteries

$Specs = @(
    @{ Name = "GenialSwingMT5_Scan_1720";             At = "18:15"; Args = "`"$BotScript`" scan$LiveFlag" },
    @{ Name = "GenialSwingMT5_Execute_1002";          At = "10:02"; Args = "`"$BotScript`" execute$LiveFlag" },
    @{ Name = "GenialSwingMT5_LegacyPaper_Scan_1816"; At = "18:16"; Args = "`"$BotScript`" scan --strategy legacy" },
    @{ Name = "GenialSwingMT5_LegacyPaper_Exec_1003"; At = "10:03"; Args = "`"$BotScript`" execute --strategy legacy" }
)

foreach ($s in $Specs) {
    $act = New-ScheduledTaskAction -Execute $PythonW -Argument $s.Args -WorkingDirectory $Workspace
    $trg = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At $s.At
    Register-ScheduledTask -TaskName $s.Name -Action $act -Trigger $trg -Settings $Settings -Force | Out-Null
    Write-Host ("[OK] Agendado {0} ({1} Seg-Sex): {2}" -f $s.Name, $s.At, $s.Args)
}

$ModeLabel = if ($Action -eq "InstallLive") { "LIVE (GENIAL_LIVE_AUTHORIZED=1)" } else { "PAPER (seguro)" }
Write-Host "`n[CONCLUIDO] Robo Champion em modo $ModeLabel + Legacy em PAPER paralelo."
