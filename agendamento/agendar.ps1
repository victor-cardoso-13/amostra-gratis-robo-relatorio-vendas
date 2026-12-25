# Cria a tarefa diária no Agendador do Windows. Rode uma vez, no PowerShell, na pasta do projeto.
#   .\agendamento\agendar.ps1 -Hora 06:30
param([string]$Hora = "06:30")
$pasta  = Split-Path $PSScriptRoot -Parent
$python = Join-Path $pasta ".venv\Scripts\python.exe"
$acao    = New-ScheduledTaskAction -Execute $python -Argument "-m robo.robo" -WorkingDirectory $pasta
$gatilho = New-ScheduledTaskTrigger -Daily -At $Hora
# StartWhenAvailable: se o computador estava desligado na hora marcada, roda assim que ligar.
$opcoes  = New-ScheduledTaskSettingsSet -StartWhenAvailable -WakeToRun -ExecutionTimeLimit (New-TimeSpan -Minutes 30)
Register-ScheduledTask -TaskName "Robo relatorio de vendas" -Action $acao -Trigger $gatilho -Settings $opcoes -Force
