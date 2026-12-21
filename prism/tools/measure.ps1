# Measure Prism processes: CPU (in cores) and memory over N seconds.
# Usage: powershell -NoProfile -File tools/measure.ps1 [-Seconds 30]
param([int]$Seconds = 30)
$names = 'pythonw', 'python', 'QtWebEngineProcess'
# Select-Object copies the values now (Process.CPU is otherwise read live when accessed)
function snap { Get-Process $names -ErrorAction SilentlyContinue | Where-Object {
    $_.ProcessName -eq 'QtWebEngineProcess' -or $_.Path -like '*lol-tools*' -or $_.Path -like '*cpython-3.12*' } |
    Select-Object Id, ProcessName, CPU, WorkingSet64, PriorityClass }
$a = snap
Start-Sleep $Seconds
$b = snap
$tot = 0; $mem = 0
foreach ($p in $a) {
    $q = $b | Where-Object { $_.Id -eq $p.Id }
    if (-not $q) { continue }
    $cores = ($q.CPU - $p.CPU) / $Seconds
    $tot += $cores; $mem += $q.WorkingSet64
    '{0,6} {1,-20} {2,-12} cores={3,6:N3}  mem={4,5} MB' -f $p.Id, $p.ProcessName, $q.PriorityClass, $cores, [int]($q.WorkingSet64 / 1MB)
}
'TOTAL: {0:N3} cores, {1} MB' -f $tot, [int]($mem / 1MB)
