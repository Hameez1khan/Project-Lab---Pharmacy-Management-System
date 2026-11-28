param([string]$OutputName = 'baseline.json')
$ErrorActionPreference = 'Stop'
$source = 'C:\Users\Hamee\Downloads\Project_Lab\Project-Lab-Pharmacy-Management-System'
$output = Join-Path $PSScriptRoot $OutputName
$excluded = @('.git', '.venv', 'node_modules', 'build', 'dist', '__pycache__', '.pytest_cache')
function Read-Files([string]$Path) {
    foreach ($item in Get-ChildItem -LiteralPath $Path -Force) {
        if ($item.PSIsContainer) {
            if ($item.Name -notin $excluded) { Read-Files $item.FullName }
        } else {
            [ordered]@{
                path = $item.FullName.Substring($source.Length + 1)
                bytes = $item.Length
                sha256 = (Get-FileHash -LiteralPath $item.FullName -Algorithm SHA256).Hash
            }
        }
    }
}
$env:GIT_OPTIONAL_LOCKS = '0'
$snapshot = [ordered]@{
    source = $source
    capturedUtc = [DateTime]::UtcNow.ToString('o')
    head = (git -C $source rev-parse HEAD)
    branch = (git -C $source branch --show-current)
    status = @(git -C $source status --porcelain=v1 --untracked-files=all)
    excludedDirectories = $excluded
    files = @(Read-Files $source)
}
$snapshot | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $output -Encoding UTF8
Write-Output "Snapshot saved: $output ($($snapshot.files.Count) files)"
