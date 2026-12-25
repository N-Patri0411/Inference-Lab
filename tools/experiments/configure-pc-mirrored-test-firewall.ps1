# Run elevated after verifying the Ethernet addresses on both hosts.
$ErrorActionPreference = 'Stop'
$windowsName = 'InferenceLab-Mirrored-Test-18765-Laptop-20261225'
$hyperVName = 'InferenceLab-Mirrored-Test-18765-Laptop-20261225-WSL'
$creator = '{40E0AC32-46A5-438A-A0B2-2B479E8F2E90}'
if (-not ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { throw 'Run this script in elevated PowerShell.' }
if (-not (Get-NetIPAddress -InterfaceAlias Ethernet -AddressFamily IPv4 | Where-Object { $_.IPAddress -eq '169.254.136.77' -and $_.AddressState -eq 'Preferred' })) { throw 'PC Ethernet address changed; review the scopes.' }
if (Get-NetFirewallRule -Name $windowsName -ErrorAction SilentlyContinue) { throw 'Windows test rule exists; inspect it before proceeding.' }
if (Get-NetFirewallHyperVRule -Name $hyperVName -ErrorAction SilentlyContinue) { throw 'Hyper-V test rule exists; inspect it before proceeding.' }
New-NetFirewallRule -Name $windowsName -DisplayName 'Inference Lab mirrored TCP 18765 from laptop' -Direction Inbound -Action Allow -Enabled True -Profile Public -Protocol TCP -LocalAddress 169.254.136.77 -RemoteAddress 169.254.77.253 -LocalPort 18765 | Out-Null
try { New-NetFirewallHyperVRule -Name $hyperVName -DisplayName 'Inference Lab mirrored WSL TCP 18765 from laptop' -Direction Inbound -Action Allow -Enabled True -Profiles Public -VMCreatorId $creator -Protocol TCP -LocalAddresses 169.254.136.77 -RemoteAddresses 169.254.77.253 -LocalPorts 18765 | Out-Null } catch { Write-Warning "Windows rule $windowsName was created. Hyper-V rule failed; inspect and remove the Windows rule if appropriate."; throw }
Get-NetFirewallRule -Name $windowsName | Format-List Name,Enabled,Direction,Action,Profile
Get-NetFirewallRule -Name $windowsName | Get-NetFirewallAddressFilter | Format-List
Get-NetFirewallRule -Name $windowsName | Get-NetFirewallPortFilter | Format-List
Get-NetFirewallHyperVRule -Name $hyperVName | Format-List Name,Enabled,Direction,Action,Profiles,VMCreatorId,Protocol,LocalAddresses,LocalPorts,RemoteAddresses
