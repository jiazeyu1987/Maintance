$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
[Console]::OutputEncoding=[System.Text.UTF8Encoding]::new($false)
$taskPath=$PSScriptRoot
$targetPath='C:\SpugHandoff\release\app-latest-1208'
$targetBranch='codex/release-regression-fixes-1208'
$proof=Get-Content -LiteralPath (Join-Path $taskPath 'app-latest-1208-cleanup.json') -Encoding utf8 -Raw | ConvertFrom-Json
if ($proof.status -ne 'passed' -or $proof.physicalPathExists -or $proof.registeredAfter -or (Test-Path -LiteralPath $targetPath)) { throw 'Completed exact worktree cleanup required' }
Set-Location -LiteralPath 'C:\Users\D01021\Documents\ChatGPT\IntRuoyi'
. './scripts/runtime/branch-runtime-profile.ps1'
$commonGit=(& git -C 'C:\Users\D01021\Documents\ChatGPT\IntRuoyi' rev-parse --path-format=absolute --git-common-dir).Trim()
if ($LASTEXITCODE -ne 0 -or -not [IO.Path]::IsPathRooted($commonGit)) { throw 'Absolute application Git directory required' }
$registryPath=Join-Path $commonGit 'intrruoyi-runtime\worktree-ports.json'
$hash=[System.Security.Cryptography.SHA256]::Create()
try { $registryHash=[System.BitConverter]::ToString($hash.ComputeHash([System.Text.Encoding]::UTF8.GetBytes($registryPath.ToUpperInvariant()))).Replace('-','').Substring(0,24) } finally { $hash.Dispose() }
$mutex=New-Object System.Threading.Mutex($false,"IntRuoyiWorktreePorts-$registryHash")
$locked=$false
try {
    try { $locked=$mutex.WaitOne([TimeSpan]::FromSeconds(30)) } catch [System.Threading.AbandonedMutexException] { $locked=$true }
    if (-not $locked) { throw 'Registry mutex unavailable' }
    $document=Get-Content -LiteralPath $registryPath -Encoding utf8 -Raw | ConvertFrom-Json
    Assert-BranchRuntimePortRegistryContract -Document $document -RegistryPath $registryPath
    Assert-BranchRuntimePortRegistryEntries -Entries @($document.worktrees)
    $matches=@($document.worktrees | Where-Object { $_.path -eq $targetPath -and $_.branch -eq $targetBranch })
    if ($matches.Count -ne 1) { throw 'Exact single owned reservation required' }
    $entry=$matches[0]
    if ($entry.slot -ne 11 -or $entry.frontendPort -ne 8092 -or $entry.backendPort -ne 48092) { throw 'Reservation changed' }
    $listeners=@(Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue | Where-Object { $_.LocalPort -in @(8092,48092) })
    if ($listeners.Count -ne 0) { throw 'Owned ports still listening' }
    $othersBefore=@($document.worktrees | Where-Object { $_.path -ne $targetPath }) | ConvertTo-Json -Depth 12 -Compress
    $now=[DateTimeOffset]::Now.ToString('o')
    $entry.active=$false
    $entry.updatedAt=$now
    $entry | Add-Member -NotePropertyName deletedAt -NotePropertyValue $now -Force
    $entry | Add-Member -NotePropertyName cleanupTask -NotePropertyValue '20261208-latest-test-prod' -Force
    $document.updatedAt=$now
    Assert-BranchRuntimePortRegistryEntries -Entries @($document.worktrees)
    $temporary="$registryPath.$PID.tmp"
    $backup="$registryPath.$PID.bak"
    [System.IO.File]::WriteAllText($temporary,($document | ConvertTo-Json -Depth 12),[System.Text.UTF8Encoding]::new($false))
    [System.IO.File]::Replace($temporary,$registryPath,$backup)
    $actual=Get-Content -LiteralPath $registryPath -Encoding utf8 -Raw | ConvertFrom-Json
    $othersAfter=@($actual.worktrees | Where-Object { $_.path -ne $targetPath }) | ConvertTo-Json -Depth 12 -Compress
    if ($othersBefore -cne $othersAfter) { throw 'Other reservation changed; preserve backup and inspect' }
    Assert-BranchRuntimePortRegistryEntries -Entries @($actual.worktrees)
    [System.IO.File]::Delete($backup)
    $result=[ordered]@{status='PASS';path=$targetPath;slot=11;active=$false;otherReservationsUnchanged=$true;noListeners=$true}
    $json=$result | ConvertTo-Json
    [System.IO.File]::WriteAllText((Join-Path $taskPath 'slot-release-result.json'),$json,[System.Text.UTF8Encoding]::new($false))
    $json
} finally {
    if ($locked) { $mutex.ReleaseMutex() }
    $mutex.Dispose()
}
