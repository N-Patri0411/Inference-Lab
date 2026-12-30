param(
    [Parameter(Mandatory)][string]$OutputDirectory,
    [ValidateRange(2,3600)][int]$Samples = 900
)
$ErrorActionPreference = 'Stop'
$directory = New-Item -ItemType Directory -Path $OutputDirectory
$cpu = '\Processor Information(*)\% Processor Time'
$memory = @('\Memory\Available MBytes','\Memory\Committed Bytes','\Memory\Commit Limit',
    '\Memory\Pages Input/sec','\Memory\Page Reads/sec','\Memory\Pages Output/sec')
$processes = @('\Process(*)\ID Process','\Process(*)\% Processor Time',
    '\Process(*)\Working Set - Private','\Process(*)\Private Bytes')
$system = @('\System\Processor Queue Length','\System\Context Switches/sec')
$fields = @($cpu) + $memory + $processes + $system
$clock = [Diagnostics.Stopwatch]::StartNew()
$path = Join-Path $directory.FullName 'windows.csv'
Get-Counter -Counter $fields -SampleInterval 1 -MaxSamples $Samples -ErrorAction Continue | ForEach-Object {
    $elapsed = $clock.Elapsed.TotalMilliseconds
    $stamp = $_.Timestamp.ToUniversalTime().ToString('o')
    $_.CounterSamples | Select-Object @{n='utc';e={$stamp}},@{n='elapsed_ms';e={$elapsed}},
        Path,InstanceName,CookedValue,Status
} | Export-Csv -LiteralPath $path -Encoding UTF8
if (!(Test-Path $path) -or !(Get-Item $path).Length) { throw 'No counter samples written' }
