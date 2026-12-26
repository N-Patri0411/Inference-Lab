# Run in elevated Windows PowerShell after rechecking both Ethernet addresses.
# Creates a narrow inbound RPC-port exception on the laptop. No server is started.
$ErrorActionPreference = 'Stop'
$windowsName = 'InferenceLab-RPC-50052-PC-20261226'
$hyperVName = 'InferenceLab-RPC-50052-PC-20261226-WSL'
$creator = '{40E0AC32-46A5-438A-A0B2-2B479E8F2E90}'
if (-not ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { throw 'Run this script in an elevated PowerShell.' }
if (-not (Get-NetIPAddress -InterfaceAlias Ethernet -AddressFamily IPv4 | Where-Object { $_.IPAddress -eq '169.254.77.253' -and $_.AddressState -eq 'Preferred' })) { throw 'Laptop Ethernet address changed; stop and review scopes.' }
if (Get-NetFirewallRule -Name $windowsName -ErrorAction SilentlyContinue) { throw 'Windows rule name already exists; inspect it before proceeding.' }
if (Get-NetFirewallHyperVRule -Name $hyperVName -ErrorAction SilentlyContinue) { throw 'Hyper-V rule name already exists; inspect it before proceeding.' }
New-NetFirewallRule -Name $windowsName -DisplayName 'Inference Lab RPC TCP 50052 from PC' -Direction Inbound -Action Allow -Enabled True -Profile Public -Protocol TCP -LocalAddress 169.254.77.253 -RemoteAddress 169.254.136.77 -LocalPort 50052 | Out-Null
try {
    New-NetFirewallHyperVRule -Name $hyperVName -DisplayName 'Inference Lab RPC WSL TCP 50052 from PC' -Direction Inbound -Action Allow -Enabled True -Profiles Public -VMCreatorId $creator -Protocol TCP -LocalAddresses 169.254.77.253 -RemoteAddresses 169.254.136.77 -LocalPorts 50052 | Out-Null
} catch {
    Write-Warning "Windows rule $windowsName was created, but Hyper-V rule creation failed. It remains present; inspect and remove it if appropriate."
    throw
}
Write-Host 'Created both scoped rules. Inspect the returned filters and do not assume connectivity until tested.'
Get-NetFirewallRule -Name $windowsName | Format-List Name,DisplayName,Enabled,Direction,Action,Profile
Get-NetFirewallRule -Name $windowsName | Get-NetFirewallAddressFilter | Format-List
Get-NetFirewallRule -Name $windowsName | Get-NetFirewallPortFilter | Format-List
Get-NetFirewallHyperVRule -Name $hyperVName | Format-List Name,DisplayName,Enabled,Direction,Action,Profiles,VMCreatorId,Protocol,LocalAddresses,LocalPorts,RemoteAddresses
