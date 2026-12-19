# run-weekly-cleanup.ps1 — job dọn dung lượng hằng tuần (vỏ của `weekly_cleanup.py`).
#
# Dời media đã đăng + quá 14 ngày sang `<trạm>/_trash/<ngày>` (prune_media, theo BẰNG CHỨNG đã
# đăng), đổ `_trash` cũ hơn 30 ngày, xoay vòng log (60 ngày, cắt file > 5 MB), báo dung lượng.
# Chi tiết + vì sao: docstring của `weekly_cleanup.py`, `docs/RETENTION.md` §7.
#
#   run-weekly-cleanup.ps1 -DryRun     # chỉ in — không chạm một byte (nghiệm thu chạy cái này trước)
#   run-weekly-cleanup.ps1             # làm thật (lịch gọi thế này)
#   run-weekly-cleanup.ps1 -Register   # (chỉ Windows) task Chủ nhật -Time, QUA wrapper NOTIFY_RUN
#
# macOS: `install_launchd.py --only studio.marketing.weekly-cleanup` — job này KHÔNG nằm trong
# `--all`, phải gọi đích danh. Windows cũng vậy: chỉ có task khi ai đó gõ -Register.
# Exit: mã của weekly_cleanup.py (0 ổn · 1 có bước hỏng · 2 cầu dao/tham số · 3 chưa có trạm).
param(
  [switch]$DryRun,
  [switch]$Register,
  [string]$TaskName = 'Marketing Weekly Cleanup',
  [string]$Time = '04:00',
  [string]$OpcosRoot,
  [string]$OpcosWorkspaces,
  [string]$OpcosContext,
  [string]$VoiceStation,
  [string]$VideoStation
)

