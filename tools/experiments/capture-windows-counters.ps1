param(
    [Parameter(Mandatory=$true)][string]$OutputPath,
    [int]$Samples = 40
)
# Samples host-wide and per-core CPU alongside memory and paging.
# Start immediately before the coordinated iperf run.
$counters = @('\Processor Information(*)\% Processor Time', '\Memory\Available MBytes', '\Memory\Pages Input/sec')
Get-Counter -Counter $counters -SampleInterval 1 -MaxSamples $Samples -ErrorAction Continue |
    ForEach-Object { $_.CounterSamples | Select-Object @{Name='Timestamp';Expression={$_.Timestamp.ToString('o')}},Path,InstanceName,CookedValue,Status } |
    Export-Csv -LiteralPath $OutputPath -NoTypeInformation -Encoding UTF8

