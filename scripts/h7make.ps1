# Run an editor commandlet (default: make) with the patched editor and summarize the log.
# -H7NOEDITOR is the hidden switch that lets the Heroes VII editor run commandlets.
# Kills the editor if its log does not grow for $Stall seconds; if cdb (Windows SDK debugger) is installed it first
# reports which class the compiler was stuck in.
param([Parameter(Mandatory)][string]$Exe, [Parameter(Mandatory)][string]$LogDir, [string]$Cmd = 'make', [string]$Extra = '', [int]$Stall = 300)
$log = Join-Path $LogDir "h7$Cmd.log"
Remove-Item $log -EA SilentlyContinue
$a = @($Cmd, '-H7NOEDITOR', '-unattended', '-nopause', '-forcelogflush', "-log=h7$Cmd.log") + ($Extra -split ' ' | Where-Object { $_ })
$p = Start-Process $Exe -ArgumentList $a -PassThru -WorkingDirectory (Split-Path $Exe)
$last = 0; $since = [Diagnostics.Stopwatch]::StartNew()
while (-not $p.HasExited) {
    Start-Sleep 3
    $n = (Get-Item $log -EA SilentlyContinue).Length
    if ($n -ne $last) { $last = $n; $since.Restart() }
    elseif ($since.Elapsed.TotalSeconds -gt $Stall) {
        $cdb = 'C:\Program Files (x86)\Windows Kits\10\Debuggers\x64\cdb.exe'
        if (Test-Path $cdb) {
            $r = & $cdb -pv -p $p.Id -c '~0s; dpu @rsp L4000; qd' 2>&1
            'HUNG in: ' + (($r | Select-String '"(class|interface) (\w+)' | ForEach-Object { $_.Matches[0].Groups[2].Value } | Select-Object -Unique) -join ', ')
        } else { 'HUNG (no log output for {0} s)' -f $Stall }
        $p | Stop-Process -Force; break
    }
}
$o = Get-Content $log -EA SilentlyContinue
"exit=$($p.ExitCode) lines=$($o.Count) errors=$(@($o | Where-Object { $_ -match ': Error' }).Count) warnings=$(@($o | Where-Object { $_ -match ': Warning' }).Count)  log: $log"
$o | Where-Object { $_ -match ': Error' } | ForEach-Object { $_ -replace '^.*: Error, ', '' -replace "'[^']*'", "'X'" } | Group-Object | Sort-Object Count -Descending | Select-Object -First 15 | ForEach-Object { '{0,5} {1}' -f $_.Count, $_.Name }
$o | Where-Object { $_ -match ': Error|Critical|Success - |Failure - ' } | Select-Object -First 25 | ForEach-Object { $s = $_ -replace '^.*Development\\Src\\', ''; $s.Substring(0, [math]::Min(200, $s.Length)) }
