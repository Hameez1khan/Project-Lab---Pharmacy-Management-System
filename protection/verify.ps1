$ErrorActionPreference = 'Stop'
& (Join-Path $PSScriptRoot 'snapshot.ps1') -OutputName 'latest.json'
$before = Get-Content -Raw (Join-Path $PSScriptRoot 'baseline.json') | ConvertFrom-Json
$after = Get-Content -Raw (Join-Path $PSScriptRoot 'latest.json') | ConvertFrom-Json
$differences = @()
if ($before.head -ne $after.head) { $differences += 'Git HEAD changed' }
if ($before.branch -ne $after.branch) { $differences += 'Git branch changed' }
if (($before.status -join "`n") -ne ($after.status -join "`n")) { $differences += 'Git status changed' }
$original = @{}
foreach ($file in $before.files) { $original[$file.path] = $file.sha256 }
$current = @{}
foreach ($file in $after.files) { $current[$file.path] = $file.sha256 }
foreach ($path in $original.Keys) {
    if (-not $current.ContainsKey($path)) { $differences += "Missing: $path" }
    elseif ($original[$path] -ne $current[$path]) { $differences += "Changed: $path" }
}
foreach ($path in $current.Keys) {
    if (-not $original.ContainsKey($path)) { $differences += "Added: $path" }
}
if ($differences.Count) {
    $differences | Write-Output
    throw 'Desktop preservation check failed. Investigate without reverting user changes.'
}
Write-Output "PASS: Git HEAD, branch, status and all $($before.files.Count) file checksums unchanged."
