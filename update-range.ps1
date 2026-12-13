param([string]$LabRoot)
$ErrorActionPreference = 'Stop'
if (-not $LabRoot) {
  Add-Type -AssemblyName System.Windows.Forms
  $Picker = New-Object System.Windows.Forms.FolderBrowserDialog
  $Picker.Description = 'Select the installed AI-Cover-Lab folder containing Start-Cover.cmd.'
  $Picker.ShowNewFolderButton = $false
  if ($Picker.ShowDialog() -ne [System.Windows.Forms.DialogResult]::OK) { exit 1 }
  $LabRoot = $Picker.SelectedPath
}
$Lab = (Get-Item -LiteralPath $LabRoot).FullName
$Python = Join-Path $Lab 'runtime\python\python.exe'
foreach ($Name in @('Start-Cover.cmd','app.py','runtime\python\python.exe','runtime\python\Lib\site-packages')) {
  if (-not (Test-Path -LiteralPath (Join-Path $Lab $Name))) { throw 'Select an installed Windows offline copy of AI Cover Lab.' }
}
foreach ($Name in @('.','runtime','runtime\python','runtime\python\Lib','runtime\python\Lib\site-packages','temp')) {
  $Path = Join-Path $Lab $Name
  if ((Test-Path -LiteralPath $Path) -and ((Get-Item -LiteralPath $Path).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
    throw 'Linked installation paths are not supported.'
  }
}
$Running = Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='pythonw.exe'"
if ($Running | Where-Object { $_.ExecutablePath -eq $Python -or ($_.CommandLine -and $_.CommandLine.Contains($Lab)) }) {
  throw 'Save your work and use Stop-Cover.cmd before updating. No tasks were stopped.'
}
& $Python -I -B "$PSScriptRoot\update_range.py" $Lab
if ($LASTEXITCODE -ne 0) { throw 'Update failed. See the error above.' }
Write-Host 'Update complete. Run Start-Cover.cmd in your original folder.'