$ErrorActionPreference = 'Continue'
try { [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false } catch {}
$rootNames = @('OPCOS_ROOT', 'OPCOS_WORKSPACES')
$stationNames = @('VOICE_STATION', 'OMNIVOICE_DIR', 'VIDEO_STATION', 'VIDEO_ROOT')
# Kiểm tra dấu trước khi thay đổi môi trường, đăng ký lịch hay dọn.
$autoStationMarker = $env:MARKETING_AUTO_STATIONS
# PowerShell 5.1 có thể đọc biến rỗng kế thừa thành $null qua $env:.
$hasAutoStationMarker = $null -ne $autoStationMarker -or (
  [IO.Path]::DirectorySeparatorChar -eq '\' -and
  [Environment]::GetEnvironmentVariables().Keys -contains 'MARKETING_AUTO_STATIONS'
)
if ($hasAutoStationMarker) {
  try {
    $autoStations = $autoStationMarker | ConvertFrom-Json -ErrorAction Stop
    # PowerShell có thể lấy phần tử duy nhất của mảng làm kết quả.
    if ($autoStationMarker -notmatch '^\s*\{' -or $autoStations -isnot [pscustomobject]) {
      throw 'Expected a JSON object.'
    }
  } catch {
    Write-Output 'MARKETING_AUTO_STATIONS khong phai JSON object hop le. Mo phien PowerShell moi hoac xoa bien dau trong phien: Remove-Item Env:MARKETING_AUTO_STATIONS'
    exit 2
  }
}

# Các biến của lượt này chỉ phục vụ script và tiến trình con của nó.
$previousEnvironment = @{}
foreach ($name in ($rootNames + $stationNames + @('MARKETING_AUTO_STATIONS', 'PYTHONIOENCODING', 'PYTHONUTF8'))) {
  $previousEnvironment[$name] = [Environment]::GetEnvironmentVariable($name)
}

try {
  $env:PYTHONIOENCODING = 'utf-8'
  $env:PYTHONUTF8 = '1'

  # Bỏ giá trị tự điền của runner trước khi nạp tham số và chụp khai báo.
  # Get-EnvVar vẫn đọc registry User khi biến tiến trình đã được bỏ.
  if ($hasAutoStationMarker) {
    foreach ($name in $stationNames) {
      $current = $previousEnvironment[$name]
      if ($current -and [string]::Equals($current, $autoStations.$name, [StringComparison]::Ordinal)) {
        Set-Item -LiteralPath "env:$name" -Value $null
      }
    }
    $env:MARKETING_AUTO_STATIONS = $null
  }

  if ($OpcosContext) {
    try {
      $saved = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($OpcosContext)) |
        ConvertFrom-Json -ErrorAction Stop
      $hasRoots = $saved.OPCOS_ROOT -or $saved.OPCOS_WORKSPACES
      if (-not ($hasRoots -or $saved.VOICE_STATION -or $saved.OMNIVOICE_DIR -or
                $saved.VIDEO_STATION -or $saved.VIDEO_ROOT)) { throw 'empty OpcOS context' }
      if ($hasRoots) {
        $env:OPCOS_ROOT = $saved.OPCOS_ROOT
        $env:OPCOS_WORKSPACES = $saved.OPCOS_WORKSPACES
      }
      foreach ($name in $stationNames) {
        if ($saved.$name) { Set-Item -Path "env:$name" -Value $saved.$name }
      }
    } catch {
      Write-Output 'Lich co cau hinh goc OpcOS hoac tram giong/video hong. Dang ky lai bang -Register.'
      exit 2
    }
  }
  if ($OpcosRoot) { $env:OPCOS_ROOT = $OpcosRoot }
  if ($OpcosWorkspaces) { $env:OPCOS_WORKSPACES = $OpcosWorkspaces }
  if ($VoiceStation) { $env:VOICE_STATION = $VoiceStation }
  if ($VideoStation) { $env:VIDEO_STATION = $VideoStation }

  $engine = $PSScriptRoot
  try {
    . (Join-Path $engine 'brand-paths.ps1') -DeferStationPaths:$Register
  } catch {
    Write-Output $_.Exception.Message
    exit 2
  }

  # -Register: task Chủ nhật, QUA wrapper báo cáo (NOTIFY_RUN — luật E2 của máy chạy lịch). Ngoài
  # giờ các job tin; lượt truyện (từ 00:00/03:00) có thể đang chạy — weekly_cleanup.py không cắt log
  # vừa ghi trong 1 giờ và chỉ dời media đã đăng + quá 14 ngày.
  if ($Register) {
    if ($env:OS -ne 'Windows_NT') { Write-Output '-Register chi co tren Windows. macOS: scripts/runners/install_launchd.py --only studio.marketing.weekly-cleanup'; exit 2 }
    $notify = Get-EnvVar 'NOTIFY_RUN'
    if (-not ($notify -and (Test-Path -LiteralPath $notify))) { Write-Output '-Register: dat NOTIFY_RUN = duong toi wrapper bao cao cua Task Scheduler.'; exit 2 }
    $self = Join-Path $engine 'run-weekly-cleanup.ps1'
    # Chỉ lấy cấu hình đã khai. Bản đồ trạm được đọc trong lượt chạy theo lịch.
    $declared = $script:DeclaredExternalStations
    foreach ($name in $rootNames) {
      $declared[$name] = Get-EnvVar $name -NoDotEnv
    }
    $context = @{}
    foreach ($name in $declared.Keys) {
      $value = ([string]$declared[$name]).Trim()
      if ($value) {
        try {
          $path = Resolve-Home $value
          if (-not (Test-AbsoluteStationPath $path)) { throw 'relative path' }
          $context[$name] = [IO.Path]::GetFullPath($path)
        } catch {
          Write-Output "-Register: $name phai la duong tuyet doi hop le."
          exit 2
        }
      }
    }
    $scriptArgs = ''
    if ($context.Count) {
      # Một token giữ nguyên khoảng trắng/dấu tiếng Việt qua ScriptArgs của notify-run.
      $encoded = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes(($context | ConvertTo-Json -Compress)))
      $scriptArgs = "-OpcosContext $encoded"
    }
    $argStr = "-NoProfile -ExecutionPolicy Bypass -File `"$notify`" -Title `"$TaskName`" -Script `"$self`" -ScriptArgs `"$scriptArgs`""
    # Trình PowerShell ĐANG chạy file này — không viết cứng tên chương trình.
    $act = New-ScheduledTaskAction -Execute ((Get-Process -Id $PID).Path) -Argument $argStr
    $trg = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Sunday -At $Time
    $set = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 1) -MultipleInstances IgnoreNew
    Register-ScheduledTask -TaskName $TaskName -Action $act -Trigger $trg -Settings $set `
      -Description 'Don dung luong hang tuan: doi media da dang sang _trash, do _trash cu, xoay vong log, bao dung luong. Qua NOTIFY_RUN (Telegram).' -Force -ErrorAction Stop | Out-Null
    Write-Output ("Registered '" + $TaskName + "' Chu nhat " + $Time + ", notify-run wrapped.")
    exit 0
  }

  $py = Find-Python -Repo $script:RepoRoot -RuntimeRoot (Get-OpcosRuntimeRoot)
  if (-not $py) { Write-Output '[don] LOI: khong thay Python 3.10+ cua repo.'; exit 3 }
  $doiSo = @((Join-Path $engine 'weekly_cleanup.py'))
  if ($DryRun) { $doiSo += '--dry-run' }
  Write-Output ('=== Weekly cleanup ' + $(if ($DryRun) { '(dry-run) ' } else { '' }) + 'start ===')
  & $py -u @doiSo 2>&1 | ForEach-Object { $s = Format-NativeLine $_; if ($null -ne $s) { Write-Output $s } }
  $code = $LASTEXITCODE
  Write-Output ('=== Weekly cleanup ' + $(if ($code -eq 0) { 'complete' } else { 'failed' }) + ' ===')
  exit $code
} finally {
  foreach ($name in $previousEnvironment.Keys) {
    Set-Item -LiteralPath "env:$name" -Value $previousEnvironment[$name]
  }
}
