# 创芯内容台 · 一键安装（当前用户免管理员）
# 功能：复制程序到 %LOCALAPPDATA%\Programs\创芯内容台 → 创建桌面与开始菜单快捷方式 → 启动
# 说明：更新/重装时不会碰已有的 workspace、engine\maitian\config.json、采集数据
$ErrorActionPreference = 'Stop'
$AppName = '创芯内容台'

function New-CxShortcut([string]$lnkPath, [string]$target) {
  $dir = Split-Path -Parent $lnkPath
  if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Force -Path $dir | Out-Null }
  $sh = New-Object -ComObject WScript.Shell
  $s = $sh.CreateShortcut($lnkPath)
  $s.TargetPath = $target
  $s.WorkingDirectory = Split-Path -Parent $target
  $ico = Join-Path (Split-Path -Parent $target) '_internal\app\web\assets\icon.ico'
  if (Test-Path $ico) { $s.IconLocation = ($ico + ',0') } else { $s.IconLocation = ($target + ',0') }
  $s.Description = '创芯内容台 · 自媒体内容自动化流水线'
  $s.WindowStyle = 1
  $s.Save()
}

try {
  $Src = $PSScriptRoot
  if (-not $Src) { $Src = Split-Path -Parent $MyInvocation.MyCommand.Path }
  if ($env:CX_INSTALL_DIR) { $Dest = $env:CX_INSTALL_DIR } else { $Dest = Join-Path $env:LOCALAPPDATA ('Programs\' + $AppName) }
  $NoLaunch = [bool]$env:CX_NO_LAUNCH
  $ShortcutOnly = [bool]$env:CX_SHORTCUT_ONLY

  if (-not $ShortcutOnly) {
    $isSame = ($Src.TrimEnd('\') -ieq $Dest.TrimEnd('\'))
    if (-not $isSame) {
      Get-Process -Name $AppName -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
      Start-Sleep -Seconds 1
      New-Item -ItemType Directory -Force -Path $Dest | Out-Null
      $rcArgs = @(
        $Src, $Dest, '/E', '/NFL', '/NDL', '/NJH', '/NJS', '/NP', '/R:2', '/W:1',
        '/XD', (Join-Path $Src 'workspace'),
        '/XF', (Join-Path $Src '安装.bat'), (Join-Path $Src 'install.ps1'), (Join-Path $Src '使用说明.txt')
      )
      & robocopy @rcArgs | Out-Null
      if ($LASTEXITCODE -ge 8) { throw ('复制文件失败（robocopy 退出码 ' + $LASTEXITCODE + '）') }
    }
  }

  $exe = Join-Path $Dest ($AppName + '.exe')
  if (-not (Test-Path $exe)) { throw ('安装目录缺少 ' + $AppName + '.exe：' + $Dest) }

  $desktop = [Environment]::GetFolderPath('Desktop')
  $deskLnk = Join-Path $desktop ($AppName + '.lnk')
  New-CxShortcut $deskLnk $exe
  $startMenu = [Environment]::GetFolderPath('Programs')
  if ($startMenu) { New-CxShortcut (Join-Path $startMenu ($AppName + '.lnk')) $exe }

  Write-Host ''
  Write-Host ('  ' + $AppName + ' 安装完成')
  Write-Host ('  安装位置：' + $Dest)
  Write-Host ('  桌面快捷方式：' + $deskLnk)
  if (-not $ShortcutOnly -and -not $NoLaunch) {
    Start-Process -FilePath $exe -WorkingDirectory $Dest
    Write-Host '  已启动，请稍等几秒完成首次初始化'
  }
  Start-Sleep -Seconds 2
  exit 0
} catch {
  Write-Host ('安装失败：' + $_.Exception.Message)
  exit 1
}
