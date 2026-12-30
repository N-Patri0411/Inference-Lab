param([Parameter(Mandatory)][ValidateSet('Open','Close')]$Action)
$ErrorActionPreference = 'Stop'
$rule = 'InferenceLab-Client-008'
$vm = '{40E0AC32-46A5-438A-A0B2-2B479E8F2E90}'
if ($Action -eq 'Close') {
    Remove-NetFirewallHyperVRule -Name "$rule-WSL"
    Remove-NetFirewallRule -Name $rule
    return
}
$wifi = Get-NetIPAddress -InterfaceAlias Wi-Fi -AddressFamily IPv4 -IPAddress 192.168.1.39
if ($wifi.PrefixLength -ne 24 -or $wifi.AddressState -ne 'Preferred') { throw 'Check Wi-Fi address' }
if (Get-NetFirewallRule -Name $rule -ErrorAction SilentlyContinue) { throw 'Existing rule' }
if (Get-NetFirewallHyperVRule -Name "$rule-WSL" -ErrorAction SilentlyContinue) { throw 'Existing rule' }
New-NetFirewallRule -Name $rule -DisplayName $rule -Direction Inbound -Action Allow -Protocol TCP -InterfaceAlias Wi-Fi -LocalAddress 192.168.1.39 -RemoteAddress 192.168.1.0/24 -LocalPort 18443 -Profile Public | Out-Null
try {
    New-NetFirewallHyperVRule -Name "$rule-WSL" -DisplayName "$rule-WSL" -VMCreatorId $vm -Direction Inbound -Action Allow -Protocol TCP -LocalAddresses 192.168.1.39 -RemoteAddresses 192.168.1.0/24 -LocalPorts 18443 | Out-Null
} catch {
    Remove-NetFirewallRule -Name $rule
    throw
}
Get-NetFirewallHyperVRule -Name "$rule-WSL" | Select-Object Name,LocalAddresses,RemoteAddresses,LocalPorts
