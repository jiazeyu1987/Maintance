$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$repo = 'C:/SpugHandoff/release/app-test-1203'
. (Join-Path $repo 'scripts/runtime/branch-runtime-profile.ps1')
$branch = (& git -C $repo branch --show-current).Trim()
if ($branch -ne 'codex/update-intruoyi-test-20261203') { throw 'Unexpected task branch' }
$registry = Get-BranchRuntimePortRegistryPath
$sha = [System.Security.Cryptography.SHA256]::Create()
try { $hash = [System.BitConverter]::ToString($sha.ComputeHash([System.Text.Encoding]::UTF8.GetBytes($registry.ToUpperInvariant()))).Replace('-', '').Substring(0,24) }
finally { $sha.Dispose() }
$mutex = [System.Threading.Mutex]::new($false,"IntRuoyiWorktreePorts-$hash")
$locked = $false
try {
    try { $locked = $mutex.WaitOne([TimeSpan]::FromSeconds(30)) }
    catch [System.Threading.AbandonedMutexException] { $locked = $true }
    if (-not $locked) { throw 'Registry lock unavailable' }
    $doc = [System.IO.File]::ReadAllText($registry,[System.Text.Encoding]::UTF8) | ConvertFrom-Json
    $rows = @($doc.worktrees | Where-Object { $_.name -eq 'app-test-1203' })
    if ($rows.Count -ne 1 -or $rows[0].branch -ne 'detached-fd0eaafc5' -or
        (Normalize-BranchRuntimePath -Path $rows[0].path) -ne (Normalize-BranchRuntimePath -Path $repo) -or
        $rows[0].slot -ne 10 -or $rows[0].frontendPort -ne 8091 -or $rows[0].backendPort -ne 48091 -or -not $rows[0].active) {
        throw 'Task reservation identity differs'
    }
    $listeners = [System.Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners()
    if (@($listeners | Where-Object { $_.Port -in @(8091,48091) }).Count) { throw 'Task ports have listeners' }
    $othersBefore = @($doc.worktrees | Where-Object { $_.name -ne 'app-test-1203' }) | ConvertTo-Json -Depth 10 -Compress
    $rows[0].branch = $branch
    $rows[0].updatedAt = [DateTimeOffset]::Now.ToString('o')
    $doc.updatedAt = $rows[0].updatedAt
    Assert-BranchRuntimePortRegistryEntries -Entries @($doc.worktrees) -Profiles (Get-BranchRuntimeProfiles)
    $temp = $registry + '.branch-update-' + [Guid]::NewGuid().ToString('N') + '.tmp'
    $backup = $temp + '.before'
    [System.IO.File]::WriteAllText($temp,($doc | ConvertTo-Json -Depth 10),[System.Text.UTF8Encoding]::new($false))
    [System.IO.File]::Replace($temp,$registry,$backup)
    $actual = [System.IO.File]::ReadAllText($registry,[System.Text.Encoding]::UTF8) | ConvertFrom-Json
    $othersAfter = @($actual.worktrees | Where-Object { $_.name -ne 'app-test-1203' }) | ConvertTo-Json -Depth 10 -Compress
    $updated = @($actual.worktrees | Where-Object { $_.name -eq 'app-test-1203' })
    if ($othersBefore -cne $othersAfter -or $updated.Count -ne 1 -or $updated[0].branch -ne $branch) { throw 'Registry readback differs; inspect backup' }
    [System.IO.File]::Delete($backup)
    Write-Output 'PASS: task slot 10 retained; only branch identity updated; other reservations unchanged.'
} finally {
    if ($locked) { $mutex.ReleaseMutex() }
    $mutex.Dispose()
}
