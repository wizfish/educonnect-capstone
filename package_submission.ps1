param(
    [string]$ProjectDir = 'C:\Users\HP\OneDrive\Desktop\educonnect',
    [string]$OutputZip = 'C:\Users\HP\OneDrive\Desktop\educonnect\EduConnect_Submission.zip'
)

$ErrorActionPreference = 'Stop'
$resolvedProject = (Resolve-Path -LiteralPath $ProjectDir).Path
$stage = Join-Path $env:TEMP ('EduConnect_Submission_' + [guid]::NewGuid().ToString('N'))
$items = @('report', 'demo', 'docs', 'evaluation', 'MANIFEST.txt', 'README.md')

New-Item -ItemType Directory -Path $stage | Out-Null

try {
    foreach ($item in $items) {
        $source = Join-Path $resolvedProject $item
        if (Test-Path -LiteralPath $source -PathType Container) {
            Copy-Item -LiteralPath $source -Destination $stage -Recurse -Force
        }
        elseif (Test-Path -LiteralPath $source -PathType Leaf) {
            Copy-Item -LiteralPath $source -Destination $stage -Force
        }
    }

    Get-ChildItem -LiteralPath $stage -Recurse -Force -Directory |
        Where-Object { $_.Name -in @('__pycache__', '_preview') } |
        Remove-Item -Recurse -Force

    Get-ChildItem -LiteralPath $stage -Recurse -Force -File |
        Where-Object { $_.Name -eq '.env' -or $_.Extension -eq '.pyc' } |
        Remove-Item -Force

    if (Test-Path -LiteralPath $OutputZip) {
        Remove-Item -LiteralPath $OutputZip -Force
    }

    Compress-Archive -Path (Join-Path $stage '*') -DestinationPath $OutputZip -CompressionLevel Optimal
    Write-Host ('Created: ' + $OutputZip)
}
finally {
    $resolvedStage = (Resolve-Path -LiteralPath $stage).Path
    $tempRoot = [System.IO.Path]::GetTempPath()
    if ($resolvedStage.StartsWith($tempRoot, [System.StringComparison]::OrdinalIgnoreCase)) {
        Remove-Item -LiteralPath $resolvedStage -Recurse -Force
    }
}
