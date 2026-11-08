$ErrorActionPreference = 'Stop'
$deckPath = 'C:\Users\kadam\RNA\docs\completed_experiments\ncRNA_KG_professor_30min.pptx'
$previewDir = 'C:\Users\kadam\RNA\results\presentation_professor_20261102\powerpoint_previews'
New-Item -ItemType Directory -Path $previewDir -Force | Out-Null
$app = New-Object -ComObject PowerPoint.Application
$initialCount = $app.Presentations.Count
$deck = $null
try {
    $deck = $app.Presentations.Open($deckPath, -1, 0, 0)
    $findings = @()
    foreach ($slide in $deck.Slides) {
        $slide.Export((Join-Path $previewDir ('slide-{0:D2}.png' -f $slide.SlideIndex)), 'PNG', 1280, 720)
        foreach ($shape in $slide.Shapes) {
            if ($shape.HasTextFrame -and $shape.TextFrame.HasText) {
                $range = $shape.TextFrame.TextRange
                if (($range.BoundHeight -gt ($shape.Height + 2)) -or ($range.BoundWidth -gt ($shape.Width + 2))) {
                    $findings += @{ slide=$slide.SlideIndex; text=$range.Text; height=$shape.Height; boundHeight=$range.BoundHeight; width=$shape.Width; boundWidth=$range.BoundWidth }
                }
            }
        }
    }
    @{ slides=$deck.Slides.Count; textFitFindings=$findings; openedInPowerPoint=$true } | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath 'C:\Users\kadam\RNA\results\presentation_professor_20261102\powerpoint_qa.json' -Encoding UTF8
} finally {
    if ($null -ne $deck) { $deck.Close() }
    if ($initialCount -eq 0 -and $app.Presentations.Count -eq 0) { $app.Quit() }
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($app) | Out-Null
}
