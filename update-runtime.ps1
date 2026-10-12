param([string]$LabRoot)
$ErrorActionPreference = 'Stop'
if (-not $LabRoot) {
  Add-Type -AssemblyName System.Windows.Forms
  $Dialog = New-Object System.Windows.Forms.FolderBrowserDialog
  $Dialog.Description = 'Select your AI-Cover-Lab folder (contains Start-Cover.cmd).'
  $Dialog.ShowNewFolderButton = $false
  if ($Dialog.ShowDialog() -ne [System.Windows.Forms.DialogResult]::OK) { exit 1 }
  $LabRoot = $Dialog.SelectedPath
}
$Lab = [IO.Path]::GetFullPath($LabRoot)
$Python = Join-Path $Lab 'runtime\python\python.exe'
if (-not (Test-Path -LiteralPath $Python)) { throw 'Select the extracted offline installation, not a ZIP file.' }
foreach ($Name in @('runtime','runtime\python','runtime\python\Lib\site-packages','temp')) {
  $Path = Join-Path $Lab $Name
  if ((Test-Path -LiteralPath $Path) -and ((Get-Item -LiteralPath $Path).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
    throw 'Linked runtime paths are not supported by this updater.'
  }
}
$Running = Get-CimInstance Win32_Process -Filter "Name = 'python.exe'"
if ($Running | Where-Object { $_.ExecutablePath -eq $Python -or ($_.CommandLine -and $_.CommandLine.Contains($Lab)) }) {
  throw 'Close AI Cover Lab and all training/conversion tasks using Stop-Cover.cmd before updating. No tasks have been stopped automatically.'
}
$env:PYTHONHOME = Split-Path $Python
$env:PYTHONUTF8 = '1'
$env:PYTHONNOUSERSITE = '1'
$env:PYTHONPATH = $Lab
& $Python "$PSScriptRoot\update_runtime.py" --root $Lab --update $PSScriptRoot
if ($LASTEXITCODE -ne 0) { throw 'Update failed. Existing runtime was preserved or rolled back. See the error above.' }
Write-Host 'Done. Run Start-Cover.cmd in your original installation folder.'
