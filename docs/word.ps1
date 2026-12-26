# Nhờ Word cập nhật mục lục, số trang rồi xuất PDF. Không mở cửa sổ nào, không đụng tới tệp người dùng đang mở.
param([string]$Report, [string]$Printed)
$ErrorActionPreference = 'Stop'

$wasRunning = [bool](Get-Process WINWORD -ErrorAction SilentlyContinue)
$app = New-Object -ComObject Word.Application
$file = $null
try {
    $app.Visible = $false
    $app.DisplayAlerts = 0
    $file = $app.Documents.Open((Resolve-Path $Report).Path, $false, $false, $false)
    foreach ($table in $file.TablesOfContents) { $table.Update() }
    [void]$file.Fields.Update()
    $file.Save()
    $file.ExportAsFixedFormat($Printed, 17)
} finally {
    if ($file) { $file.Close(0) }
    if (-not $wasRunning -and $app.Documents.Count -eq 0) { $app.Quit() }
    [void][Runtime.InteropServices.Marshal]::ReleaseComObject($app)
}
