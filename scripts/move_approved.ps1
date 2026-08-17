param(
    [Parameter(Mandatory = $true)]
    [string]$PlanPath
)

$ErrorActionPreference = 'Stop'
$planFile = (Resolve-Path -LiteralPath $PlanPath).Path
$plan = Get-Content -Raw -Encoding UTF8 -LiteralPath $planFile | ConvertFrom-Json
if ($plan.version -ne 1) { throw 'Plan version must be 1.' }
if ($plan.approved -ne $true) { throw 'Plan is not explicitly approved.' }

$sourceRoot = [IO.Path]::GetFullPath([string]$plan.source_root).TrimEnd('\')
$destinationRoot = [IO.Path]::GetFullPath([string]$plan.destination_root).TrimEnd('\')
$driveRoot = [IO.Path]::GetPathRoot($destinationRoot).TrimEnd('\')
if ($destinationRoot -eq $driveRoot) { throw 'Destination root cannot be a drive root.' }
if (-not (Test-Path -LiteralPath $sourceRoot -PathType Container)) { throw "Invalid source root: $sourceRoot" }

$sourcePrefix = $sourceRoot + '\'
$destinationPrefix = $destinationRoot + '\'
$validated = [Collections.Generic.List[object]]::new()
$seenSources = @{}
$seenDestinations = @{}

foreach ($move in $plan.moves) {
    $source = [IO.Path]::GetFullPath([string]$move.source)
    $destination = [IO.Path]::GetFullPath([string]$move.destination)
    if (-not $source.StartsWith($sourcePrefix, [StringComparison]::OrdinalIgnoreCase)) { throw "Source outside root: $source" }
    if (-not $destination.StartsWith($destinationPrefix, [StringComparison]::OrdinalIgnoreCase)) { throw "Destination outside root: $destination" }
    if (-not (Test-Path -LiteralPath $source -PathType Leaf)) { throw "Source file missing: $source" }
    if (Test-Path -LiteralPath $destination) { throw "Destination exists: $destination" }
    if ($seenSources.ContainsKey($source.ToLowerInvariant())) { throw "Duplicate source: $source" }
    if ($seenDestinations.ContainsKey($destination.ToLowerInvariant())) { throw "Duplicate destination: $destination" }
    $seenSources[$source.ToLowerInvariant()] = $true
    $seenDestinations[$destination.ToLowerInvariant()] = $true
    $actualHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $source).Hash.ToLowerInvariant()
    $expectedHash = ([string]$move.sha256).ToLowerInvariant()
    if ($actualHash -ne $expectedHash) { throw "Hash mismatch before move: $source" }
    $validated.Add([PSCustomObject]@{ Source = $source; Destination = $destination; Hash = $expectedHash })
}

$moved = [Collections.Generic.List[object]]::new()
try {
    foreach ($item in $validated) {
        $parent = Split-Path -Parent $item.Destination
        if (-not (Test-Path -LiteralPath $parent -PathType Container)) {
            New-Item -ItemType Directory -Path $parent -Force | Out-Null
        }
        Move-Item -LiteralPath $item.Source -Destination $item.Destination
        $afterHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $item.Destination).Hash.ToLowerInvariant()
        if ($afterHash -ne $item.Hash) { throw "Hash mismatch after move: $($item.Destination)" }
        $moved.Add($item)
    }
}
catch {
    for ($index = $moved.Count - 1; $index -ge 0; $index--) {
        $item = $moved[$index]
        if ((Test-Path -LiteralPath $item.Destination -PathType Leaf) -and -not (Test-Path -LiteralPath $item.Source)) {
            $originalParent = Split-Path -Parent $item.Source
            if (-not (Test-Path -LiteralPath $originalParent -PathType Container)) {
                New-Item -ItemType Directory -Path $originalParent -Force | Out-Null
            }
            Move-Item -LiteralPath $item.Destination -Destination $item.Source
        }
    }
    throw
}

[PSCustomObject]@{
    status = 'completed'
    moved_count = $moved.Count
    destination_root = $destinationRoot
} | ConvertTo-Json

