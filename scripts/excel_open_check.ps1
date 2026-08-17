param(
    [Parameter(Mandatory = $true)]
    [string[]]$WorkbookPath
)

$ErrorActionPreference = 'Stop'
$excel = $null
$results = [Collections.Generic.List[object]]::new()
$failed = $false

try {
    $excel = New-Object -ComObject Excel.Application
    $excel.Visible = $false
    $excel.DisplayAlerts = $false
    $excel.AskToUpdateLinks = $false
    foreach ($inputPath in $WorkbookPath) {
        $resolved = (Resolve-Path -LiteralPath $inputPath).Path
        $book = $null
        try {
            $book = $excel.Workbooks.Open($resolved, 0, $true)
            $results.Add([PSCustomObject]@{
                path = $resolved
                opened = $true
                worksheets = $book.Worksheets.Count
                read_only = $book.ReadOnly
                error = $null
            })
        }
        catch {
            $failed = $true
            $results.Add([PSCustomObject]@{
                path = $resolved
                opened = $false
                worksheets = $null
                read_only = $null
                error = $_.Exception.Message
            })
        }
        finally {
            if ($book) {
                $book.Close($false)
                [Runtime.InteropServices.Marshal]::ReleaseComObject($book) | Out-Null
            }
        }
    }
}
finally {
    if ($excel) {
        $excel.Quit()
        [Runtime.InteropServices.Marshal]::ReleaseComObject($excel) | Out-Null
    }
    [GC]::Collect()
    [GC]::WaitForPendingFinalizers()
}

$results | ConvertTo-Json -Depth 4
if ($failed) { exit 1 }
