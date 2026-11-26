param(
    [string]$InputDocx = '',
    [string]$OutputPdf = ''
)
$ErrorActionPreference = 'Stop'
$taskRoot = Split-Path -Parent $PSScriptRoot
if (-not $InputDocx) { $inputPath = (Get-ChildItem -LiteralPath (Join-Path $taskRoot 'docs') -Filter '*.docx' | Select-Object -First 1).FullName } else { $inputPath = (Resolve-Path -LiteralPath (Join-Path $taskRoot $InputDocx)).Path }
if (-not (Test-Path -LiteralPath $inputPath)) { throw 'Report DOCX not found' }
if (-not $OutputPdf) { $outputPath = [System.IO.Path]::ChangeExtension($inputPath, '.pdf') } else { $outputPath = [System.IO.Path]::GetFullPath((Join-Path $taskRoot $OutputPdf)) }
$start = [DateTimeOffset]::UtcNow.ToString('o')
$word = $null
$document = $null
try {
    $word = New-Object -ComObject Word.Application
    $word.Visible = $false
    $word.DisplayAlerts = 0
    $document = $word.Documents.Open($inputPath, $false, $true)
    $pages = $document.ComputeStatistics(2)
    $document.ExportAsFixedFormat($outputPath,17,$false,0,0,1,$pages,0,$true,$true,1,$true,$true,$false)
    $result = [ordered]@{start_utc=$start;end_utc=[DateTimeOffset]::UtcNow.ToString('o');engine='Microsoft Word';version=$word.Version;pages=$pages;exit_code=0;pdf=[System.IO.Path]::GetFileName($outputPath)}
    $result | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $taskRoot 'logs/report_render.json') -Encoding UTF8
    $result | ConvertTo-Json
}
finally {
    if ($null -ne $document) { $document.Close($false); [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($document) }
    if ($null -ne $word) { $word.Quit(); [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($word) }
    [GC]::Collect()
    [GC]::WaitForPendingFinalizers()
}
