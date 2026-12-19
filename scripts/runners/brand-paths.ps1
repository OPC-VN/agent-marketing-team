# brand-paths.ps1 — phân giải ĐƯỜNG cho mọi runner tin: trạm, kênh, hai trạm năng lực,
# các trình thông dịch và công cụ ngoài. MỘT nơi quyết định, mọi runner dot-source vào.
#
# LUẬT CỦA FILE NÀY: không có ổ đĩa, không có tên người dùng, không có thư mục nhà nào
# được viết sẵn làm câu trả lời. Cùng một file chạy trên Windows (PS 5.1) và macOS (pwsh 7).
# Cổng `tests/test_runners_portable.py` và `tests/test_ps1_portable.py` giữ luật đó.
#
# File này sống ở HAI chỗ và phải đúng ở cả hai:
#   · `<repo>/scripts/runners/`  — bản chuẩn từ 1.1.0, `run.ps1` tìm runner ở đây trước.
#   · `<trạm>/engine/`           — bản cũ còn trên máy chưa dọn; vẫn chạy đúng (nhánh đi lên
#                                  từ thư mục engine tới `CHANNELS.md`).
#
# Chuẩn bị biến môi trường (Windows: thêm registry User) và `<repo>/.env` (chỉ embedded).
# Kho kênh đi qua station_target.py; trạm giọng/video đi qua studio_paths.py.
# Tên thư mục chứa repo (`Code`, `Repo`, gì cũng được) không bao giờ là một giả định.

param([switch]$DeferStationPaths)

# ── Phân giải đường, KHÔNG chạm đĩa trừ khi nói rõ ───────────────────────────

# Thư mục CODE của runner, chốt NGAY lúc dot-source. Ở đây `$PSScriptRoot` chắc chắn là thư
# mục của chính file này; đọc nó bên trong một hàm được gọi sau đó thì không còn chắc.
$script:EngineDir = $PSScriptRoot

# Gợi ý trạm từ bản chụp cấu hình (`-Config`) của runner đang dot-source file này. Bản chụp
# nằm ở `<chiến dịch>/logs/`, nên đi lên từ nó tới `CHANNELS.md` là ĐÚNG trạm mà `run.ps1`
# vừa dùng — hai bên không thể trỏ hai trạm khác nhau trong cùng một lượt.
$script:StationHint = $null
if ($Config) { $script:StationHint = [string]$Config }

function Resolve-Home {
  <#
    Mở `~` ở ĐẦU một chuỗi đường. PowerShell KHÔNG tự mở `~` khi chuỗi đi qua
    `Join-Path`/`Test-Path` dưới dạng biến; để nguyên thì đường `~/...` lặng lẽ thành một
    thư mục tên `~` cạnh cwd.
  #>
  param([string]$P)
  if (-not $P) { return $P }
  if ($P -eq '~') { return $HOME }
  if ($P.StartsWith('~/') -or $P.StartsWith('~\')) {
    return (Join-Path $HOME $P.Substring(2))
  }
  return $P
}

function Get-StudioRepo {
  <#
    Gốc bản clone `agent-marketing-team`. Thứ tự: thư mục CHA của `scripts/runners` (khi
    file này nằm trong repo) -> MARKETING_STUDIO_HOME. Nhận bằng NỘI DUNG
    (`scripts/pipeline/campaign_cfg.py`), không bằng tên thư mục.
    Bản trong trạm cũ (`<trạm>/engine`) không suy ra được repo từ vị trí -> chỉ còn biến.
  #>
  $ung = @()
  $cha = Split-Path (Split-Path $script:EngineDir -Parent) -Parent
  if ($cha) { $ung += $cha }
  $h = [Environment]::GetEnvironmentVariable('MARKETING_STUDIO_HOME')
  if ($h) { $ung += (Resolve-Home $h) }
  foreach ($c in $ung) {
    $moc = Join-Path $c (Join-Path 'scripts' (Join-Path 'pipeline' 'campaign_cfg.py'))
    if ($c -and (Test-Path -LiteralPath $moc)) { return $c }
  }
  return $null
}
$script:RepoRoot = Get-StudioRepo

function Read-JsonFile {
  param([string]$Path)
  if (-not $Path -or -not (Test-Path -LiteralPath $Path -PathType Leaf)) { return $null }
  try { return (Get-Content -LiteralPath $Path -Raw -Encoding UTF8 | ConvertFrom-Json) } catch { return $null }
}

function Get-StudioLocal {
  # `<repo>/studio.local.json` (lựa chọn chế độ cài, gitignore) — $null khi chưa có.
  if (-not $script:RepoRoot) { return $null }
  return (Read-JsonFile (Join-Path $script:RepoRoot 'studio.local.json'))
}

$script:DotEnvCache = $null
function Get-RepoDotEnv {
  <#
    `<repo>/.env` thành bảng băm — CHỈ khi `studio.local.json: mode = embedded`, cùng luật
    với `studio_paths.env_file()`: chế độ `separate` không bao giờ tự nạp một file lạ trong
    repo. Định dạng tối giản `TEN=giá trị`, bỏ dòng `#`, bỏ `export `, gỡ một lớp nháy.
  #>
  if ($null -ne $script:DotEnvCache) { return $script:DotEnvCache }
  $h = @{}
  $lc = Get-StudioLocal
  if ($lc -and ([string]$lc.mode) -eq 'embedded') {
    $f = Join-Path $script:RepoRoot '.env'
    if (Test-Path -LiteralPath $f -PathType Leaf) {
      foreach ($dong in (Get-Content -LiteralPath $f -Encoding UTF8)) {
        $d = ([string]$dong).Trim()
        if (-not $d -or $d.StartsWith('#') -or -not $d.Contains('=')) { continue }
        if ($d.StartsWith('export ')) { $d = $d.Substring(7) }
        $i = $d.IndexOf('=')
        $ten = $d.Substring(0, $i).Trim(); $gia = $d.Substring($i + 1).Trim()
        if ($gia.Length -ge 2 -and $gia[0] -eq $gia[$gia.Length - 1] -and ($gia[0] -eq '"' -or $gia[0] -eq "'")) {
          $gia = $gia.Substring(1, $gia.Length - 2)
        }
        if ($ten) { $h[$ten] = $gia }
      }
    }
  }
  $script:DotEnvCache = $h
  return $h
}

function Get-EnvVar {
  <#
    Đọc một biến cấu hình. Thứ tự: tiến trình -> (Windows) REGISTRY phạm vi User
    -> `<repo>/.env` (chỉ embedded, trừ khi gọi với -NoDotEnv).

    Vì sao có nấc registry: biến được `setx` ở phạm vi User; tiến trình khởi động TRƯỚC lần
    `setx` đó không có biến, và khi đó mọi nấc sau sẽ lặng lẽ rơi xuống đường lùi.
    macOS: không có registry; biến đến từ plist launchd hoặc `<repo>/.env`.
    Đây là chỗ DUY NHẤT được đọc registry — cổng `test_runners_portable` giữ điều đó.
  #>
  param([Parameter(Mandatory)][string]$Name, [switch]$NoDotEnv)
  $v = [Environment]::GetEnvironmentVariable($Name)
  if (-not $v -and $env:OS -eq 'Windows_NT') { $v = [Environment]::GetEnvironmentVariable($Name, 'User') }
  if (-not $v -and -not $NoDotEnv) {
    $e = Get-RepoDotEnv
    if ($e.ContainsKey($Name)) { $v = [string]$e[$Name] }
  }
  return $v
}

function Test-IsPathValue {
  # Giá trị trông như ĐƯỜNG DẪN (tuyệt đối, `~`, ổ đĩa Windows) — cùng luật `studio_paths.la_duong_dan`.
  param([string]$V)
  if (-not $V) { return $false }
  $t = $V.Trim()
  return ($t.StartsWith('/') -or $t.StartsWith('~') -or ($t -match '^[A-Za-z]:[\\/]'))
}

function Find-SiblingRepo {
  # Bản clone `<Package>` cùng thư mục cha (nhận bằng `pyproject.toml: name`) -> đường, hoặc $null.
  param([Parameter(Mandatory)][string]$Package)
  if (-not $script:RepoRoot) { return $null }
  $cha = Split-Path $script:RepoRoot -Parent
  if (-not $cha -or -not (Test-Path -LiteralPath $cha)) { return $null }
  $mau = '(?m)^\s*name\s*=\s*["' + "'" + ']' + [regex]::Escape($Package) + '["' + "'" + ']'
  $ung = @(Join-Path $cha $Package)
  $ung += @(Get-ChildItem -LiteralPath $cha -Directory -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -ne $Package -and -not $_.Name.StartsWith('.') } |
    Sort-Object Name | ForEach-Object { $_.FullName })
  $goc = [System.IO.Path]::GetFullPath($script:RepoRoot)
  foreach ($d in $ung) {
    if ([System.IO.Path]::GetFullPath($d) -eq $goc) { continue }
    $pp = Join-Path $d 'pyproject.toml'
    if (-not (Test-Path -LiteralPath $pp -PathType Leaf)) { continue }
    $noi = ''
    try { $noi = Get-Content -LiteralPath $pp -Raw -Encoding UTF8 } catch { continue }
    if ($noi -match $mau) { return $d }
  }
  return $null
}

function Test-TenNhung {
  <#
    BẢN SONG SINH của `studio_paths._la_ten_nhung`: `station_path` của một bản cài EMBEDDED chỉ là
    TÊN thư mục nhúng tương đối (`workspace` do bộ cài cũ ghi, `workspaces` do bộ cài mới ghi)
    thì KHÔNG được tin — đi qua định nghĩa "có thật" chung (`workspaces` là thư mục, hoặc
    `workspace` cũ mang CHANNELS.md). `separate` hoặc đường khác giữ nguyên.
  #>
  param($Sp, $Lc)
  # So SÁNH ĐÚNG CHỮ (-cne/-ceq) và chuẩn hoá đường tương đối như `os.path.normpath` bên Python
  # (bỏ `.`, gập `..`, bỏ dấu phân cách thừa): `Workspace`, `mode: Embedded`, `x/../workspace`
  # phải cho CÙNG kết quả ở hai ngôn ngữ.
  if (-not $Lc -or ([string]$Lc.mode).Trim() -cne 'embedded') { return $false }
  $s = ([string]$Sp).Trim().Replace('\', '/')
  if ([System.IO.Path]::IsPathRooted($s) -or $s.StartsWith('~')) { return $false }
  $parts = New-Object System.Collections.Generic.List[string]
  foreach ($p in $s.Split('/')) {
    if ($p -eq '' -or $p -eq '.') { continue }
    if ($p -eq '..') {
      if ($parts.Count -gt 0 -and $parts[$parts.Count - 1] -cne '..') { $parts.RemoveAt($parts.Count - 1) }
      else { $parts.Add('..') }
    } else { $parts.Add($p) }
  }
  $n = $parts -join '/'
  return ($n -ceq 'workspace' -or $n -ceq 'workspaces')
}

function Get-StationRoot {
  # C?ng b? ch?n v?i run.ps1. Config tr? v?o chi?n d?ch v? ???c ki?m c?ng kho.
  $py = Find-Python -Repo $script:RepoRoot -RuntimeRoot (Get-OpcosRuntimeRoot)
  if (-not $py) { throw 'Get-StationRoot: can Python 3.10+ de kiem kho kenh.' }
  $guard = Join-Path $script:EngineDir 'station_target.py'
  $options = @('--json')
  if ($script:StationHint) { $options += @('--snapshot', $script:StationHint) }
  if ($script:RepoRoot) {
    $repoGuard = Join-Path (Join-Path (Join-Path $script:RepoRoot 'scripts') 'lib') 'station_target.py'
    if (Test-Path -LiteralPath $repoGuard -PathType Leaf) { $guard = $repoGuard }
  } else {
    $options += @('--engine', $script:EngineDir)
  }
  if (-not (Test-Path -LiteralPath $guard -PathType Leaf)) {
    throw 'Get-StationRoot: thieu station_target.py. Dat MARKETING_STUDIO_HOME toi repo marketing.'
  }
  $choose = {
    $ErrorActionPreference = 'Continue'
    & $py -I -B $guard @args
  }
  $checked = & $choose @options --defer-local | Select-Object -Last 1
  # Mã 4 yêu cầu tra cài đặt cũ khi chiến dịch và biến tiến trình chưa chọn kho.
  if ($LASTEXITCODE -eq 4) {
    $local = Get-EnvVar 'MARKETING_STUDIO_DATA'
    if ($script:RepoRoot) {
      $lc = Get-StudioLocal
      if ($lc -and $lc.mode -eq 'embedded') { $options += '--embedded' }
      if (-not $local -and $lc -and $lc.station_path -and -not (Test-TenNhung $lc.station_path $lc)) {
        $local = Resolve-Home ([string]$lc.station_path)
        if (-not [System.IO.Path]::IsPathRooted($local)) { $local = Join-Path $script:RepoRoot $local }
      }
      $moi = Join-Path $script:RepoRoot 'workspaces'
      $cu = Join-Path $script:RepoRoot 'workspace'
      if (Test-Path -LiteralPath $moi -PathType Container) { $options += @('--fallback', $moi) }
      elseif (Test-Path -LiteralPath (Join-Path $cu 'CHANNELS.md') -PathType Leaf) {
        $options += @('--fallback', $cu)
      }
    }
    if ($local) { $options += @('--local', $local) }
    $checked = & $choose @options | Select-Object -Last 1
  }
  if ($LASTEXITCODE -eq 3) {
    throw 'Get-StationRoot: chua co kho kenh de chay. Co du lieu cu o noi khac? Dung --station <duong>.'
  }
  if ($LASTEXITCODE -ne 0 -or -not $checked) { throw 'Get-StationRoot: kho kenh khong qua kiem tra dich.' }
  $location = $checked | ConvertFrom-Json -ErrorAction Stop
  $script:CampaignChannel = $location.channel
  return $location.store
}

function Test-AbsoluteStationPath {
  param([string]$Path)
  if ([System.IO.Path]::DirectorySeparatorChar -eq '\') {
    return ($Path -match '^(?:[A-Za-z]:[\\/]|[\\/]{2}[^\\/]+[\\/][^\\/]+)')
  }
  return $Path.StartsWith('/')
}

function Get-DeclaredExternalStationValues {
  return @{
    VOICE_STATION = Get-EnvVar 'VOICE_STATION'
    OMNIVOICE_DIR = Get-EnvVar 'OMNIVOICE_DIR'
    VIDEO_STATION = Get-EnvVar 'VIDEO_STATION'
    VIDEO_ROOT = Get-EnvVar 'VIDEO_ROOT'
  }
}

function Get-ExternalStations {
  param([hashtable]$Values)
  if (-not $script:RepoRoot) {
    # Bản runner cũ chép vào trạm chỉ có các biến khai tại chỗ.
    $legacy = @{ voice = $null; video = $null }
    foreach ($kind in @('voice', 'video')) {
      $names = if ($kind -eq 'voice') { @('VOICE_STATION', 'OMNIVOICE_DIR') } else { @('VIDEO_STATION', 'VIDEO_ROOT') }
      foreach ($name in $names) {
        $raw = ([string]$values[$name]).Trim()
        if (-not $raw) { continue }
        $path = Resolve-Home $raw
        if (-not (Test-AbsoluteStationPath $path)) { throw "$name phai la duong tuyet doi." }
        $path = [System.IO.Path]::GetFullPath($path)
        $legacy[$kind] = if ($name -eq 'OMNIVOICE_DIR') { Split-Path $path -Parent } else { $path }
        break
      }
      if (-not $legacy[$kind] -and ($env:OPCOS_ROOT -or $env:OPCOS_WORKSPACES)) {
        throw "Khong the phan giai tram $kind qua OpcOS: dat MARKETING_STUDIO_HOME toi repo."
      }
    }
    return [pscustomobject]$legacy
  }
  $resolver = Join-Path $script:RepoRoot 'scripts/lib/studio_paths.py'
  if (-not (Test-Path -LiteralPath $resolver -PathType Leaf)) {
    throw 'Thieu scripts/lib/studio_paths.py. Dat MARKETING_STUDIO_HOME toi repo day du.'
  }
  $python = Find-Python -Repo $script:RepoRoot -RuntimeRoot (Get-OpcosRuntimeRoot)
  if (-not $python) { throw 'Can Python 3.10+ de phan giai tram giong/video.' }
  $OutputEncoding = New-Object System.Text.UTF8Encoding($false)
  $ErrorActionPreference = 'Continue'
  $result = @($values | ConvertTo-Json -Compress | & $python -B $resolver --external-stations $script:RepoRoot 2>&1)
  if ($LASTEXITCODE -ne 0) { throw ("studio_paths.py: " + ($result -join ' ')) }
  $stations = ($result -join "`n") | ConvertFrom-Json -ErrorAction Stop
  foreach ($path in @($stations.voice, $stations.video)) {
    if ($path -and -not (Test-AbsoluteStationPath $path)) {
      throw 'studio_paths.py phai tra duong tram tuyet doi.'
    }
  }
  return $stations
}

function Get-BgmDir {
  <#
    Thư viện nhạc nền (ÂM THANH => trạm giọng, DN4). Thứ tự:
      VOICE_BGM_DIR (ép tường minh) -> `station.json: bgm_dir` của trạm giọng (tương đối theo trạm,
      hợp đồng 1.1.0: `music/library`) -> `<trạm giọng>/music/library` -> (cũ, trạm chưa dời)
      `<trạm video>/assets/news-bgm`. Chỉ nhận thư mục CÓ SẴN trên đĩa; cái nào cũng vắng ->
      '' kèm WARN nêu tên biến. Nhạc nền là tuỳ chọn nên KHÔNG dừng pipeline — dừng sẽ làm hỏng
      video đã lên lịch.
  #>
  $v = Get-EnvVar 'VOICE_BGM_DIR'
  if ($v) { return (Resolve-Home $v) }
  $vs = $script:VoiceStation
  if ($vs) {
    $j = Read-JsonFile (Join-Path $vs 'station.json')
    $rel = if ($j -and $j.bgm_dir) { [string]$j.bgm_dir } else { 'music/library' }
    $p = if ([System.IO.Path]::IsPathRooted($rel)) { $rel } else { Join-Path $vs $rel }
    if (Test-Path -LiteralPath $p -PathType Container) { return $p }
    $p = [System.IO.Path]::Combine($vs, 'music', 'library')
    if (Test-Path -LiteralPath $p -PathType Container) { return $p }
  }
  if ($script:VideoStation) {
    $cu = [System.IO.Path]::Combine($script:VideoStation, 'assets', 'news-bgm')
    if (Test-Path -LiteralPath $cu -PathType Container) {
      Write-Host ('WARN: nhac nen o cay cu ' + $cu + ' (tram chua doi sang <tram giong>/music/library).')
    }
    return $cu
  }
  Write-Host 'WARN: khong co nhac nen - dat VOICE_BGM_DIR, VOICE_STATION (tram giong) hoac VIDEO_STATION (tram video, cay cu). Video van dung, khong nhac.'
  return ''
}

function Find-Python {
  # CHÉP NGUYÊN giữa các .ps1 của repo (PS 5.1 không có module chung); cổng
  # tests/test_ps1_portable.py giữ mọi bản giống hệt nhau. Thứ tự dò:
  #   MARKETING_STUDIO_PY -> venv runtime (nếu có) -> <repo>/.venv -> python -> python3 -> py
  # Mỗi ứng viên phải CHẠY được và tự khai là Python 3.10+: trên Windows `python3` có
  # thể là stub của Microsoft Store — Get-Command thấy, chạy thì hỏng.
  param([string]$Repo, [string]$RuntimeRoot)
  $chay = {
    param([string]$exe)
    # Chuyen huong luong loi cua LENH NGOAI duoi `Stop`: PS 5.1 boc tung dong stderr thanh
    # NativeCommandError, va dong DAU TIEN da la loi ket thuc. Mot Python CHAY DUOC nhung
    # in canh bao luc khoi dong (wrapper .cmd, shim pyenv/conda, mot .pth in ra) bi loai
    # OAN -> exit 2; pwsh 7 thi khong -> cung mot file, hai hanh vi (review P1, N1).
    # Ha ve `Continue` trong chinh scriptblock nay: goi bang `&` nen bien la CUC BO, khong
    # ro ri ra ngoai. Ket qua that van doc tu $LASTEXITCODE — noi loi la te hon chet.
    # Test: tests/test_find_python.py
    $ErrorActionPreference = 'Continue'
    try {
      $ra = @(& $exe -c 'import sys;print(sys.version_info[:2])' 2>$null)
      if ($LASTEXITCODE -ne 0) { return $false }
      # Dong CUOI chu khong phai ca stdout: `[string](@(...))` noi moi dong bang dau cach,
      # nen mot loi chao in truoc dong phien ban lam regex neo truot.
      $v = ''
      foreach ($d in $ra) { $t = ([string]$d).Trim(); if ($t) { $v = $t } }
      $m = [regex]::Match($v, '^\((\d+), (\d+)\)$')
      return ($m.Success -and [int]$m.Groups[1].Value -eq 3 -and [int]$m.Groups[2].Value -ge 10)
    } catch { return $false }
  }
  if ($env:MARKETING_STUDIO_PY) {
    $explicit = $env:MARKETING_STUDIO_PY
    if (Test-Path -LiteralPath $explicit -PathType Leaf) {
      $explicit = (Get-Item -LiteralPath $explicit).FullName
    } else {
      $command = Get-Command -Name $explicit -CommandType Application -ErrorAction SilentlyContinue |
        Select-Object -First 1
      $explicit = if ($command) { $command.Path }
    }
    if ($explicit -and (& $chay $explicit)) { return $explicit }
    Write-Host 'Find-Python: MARKETING_STUDIO_PY khong chay duoc Python 3.10+ -> DUNG.'
    return $null
  }
  $ung = @()
  $anchor = if ($RuntimeRoot) { [System.IO.Path]::GetPathRoot($RuntimeRoot) }
  $onWindows = [System.IO.Path]::DirectorySeparatorChar -eq [char]92
  if ($anchor -and (-not $onWindows -or $anchor.Length -gt 2)) {
    # Runtime do OpcOS quản lý. Chỉ đi qua các thành phần thật bên dưới gốc, kể
    # cả khi người quản trị chọn một junction làm chính gốc runtime.
    $parts = @('venvs', 'agent-marketing-team', 'bin', 'python')
    if ($onWindows) {
      $parts = @('venvs', 'agent-marketing-team', 'Scripts', ('python.' + 'exe'))
    }
    $item = Get-Item -LiteralPath $RuntimeRoot -Force -ErrorAction SilentlyContinue
    foreach ($part in $parts) {
      if (-not $item -or -not $item.PSIsContainer) { $item = $null; break }
      $item = Get-Item -LiteralPath (Join-Path $item.FullName $part) -Force -ErrorAction SilentlyContinue
      if ($item -and ($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint)) {
        $item = $null
        break
      }
    }
    if ($item -and -not $item.PSIsContainer -and (& $chay $item.FullName)) { return $item.FullName }
  }
  if ($Repo) {
    foreach ($con in @('Scripts', 'bin')) {
      $thu = Join-Path (Join-Path $Repo '.venv') $con
      if (Test-Path -LiteralPath $thu -PathType Container) {
        $ung += @(Get-ChildItem -LiteralPath $thu -Filter 'python*' -File -ErrorAction SilentlyContinue |
          Where-Object { $_.BaseName -eq 'python' -or $_.BaseName -eq 'python3' } |
          Sort-Object Name | ForEach-Object { $_.FullName })
      }
    }
  }
  foreach ($name in @('python', 'python3', 'py')) {
    $cmd = Get-Command -Name $name -CommandType Application -ErrorAction SilentlyContinue |
      Select-Object -First 1
    if ($cmd) { $ung += $cmd.Path }
  }
  foreach ($u in $ung) {
    if (& $chay $u) { return $u }
  }
  Write-Host 'Find-Python: khong thay Python 3.10+ (MARKETING_STUDIO_PY, venv runtime, .venv, python, python3, py) -> DUNG.'
  return $null
}

function Get-VenvPythonFiles {
  <#
    Trình thông dịch trong một venv, hai OS: `<venv>/Scripts/*` (Windows) rồi `<venv>/bin/*`
    (macOS/Linux), chỉ tên gốc `python`/`python3`. Không viết đuôi file: tên chương trình
    khác nhau giữa hai OS, còn tên gốc thì không.
  #>
  param([string]$Venv)
  $ra = @()
  if (-not $Venv) { return $ra }
  foreach ($con in @('Scripts', 'bin')) {
    $d = Join-Path $Venv $con
    if (Test-Path -LiteralPath $d) {
      $ra += @(Get-ChildItem -LiteralPath $d -File -ErrorAction SilentlyContinue |
        Where-Object { $_.BaseName -match '^python3?$' } |
        Sort-Object Name | ForEach-Object { $_.FullName })
    }
  }
  return $ra
}

function Get-MarketingOpcosRoot {
  $root = ([string]$env:OPCOS_ROOT).Trim()
  if ($root) { return (Resolve-Home $root) }
  if ($env:OPCOS_WORKSPACES) {
    $wsRoot = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath(
      (Resolve-Home $env:OPCOS_WORKSPACES.Trim()))
    return (Split-Path -LiteralPath $wsRoot)
  }
  $nha = Join-Path $HOME 'OpcOS'
  if (Test-Path -LiteralPath (Join-Path $nha 'system') -PathType Container) { return $nha }
  return $null
}

function Get-OpcosRuntimeRoot {
  <#
    Gốc runtime R của OpcOS (hợp đồng `runtime-resource-v1`), hoặc $null khi máy không có OpcOS
    (`RT_NO_OPCOS` — KHÔNG phải lỗi, người gọi dùng đường cũ). Cùng `studio_paths.runtime_root`:

        $OPCOS_RUNTIME -> $OPCOS_ROOT/runtime -> (`~/OpcOS/paths.json` có => `~/OpcOS/runtime`) -> $null

    CỐ Ý chỉ đọc biến của TIẾN TRÌNH, không qua `Get-EnvVar` (registry User, `<repo>/.env`): `OPCOS_*` do máy
    cấp chứ không phải cấu hình của repo; máy có OpcOS luôn có `paths.json` nên nấc cuối bù cho tiến trình
    khởi động trước lần `setx`. Biến rỗng/khoảng trắng coi như chưa đặt. Không tạo gì.
  #>
  $rt = ([Environment]::GetEnvironmentVariable('OPCOS_RUNTIME') + '').Trim()
  if ($rt) { return $rt }
  $goc = Get-MarketingOpcosRoot
  if ($goc) { return (Join-Path $goc 'runtime') }
  if ($HOME) {
    $nha = Join-Path $HOME 'OpcOS'
    if (Test-Path -LiteralPath (Join-Path $nha 'paths.json') -PathType Leaf) { return (Join-Path $nha 'runtime') }
  }
  return $null
}

function Get-RuntimeResource {
  <#
    `R/<category>/<repoKey>/<resourceKey>` hoặc $null khi máy không có R (cùng `studio_paths.runtime_resource`).
    Khoá sai NÉM `RT_BAD_KEY ...` — kiểm TRƯỚC khi tìm R. Không kiểm tồn tại: chỗ gọi tự `Test-Path`.
  #>
  param([string]$Category, [string]$RepoKey, [string]$ResourceKey)
  $loai = @('mcp', 'engines', 'tools', 'venvs', 'scripts', 'bin', 'maintenance', 'state', 'logs', 'cache', 'backups', '_archive')
  if ($loai -cnotcontains $Category) { throw ("RT_BAD_KEY category '$Category': khong thuoc 12 category cua runtime-layout-v2") }
  foreach ($k in @(@('repoKey', $RepoKey), @('resourceKey', $ResourceKey))) {
    $v = [string]$k[1]
    if ($v -cnotmatch '^[a-z0-9][a-z0-9-]*$' -or $v.Length -gt 64 -or $v -match '^(?i:con|prn|aux|nul|com[1-9]|lpt[1-9])(\..*)?$') {
      throw ("RT_BAD_KEY " + $k[0] + " '$v': phai khop ^[a-z0-9][a-z0-9-]*$, dai <= 64, khong phai ten danh rieng cua Windows")
    }
  }
  if ($RepoKey -ceq 'shared') { throw "RT_BAD_KEY repoKey 'shared': danh rieng cho tai nguyen dung chung" }
  $goc = Get-OpcosRuntimeRoot
  if (-not $goc) { return $null }
  return (Join-Path (Join-Path (Join-Path $goc $Category) $RepoKey) $ResourceKey)
}

function Find-OmniVoicePython {
  <#
    Python CỦA TRẠM GIỌNG — không phải python hệ thống. Nó là cái duy nhất có
    `voice_studio`/`video_studio`/torch và các gói của `requirements-runners.txt`.

    Thứ tự (cùng `scripts/lib/voice.py: python_exe_source`): OMNIVOICE_PY -> `station.json: venv`
    của trạm giọng (tuyệt đối dùng nguyên) -> `R/venvs/agent-voice-studio/omnivoice` (máy có OpcOS,
    `Get-RuntimeResource`) -> `<trạm giọng>/omnivoice/.venv` -> `.venv` của repo anh em
    `agent-video-studio`, rồi `agent-voice-studio` (bố cục "giọng cài chung venv video").
    Máy không có OpcOS: nấc runtime vắng, thứ tự cũ nguyên vẹn.

    FAIL-CLOSED: không tìm ra thì NÉM, kèm tên biến cần đặt. Đường lùi về `python` trần ở
    đây là kiểu hỏng đắt nhất — pipeline chạy tiếp 10 phút rồi chết ở `import torch`.
  #>
  param([string]$VoiceStation)
  if (-not $VoiceStation) { $VoiceStation = $script:VoiceStation }
  $thu = @()
  $bien = Get-EnvVar 'OMNIVOICE_PY'
  if ($bien) { $thu += (Resolve-Home $bien) }
  if ($VoiceStation) {
    $j = Read-JsonFile (Join-Path $VoiceStation 'station.json')
    if ($j -and $j.venv) {
      $v = Resolve-Home ([string]$j.venv)
      if (-not [System.IO.Path]::IsPathRooted($v)) { $v = Join-Path $VoiceStation $v }
      $thu += @(Get-VenvPythonFiles $v)
    }
  }
  $rt = Get-RuntimeResource 'venvs' 'agent-voice-studio' 'omnivoice'
  if ($rt) { $thu += @(Get-VenvPythonFiles $rt) }
  if ($VoiceStation) {
    $thu += @(Get-VenvPythonFiles (Join-Path (Join-Path $VoiceStation 'omnivoice') '.venv'))
  }
  foreach ($ten in @('agent-video-studio', 'agent-voice-studio')) {
    $r = Find-SiblingRepo $ten
    if ($r) { $thu += @(Get-VenvPythonFiles (Join-Path $r '.venv')) }
  }
  foreach ($t in $thu) { if ($t -and (Test-Path $t -PathType Leaf)) { return $t } }
  throw ("Find-OmniVoicePython: khong thay python cua tram giong. Da thu: " +
         (($thu | Where-Object { $_ }) -join ' | ') + ". Dat OMNIVOICE_PY hoac VOICE_STATION.")
}

function Find-Ffmpeg {
  <#
    ffmpeg: FFMPEG_DIR -> PATH. Trả về đường CHẠY ĐƯỢC để gọi bằng `& (Find-Ffmpeg)`.
    Không qua `cmd /c` (chỉ có trên Windows, và che mã thoát thật sau đường ống).
  #>
  $dir = Get-EnvVar 'FFMPEG_DIR'
  if ($dir) {
    $f = @(Get-ChildItem -LiteralPath (Resolve-Home $dir) -File -ErrorAction SilentlyContinue |
      Where-Object { $_.BaseName -eq 'ffmpeg' } | Sort-Object Name)
    if ($f.Count -gt 0) { return $f[0].FullName }
  }
  $c = Get-Command 'ffmpeg' -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
  if ($c) { return $c.Source }
  throw "Find-Ffmpeg: khong thay ffmpeg (FFMPEG_DIR hoac PATH)."
}

function Find-Last30Days {
  <#
    Script nghiên cứu `last30days` (plugin Claude). Thứ tự:
      L30_SCRIPT -> `<CLAUDE_CONFIG_DIR | ~/.claude>/plugins/marketplaces/*/skills/last30days/
      scripts/last30days.py` -> `.../plugins/cache/*/last30days/<bản mới nhất>/skills/...`.
    Không thấy -> $null; runner DỪNG trước `claude -p` và nêu tên biến L30_SCRIPT.
    Cài plugin là việc của lớp cài đặt máy; repo này chỉ TÌM và KIỂM (`doctor`).
  #>
  $v = Get-EnvVar 'L30_SCRIPT'
  if ($v) { return (Resolve-Home $v) }
  $goc = Get-EnvVar 'CLAUDE_CONFIG_DIR'
  if ($goc) { $goc = Resolve-Home $goc } else { $goc = Join-Path $HOME '.claude' }
  $plug = Join-Path $goc 'plugins'
  $duoi = Join-Path 'skills' (Join-Path 'last30days' (Join-Path 'scripts' 'last30days.py'))
  $mk = Join-Path $plug 'marketplaces'
  if (Test-Path -LiteralPath $mk) {
    foreach ($d in (Get-ChildItem -LiteralPath $mk -Directory -ErrorAction SilentlyContinue | Sort-Object Name)) {
      $p = Join-Path $d.FullName $duoi
      if (Test-Path -LiteralPath $p -PathType Leaf) { return $p }
    }
  }
  $ca = Join-Path $plug 'cache'
  if (Test-Path -LiteralPath $ca) {
    $ds = @()
    foreach ($d in (Get-ChildItem -LiteralPath $ca -Directory -ErrorAction SilentlyContinue)) {
      $l = Join-Path $d.FullName 'last30days'
      if (-not (Test-Path -LiteralPath $l)) { continue }
      foreach ($b in (Get-ChildItem -LiteralPath $l -Directory -ErrorAction SilentlyContinue)) {
        $p = Join-Path $b.FullName $duoi
        if (Test-Path -LiteralPath $p -PathType Leaf) {
          $ver = $null; try { $ver = [version]$b.Name } catch { $ver = [version]'0.0' }
          $ds += [pscustomobject]@{ ver = $ver; path = $p }
        }
      }
    }
    $moi = $ds | Sort-Object ver -Descending | Select-Object -First 1
    if ($moi) { return $moi.path }
  }
  return $null
}

function Get-BgmCatalog {
  <#
    Thư viện nhạc nền (`bgm-library.json` + `<style>.mp3`) -> @{ dir; lib; available;
    missing; text }. `text` là danh sách đưa cho AI chọn — CHỈ gồm style CÓ mp3: để AI chọn
    một style không có file là để engine giọng ném `FileNotFoundError` ở bước dựng, sau khi
    đã tốn `claude -p` và TTS. Style thiếu mp3 nằm ở `missing` để runner báo WARN.
  #>
  param([string]$Dir)
  $r = [pscustomobject]@{ dir = $Dir; lib = $null; available = @(); missing = @(); text = '' }
  if (-not $Dir) { return $r }
  $r.lib = Read-JsonFile (Join-Path $Dir 'bgm-library.json')
  if (-not $r.lib) { return $r }
  $co = @(); $thieu = @(); $dong = @()
  foreach ($s in @($r.lib.styles)) {
    if (-not $s -or -not $s.name) { continue }
    $ten = [string]$s.name
    if (Test-Path -LiteralPath (Join-Path $Dir ($ten + '.mp3')) -PathType Leaf) {
      $co += $ten
      $dong += "- $($s.name) (BPM $($s.bpm), $($s.mood)): $($s.use)"
    } else { $thieu += $ten }
  }
  $r.available = $co; $r.missing = $thieu; $r.text = ($dong -join "`n")
  return $r
}

function Resolve-ForcedBgm {
  <#
    Khoá `bgm` của cấu hình: vắng/null = AI chọn · "" = TẮT · tên style/đường file = ÉP.
    -> @{ forced; path; ok }. Ép mà không ra file -> ok=$false: runner DỪNG trước `claude -p`
    (kiểm sớm, rẻ) thay vì tắt nhạc im lặng hay chết ở bước dựng.
  #>
  param($Cfg, [string]$Dir, [string]$BrandDir)
  $r = [pscustomobject]@{ forced = $false; path = ''; ok = $true }
  if (-not $Cfg -or $null -eq $Cfg.bgm) { return $r }
  $r.forced = $true
  $b = [string]$Cfg.bgm
  if (-not $b) { return $r }
  $ung = @()
  if ($Dir) { $ung += (Join-Path $Dir ($b + '.mp3')) }
  if ($BrandDir) { $ung += (Join-Path $BrandDir $b) }
  $ung += (Resolve-Home $b)
  foreach ($u in $ung) { if ($u -and (Test-Path -LiteralPath $u -PathType Leaf)) { $r.path = $u; return $r } }
  $r.ok = $false
  return $r
}

function Read-BgmPick {
  # Trường `bgm` AI ghi trong JSON của lượt chạy. Không đọc được -> '' (không phải lỗi).
  param([string]$JsonPath)
  try { return [string]((Get-Content -LiteralPath $JsonPath -Raw -Encoding UTF8 | ConvertFrom-Json).bgm) } catch { return '' }
}

function Select-Bgm {
  <#
    -> đường mp3 sẽ trộn, hoặc '' (tắt nhạc). Ép (Resolve-ForcedBgm) thắng. Không ép: lựa
    chọn của AI nếu style đó CÓ mp3 -> `default` của thư viện nếu có mp3 -> style có mp3 đầu
    tiên -> tắt. Không bao giờ trả một style thiếu file.
  #>
  param($Forced, $Catalog, [string]$Pick)
  if ($Forced -and $Forced.forced) { return [string]$Forced.path }
  $names = @($Catalog.available)
  if (-not ($Pick -and ($names -contains $Pick))) {
    $Pick = ''
    if ($Catalog.lib -and ($names -contains [string]$Catalog.lib.default)) { $Pick = [string]$Catalog.lib.default }
    elseif ($names.Count -gt 0) { $Pick = [string]$names[0] }
  }
  if ($Pick) { return (Join-Path $Catalog.dir ($Pick + '.mp3')) }
  return ''
}

function Get-GitAuthorArgs {
  <#
    Đối số `-c` cho commit của bot vào repo web. Danh tính KHÔNG viết trong mã (repo public):
      · `git_author` (channel.yml brand / campaign.md) dạng "Tên <email>" -> dùng nguyên;
      · không khai -> tên "<site_name> Bot" và email = danh tính git của máy (không ép).
  #>
  param($Cfg)
  $ga = if ($Cfg) { [string]$Cfg.git_author } else { '' }
  $m = [regex]::Match($ga, '^\s*(.+?)\s*<([^<>\s]+)>\s*$')
  if ($m.Success) { return @('-c', ('user.name=' + $m.Groups[1].Value), '-c', ('user.email=' + $m.Groups[2].Value)) }
  $ten = if ($Cfg -and $Cfg.site_name) { ([string]$Cfg.site_name) + ' Bot' } else { 'Studio Bot' }
  return @('-c', ('user.name=' + $ten))
}

# ── Biến dùng chung, tính MỘT lần khi runner dot-source file này ─────────────
# `$script:` trong file được dot-source = phạm vi script của NGƯỜI GỌI, nên runner thấy
# chúng dưới tên trần `$Station`, `$Engine`, `$VoiceStation`, `$VideoStation`.
#
# `$Engine` = thư mục CODE của runner (chính thư mục chứa file này), KHÔNG phải
# `<trạm>/engine`. PowerShell không phân biệt hoa thường: runner đặt `$engine = $PSScriptRoot`
# rồi dot-source file này, nên gán `$script:Engine` ở đây là GHI ĐÈ biến của runner. Trỏ nó
# về trạm thì bản runner trong repo sẽ âm thầm gọi script của bản cũ trong trạm.
$script:Engine       = $script:EngineDir
# Chụp khai báo trước khi phân giải. Lịch chỉ lưu bản chụp này.
$script:DeclaredExternalStations = Get-DeclaredExternalStationValues
if (-not $DeferStationPaths) {
  $script:Station      = Get-StationRoot
  $externalStations = Get-ExternalStations -Values $script:DeclaredExternalStations
  $script:VoiceStation = $externalStations.voice
  $script:VideoStation = $externalStations.video
  # Ghi nguồn của hai biến chuẩn theo đúng giá trị sẽ chuyển cho tiến trình con.
  # Đường suy ra từ tên biến cũ cũng chỉ là giá trị dẫn xuất của biến chuẩn.
  $previousAutoStations = $null
  $autoStationMarker = $env:MARKETING_AUTO_STATIONS
  # PowerShell 5.1 có thể đọc biến rỗng kế thừa thành $null qua $env:.
  $hasAutoStationMarker = $null -ne $autoStationMarker -or (
    [IO.Path]::DirectorySeparatorChar -eq '\' -and
    [Environment]::GetEnvironmentVariables().Keys -contains 'MARKETING_AUTO_STATIONS'
  )
  $canUpdateAutoStations = $true
  if ($hasAutoStationMarker) {
    try {
      $previousAutoStations = $autoStationMarker | ConvertFrom-Json -ErrorAction Stop
      # PowerShell có thể lấy phần tử duy nhất của mảng làm kết quả.
      if ($autoStationMarker -notmatch '^\s*\{' -or $previousAutoStations -isnot [pscustomobject]) {
        throw 'Expected a JSON object.'
      }
    } catch {
      $canUpdateAutoStations = $false
      Write-Warning 'MARKETING_AUTO_STATIONS khong phai JSON object hop le. Giu nguyen dau cu de lich phat hien.' -WarningAction Continue
    }
  }
  if ($canUpdateAutoStations) {
    $autoStations = @{}
    $resolvedStations = @{ VOICE_STATION = $script:VoiceStation; VIDEO_STATION = $script:VideoStation }
    foreach ($name in $resolvedStations.Keys) {
      $current = [Environment]::GetEnvironmentVariable($name)
      $wasAuto = $current -and [string]::Equals($current, $previousAutoStations.$name, [StringComparison]::Ordinal)
      $declaredValue = ([string]$script:DeclaredExternalStations[$name]).Trim()
      if ($resolvedStations[$name] -and ($wasAuto -or -not $declaredValue)) {
        $autoStations[$name] = $resolvedStations[$name]
      }
    }
  }
  # Tiến trình con dùng đúng trạm đã phân giải ở đây.
  if ($script:VoiceStation) { $env:VOICE_STATION = $script:VoiceStation }
  if ($script:VideoStation) { $env:VIDEO_STATION = $script:VideoStation }
  if ($canUpdateAutoStations) {
    $env:MARKETING_AUTO_STATIONS = if ($autoStations.Count) { $autoStations | ConvertTo-Json -Compress }
  }
}

function Get-BrandDir {
  param([Parameter(Mandatory)][string]$Brand, [string]$Config = '')

  $tram = if ($script:Station) { $script:Station } else { Get-StationRoot }
  if ($script:CampaignChannel) {
    if (-not (Test-Path -LiteralPath $script:CampaignChannel -PathType Container)) {
      throw 'Get-BrandDir: khong thay thu muc kenh ngoai da xac minh.'
    }
    $script:BrandSrc = 'NEW'
    return $script:CampaignChannel
  }
  $map  = @{ 'ai' = 'ai-news'; 'data' = 'data-news'; 'repo' = (Join-Path 'ai-news' 'hot-repo') }

  $channel = $map[$Brand]
  if (-not $channel -and $Config) {
    $snapshot = Get-Content -LiteralPath $Config -Raw -Encoding UTF8 | ConvertFrom-Json
    $channel = [string]$snapshot.brand_channel
    if ($channel -notmatch '^[A-Za-z0-9_-]+$') {
      throw "Get-BrandDir: cau hinh thieu brand_channel hop le cho brand '$Brand'."
    }
  }
  if (-not $channel) {
    throw "Get-BrandDir: brand '$Brand' chua duoc khai. Truyen ban chup -Config cho kenh rieng."
  }
  $moi = Join-Path $tram $channel
  if (Test-Path $moi) { $script:BrandSrc = 'NEW'; return $moi }

  # FAIL-CLOSED thay cho đường lùi.
  #
  # Trước 07/09/2026 chỗ này rơi về một thư mục kênh trong engine dùng chung khi không
  # thấy `brand.json`. Hai lý do bỏ:
  #   1. Thư mục lùi ĐÃ KHÔNG CÒN — nội dung kênh dời sang trạm 05/09. Rơi về đó chỉ
  #      tạo ra một đường dẫn chết, rồi runner báo "missing brand.json" ở tận bước sau, xa
  #      chỗ hỏng thật.
  #   2. Tín hiệu là sự tồn tại của `brand.json` — mà chính file đó đang bị gộp vào
  #      `channel.yml` + `brand.md`. Giữ nguyên thì xoá `brand.json` là cả 5 pipeline lặng
  #      lẽ tụt về đường chết.
  #
  # Dừng ngay và nói rõ thiếu gì, tốt hơn chạy tiếp 10 phút rồi hỏng vì lý do khác.
  throw "Get-BrandDir: khong thay thu muc kenh cho brand '$Brand': $moi"
}

function Get-Cfg {
  <#
    Trả về đối tượng cấu hình cho runner. MỘT nơi quyết định đọc từ đâu, 4 runner gọi vào.

    · Có -Config  -> đọc BẢN CHỤP do `campaign_cfg.py` sinh từ `campaign.md`.
    · Không có    -> đọc `brand.json` như trước, KHÔNG đổi một hành vi nào.

    Vì sao an toàn: bản chụp đã được đối chiếu với `brand.json` trên ĐÚNG bộ khoá mà từng
    runner thật sự đọc (14 khoá daily · 11 weekly · 10 repo) — tất cả trùng khớp, kể cả
    hai khoá có đường lùi trong code (`bgm_vol` -> '0.10', `fb_text_post` vắng ≡ $false).
    Nên nhánh -Config là no-op chứng minh được, không phải hy vọng.

    FAIL-CLOSED: khai -Config mà file không có thì DỪNG, tuyệt đối không lặng lẽ quay về
    `brand.json`. Rơi về im lặng nghĩa là người sửa `campaign.md` xong thấy sản phẩm không
    đổi và không hiểu vì sao — kiểu hỏng đắt nhất.
  #>
  param([string]$Config, [Parameter(Mandatory)][string]$BrandDir)

  if ($Config) {
    if (-not (Test-Path $Config)) { throw "Get-Cfg: khong thay ban chup cau hinh: $Config" }
    $script:CfgSrc = 'CONFIG'
    $c = Get-Content $Config -Raw -Encoding UTF8 | ConvertFrom-Json
  } else {
    $bj = Join-Path $BrandDir 'brand.json'
    if (-not (Test-Path $bj)) { throw "Get-Cfg: khong thay $bj" }
    $script:CfgSrc = 'BRAND.JSON'
    $c = Get-Content $bj -Raw -Encoding UTF8 | ConvertFrom-Json
  }
  # Runner đưa `repo` cho Python và git; hai bên đó KHÔNG hiểu `~` hay `${TÊN}`, nên để nguyên
  # là tạo ra một thư mục tên `~` cạnh thư mục hiện hành mà không ai báo.
  # `repo` theo CÙNG luật `studio_paths.duong_repo_web` (bản chụp của `campaign_cfg.py` đã
  # nở sẵn thành đường tuyệt đối; nhánh này phục vụ đường cũ brand.json):
  #   `${TÊN}` -> Get-EnvVar (biến chưa đặt thì DỪNG, nêu tên) · `~` -> thư mục nhà ·
  #   tương đối -> theo THƯ MỤC CHA chứa các repo (cha của bản clone này).
  if ($c.repo -and ([string]$c.repo).Contains('${')) {
    $r = [string]$c.repo
    foreach ($m in [regex]::Matches($r, '\$\{([A-Za-z_][A-Za-z0-9_]*)\}')) {
      $g = Get-EnvVar $m.Groups[1].Value
      if (-not $g) { throw ("Get-Cfg: repo = '" + $r + "' can bien " + $m.Groups[1].Value + " nhung bien chua dat (env hoac <repo>/.env).") }
      $r = $r.Replace($m.Value, $g)
    }
    if ([System.IO.Path]::IsPathRooted($r)) { $r = [System.IO.Path]::GetFullPath($r) }
    $c.repo = $r
  }
  if ($c.repo -and ([string]$c.repo).StartsWith('~')) {
    $c.repo = [System.IO.Path]::GetFullPath((Resolve-Home ([string]$c.repo)))
  }
  if ($c.repo -and -not [System.IO.Path]::IsPathRooted([string]$c.repo)) {
    if (-not $script:RepoRoot) { throw ("Get-Cfg: repo = '" + $c.repo + "' la duong TUONG DOI nhung khong xac dinh duoc repo (dat MARKETING_STUDIO_HOME) - hoac viet duong tuyet doi / `${TEN_BIEN}.") }
    $c.repo = [System.IO.Path]::GetFullPath((Join-Path (Split-Path $script:RepoRoot -Parent) ([string]$c.repo)))
  }
  return $c
}

function Resolve-VoiceProfile {
  <#
    Giọng đọc của MỘT lượt chạy — là CẤU HÌNH, không phải mã (voice-station-restructure DN10).
    Thứ tự: tham số `-Profile` của runner -> `campaign.md: runtime.voice_profile` ->
    `channel.yml: voice_profile` (hai tầng sau do `campaign_cfg.py` ghép sẵn vào bản chụp -Config,
    kèm `voice_profile_source`) -> không khai thì trả tên RỖNG: runner KHÔNG truyền `--profile` và
    `voice-studio` tự dùng profile mặc định của trạm (`station.json: default_profile`).
    Không còn bảng series -> giọng trong mã; đa dạng giọng đến từ marker sắc thái trong kịch bản.
    -> @{ name; source }. Không bao giờ ném: giọng sai thì `voice-studio` trả mã 2 nói rõ tên đó.
  #>
  param([string]$Explicit = '', $Cfg)
  $e = ([string]$Explicit).Trim()
  if ($e) { return [pscustomobject]@{ name = $e; source = 'tham so -Profile' } }
  $v = ''
  if ($Cfg) { $v = ([string]$Cfg.voice_profile).Trim() }
  if ($v) {
    $src = if ($Cfg.voice_profile_source) { [string]$Cfg.voice_profile_source } else { 'campaign.md/channel.yml' }
    return [pscustomobject]@{ name = $v; source = $src }
  }
  return [pscustomobject]@{ name = ''; source = 'khong khai - voice-studio dung profile mac dinh cua tram' }
}

function Test-Cadence {
  <#
    Hôm nay có phải ngày chạy của chiến dịch không — lịch "N ngày/lần" nằm TRONG runner.

    Trên Windows nhịp do Task Scheduler giữ (`-EveryDays 2`), nên hàm này chỉ xác nhận lại.
    launchd trên macOS không có nhịp đó: nó gọi MỖI NGÀY, và không có hàm này thì mỗi kênh
    ra bài gấp đôi, hai kênh lệch nhịp (AI / Data) chạy chồng lên nhau.

    Đọc `runtime.cadence_days` + `runtime.cadence_anchor` (yyyy-MM-dd) của campaign.md qua bản
    chụp. Thiếu một trong hai, hoặc days <= 1 -> $null = không chặn (weekly, repo, truyện).
    -> $null | @{ run; days; anchor; offset }
  #>
  param([Parameter(Mandatory)][string]$Date, $Cfg)
  if (-not $Cfg) { return $null }
  $n = 0
  try { $n = [int]$Cfg.cadence_days } catch { $n = 0 }
  $moc = [string]$Cfg.cadence_anchor
  if ($n -le 1 -or -not $moc) { return $null }
  $ci = [System.Globalization.CultureInfo]::InvariantCulture
  $d0 = [datetime]::ParseExact($moc, 'yyyy-MM-dd', $ci)
  $d  = [datetime]::ParseExact($Date, 'yyyy-MM-dd', $ci)
  $lech = ([int][math]::Round(($d - $d0).TotalDays)) % $n
  if ($lech -lt 0) { $lech += $n }
  return [pscustomobject]@{ run = ($lech -eq 0); days = $n; anchor = $moc; offset = $lech }
}

function Invoke-VideoStudio {
  <#
    Gọi `video-studio` (hợp đồng CLI của repo agent-video-studio) bằng python của trạm giọng —
    nơi cài `video_studio` cạnh `voice_studio`. Gọi `python -m video_studio` chứ không gọi
    `video-studio.exe`: tên launcher khác nhau giữa Windows (`Scripts\*.exe`) và macOS
    (`bin/*`), còn python thì Find-OmniVoicePython đã dò đúng cho cả hai.

    Không qua `cmd /c` (chỉ có trên Windows, và che mã thoát thật sau đường ống). Mọi dòng ra
    (tiến độ ở stderr + dòng JSON kết quả ở stdout) đi qua -OnLine để vào log của runner; dòng
    JSON CUỐI là kết quả theo hợp đồng CLI của repo agent-video-studio (§2).
    -> @{ code; result }   code: 0 ok · 1 engine/render hỏng · 2 gọi/spec sai · 3 thiếu trạm/công cụ
  #>
  param([Parameter(Mandatory)][string]$Python, [Parameter(Mandatory)][string[]]$Arguments,
        [scriptblock]$OnLine)
  $ErrorActionPreference = 'Continue'
  $cuoi = $null
  & $Python -m video_studio @Arguments 2>&1 | ForEach-Object {
    $s = Format-NativeLine $_
    if ($null -eq $s) { return }
    if ($OnLine) { & $OnLine $s }
    $t = $s.Trim()
    if ($t.StartsWith('{') -and $t.EndsWith('}')) { $cuoi = $t }
  }
  $code = $LASTEXITCODE
  $res = $null
  if ($cuoi) { try { $res = $cuoi | ConvertFrom-Json } catch { $res = $null } }
  return [pscustomobject]@{ code = $code; result = $res }
}

function Invoke-AgentCall {
  <#
    Bước nghiên cứu của runner tin đi qua `scripts/pipeline/agent_call.py --engine order` —
    chuỗi engine theo `order` trong `<trạm>/_agent-call/engines.json`, KHÔNG gọi `claude -p` thô.

    P1-21 (Mac mini 01/10/2026): Hot Data 19:00 gọi `claude -p` thô, chung hạn mức với phiên
    Claude tương tác cùng tài khoản ⇒ "hit your session limit" ×3, abort, không đăng — trong
    khi `order` xếp agy đứng đầu và agy chạy được. Lớp agent_call lo: thứ tự engine, hết hạn
    mức (mã 4 + resets_at), lỗi tạm (thử lại rồi lùi), cổng artifact (`-Expect`).

    Prompt đi qua TỆP tạm (`--prompt-file`), không qua đường ống: PS 5.1 đẩy chuỗi vào stdin
    của lệnh ngoài bằng bảng mã console, tiếng Việt vỡ trên máy Windows chưa đặt UTF-8.
    -Tools là tập trừu tượng của agent_call (`web,read,write,shell:<lệnh>`), map sang cờ từng
    engine. Mọi dòng ra đi qua -OnLine để vào log của runner.
    -> @{ code; result }   code: 0 xong + artifact đạt · 1 lỗi engine (đã lùi hết chuỗi) ·
                           2 cấu hình sai · 3 thiếu CLI/đăng nhập · 4 MỌI engine hết hạn mức
  #>
  param([Parameter(Mandatory)][string]$Python, [Parameter(Mandatory)][string]$Prompt,
        [Parameter(Mandatory)][string[]]$Expect, [string]$Tools = 'web,read,write',
        [string]$Cwd, [int]$Timeout = 2700, [switch]$NoContentGate, [scriptblock]$OnLine)
  $ErrorActionPreference = 'Continue'
  $ac = Join-Path (Join-Path (Join-Path $script:RepoRoot 'scripts') 'pipeline') 'agent_call.py'
  $tmp = [System.IO.Path]::GetTempFileName()
  [System.IO.File]::WriteAllText($tmp, $Prompt, (New-Object System.Text.UTF8Encoding $false))
  $doi = @($ac, '--engine', 'order', '--prompt-file', $tmp, '--tools', $Tools,
           '--timeout', [string]$Timeout, '--json')
  foreach ($e in $Expect) { $doi += @('--expect', $e) }
  if ($Cwd) { $doi += @('--cwd', $Cwd) }
  if ($NoContentGate) { $doi += '--no-content-gate' }
  $cuoi = $null
  try {
    & $Python @doi 2>&1 | ForEach-Object {
      $s = Format-NativeLine $_
      if ($null -eq $s) { return }
      if ($OnLine) { & $OnLine $s }
      $t = $s.Trim()
      if ($t.StartsWith('{') -and $t.EndsWith('}')) { $cuoi = $t }
    }
    $code = $LASTEXITCODE
  } finally {
    Remove-Item -LiteralPath $tmp -Force -ErrorAction SilentlyContinue
  }
  $res = $null
  if ($cuoi) { try { $res = $cuoi | ConvertFrom-Json } catch { $res = $null } }
  return [pscustomobject]@{ code = $code; result = $res }
}

function Format-NativeLine {
  <#
    Một phần tử của `lệnh-ngoài 2>&1` -> chuỗi để ghi log, hoặc $null nếu là dòng trống.

    PS 5.1 bọc từng dòng stderr thành ErrorRecord; dòng stderr RỖNG (thanh tiến độ của
    tqdm/transformers xuống dòng) ép `[string]` ra đúng chữ
    "System.Management.Automation.RemoteException" — log và tin Telegram đầy chữ đó. Bản cũ
    đi qua `cmd /c ... 2>&1` nên cmd trộn stderr thành chữ thường trước khi PS thấy.
  #>
  param($Item)
  if ($Item -is [System.Management.Automation.ErrorRecord]) {
    $s = [string]$Item.Exception.Message
    if (-not $s) { $s = [string]$Item.TargetObject }
  } else { $s = [string]$Item }
  if ($null -eq $s -or $s.Trim() -eq '' -or $s -eq 'System.Management.Automation.RemoteException') { return $null }
  return $s
}

function Invoke-TopstoryRender {
  <#
    Bước "dựng video" của hai runner deep-dive (Daily Hot, Weekly Repo): ghép spec rồi gọi
    `video-studio render --project topstory`. Một chỗ cho cả hai runner — hai bản chép sớm muộn
    lệch nhau.

    Thương hiệu, giọng, nhạc nền đi TRONG spec, không qua biến môi trường. Biến cũ bị gỡ khỏi
    tiến trình trước khi gọi: `NEWS_BGM`/`VOICE_BGM` còn sót (từ runner cũ, từ một phiên shell)
    làm bước ghép tiếng của engine trộn nhạc thêm một lần NỮA ngoài khối `bgm` của spec.
    `TOPSTORY_ACCENTS` thì GIỮ: template topstory của video-studio 0.1.0 vẫn đọc màu từ đó.

    -BgmPath nằm trong thư viện -BgmDir -> spec mang TÊN style và VOICE_BGM_DIR trỏ thư viện
    (đúng hợp đồng); file ngoài thư viện (khoá `bgm` ép một file riêng của kênh) -> spec mang
    đường dẫn file, engine giọng nhận cả hai. Rỗng -> "none".
    -> @{ code; result; spec }
  #>
  param([Parameter(Mandatory)][string]$Python, [Parameter(Mandatory)][string]$JsonPath,
        [Parameter(Mandatory)][string]$ConfigFile, [Parameter(Mandatory)][string]$Date,
        [Parameter(Mandatory)][string]$OutDir, [string]$VoiceProfile = '', [string]$BgmPath = '',
        [string]$BgmDir = '', [string]$BgmVol = '', [scriptblock]$OnLine)
  $ErrorActionPreference = 'Continue'
  Remove-Item Env:TOPSTORY_BRAND_A, Env:TOPSTORY_BRAND_B, Env:TOPSTORY_KICKER, Env:TOPSTORY_SITE,
              Env:NEWS_BGM, Env:NEWS_BGM_VOL, Env:VOICE_BGM, Env:VOICE_BGM_VOL -ErrorAction SilentlyContinue
  $env:HF_HUB_OFFLINE = '1'; $env:TRANSFORMERS_OFFLINE = '1'; $env:PYTHONIOENCODING = 'utf-8'
  $style = 'none'
  if ($BgmPath -and (Test-Path $BgmPath)) {
    $ten = [System.IO.Path]::GetFileNameWithoutExtension($BgmPath)
    if ($BgmDir -and ((Join-Path $BgmDir ($ten + '.mp3')) -eq $BgmPath)) { $style = $ten; $env:VOICE_BGM_DIR = $BgmDir }
    else { $style = $BgmPath }
  }
  $spec = Join-Path $OutDir ($Date + '-spec.json')
  # Mảng đối số dựng CÓ ĐIỀU KIỆN: PS 5.1 bỏ mất chuỗi rỗng khi truyền cho lệnh ngoài, nên
  # `--profile ''` thành `--profile --bgm ...` và argparse chết vì thiếu giá trị.
  $a = @((Join-Path $script:EngineDir 'topstory_spec.py'), '--top', $JsonPath, '--config', $ConfigFile,
         '--date', $Date, '--bgm', $style, '--out', $spec)
  if ($VoiceProfile) { $a += @('--profile', $VoiceProfile) }
  if ($BgmVol)  { $a += @('--bgm-volume', $BgmVol) }
  & $Python @a 2>&1 | ForEach-Object { $s = Format-NativeLine $_; if ($OnLine -and $null -ne $s) { & $OnLine $s } }
  if ($LASTEXITCODE -ne 0) { return [pscustomobject]@{ code = 2; result = $null; spec = $spec } }
  $r = Invoke-VideoStudio -Python $Python -OnLine $OnLine `
         -Arguments @('render', '--project', 'topstory', '--input', $spec, '--out', $OutDir, '--json')
  return [pscustomobject]@{ code = $r.code; result = $r.result; spec = $spec }
}

function Invoke-RenderPreflight {
  <#
    Rào render (P1-24): `video-studio probe` — render THẬT một trang 320x180 dài 0,5 s, không tài
    nguyên ngoài (vài giây trên máy khoẻ) — đặt TRƯỚC bước nghiên cứu (agent) và TTS.

    Mac mini 02/10/2026: Hot AI 18:00 hỏng sau 42 phút ở `page.goto … Navigation timeout` frame 0
    — môi trường macOS kẹt, mọi project đều hỏng, khởi động lại máy là hết. Không có rào này thì
    lượt chạy đốt agent + TTS + 40 phút rồi mới biết.

    Trần phần RENDER của phép thử: 30 s; đặt `RENDER_PROBE_TIMEOUT` (giây) để đổi — đặt 1 là cách
    GIẢ LẬP máy kẹt khi nghiệm thu (đúng nhánh kẹt, đúng tin ❌). Trước đó probe LÀM ẤM npx +
    Chromium ngoài trần đó (thường vài giây; lần đầu sau nâng bản ghim có thể vài phút, mỗi bước
    trần 600 s ⇒ mã 3) — runner không đặt trần ngoài cho preflight, wrapper của job là trần cuối.
    -> mã thoát cho runner (DỪNG khi khác 0, không thử lại):
       0 đi tiếp · 5 môi trường render KẸT (`RENDER_STUCK`) — khởi động lại máy ·
       1 phép thử hỏng kiểu khác (đuôi log nói vì sao) · 2 cấu hình sai (probe trả JSON lỗi, vd
       `HYPERFRAMES_VERSION=latest`) · 3 thiếu công cụ (npx/Node, Chromium, gói `video_studio`).
       Chỉ `RENDER_STUCK` mới là mã 5 — mã 5 nghĩa là "khởi động lại máy", nói câu đó cho một
       lỗi cấu hình là chỉ sai hướng (review 02/10).
       video-studio cũ (< 0.2.5): mã 2 mà KHÔNG có dòng JSON (lệnh lạ) ⇒ nhắc rồi đi tiếp.

    THANG TỰ CHỮA (P1-25, video-studio ≥ 0.2.7 `probe --heal`): lần đầu kẹt thì video-studio chụp
    gói chẩn đoán vào -DiagDir (`<log>/render-stuck/<giờ>/`), giết Chrome/HyperFrames mồ côi, xoá
    profile tạm cũ > 1 h, chờ 60 s → probe lại, chờ 600 s → probe cuối; qua ⇒ 0 (dòng
    `RENDER_HEAL=recovered`), hết thang mới 5. Nhịp chờ: `RENDER_HEAL_WAITS` (vd `1,1` khi giả lập
    trên máy nghiệm thu); `RENDER_HEAL=0` tắt thang. video-studio 0.2.5/0.2.6 không biết `--heal`
    ⇒ nhắc một dòng rồi probe như cũ (không thang).
  #>
  param([Parameter(Mandatory)][string]$Python, [scriptblock]$OnLine, [string]$DiagDir = '')
  $cb = $OnLine
  $ghi = { param($l) if ($cb) { & $cb $l } }.GetNewClosure()
  $t = 30
  $bien = Get-EnvVar 'RENDER_PROBE_TIMEOUT'
  if ($bien -match '^\d+$' -and [int]$bien -ge 1) { $t = [int]$bien }
  $thang = ((Get-EnvVar 'RENDER_HEAL') -ne '0')
  $cho = '60,600'
  $bienCho = Get-EnvVar 'RENDER_HEAL_WAITS'
  if ($bienCho -match '^\d+(,\d+)*$') { $cho = $bienCho }
  $goc = @('probe', '--timeout', [string]$t, '--json')
  $doi = $goc
  if ($thang) {
    $doi = $goc + @('--heal', '--heal-waits', $cho)
    if ($DiagDir) { $doi += @('--diag-dir', $DiagDir) }
    & $ghi ('Render preflight: video-studio probe (tran ' + $t + 's, ket thi tu chua: cho ' + $cho + 's) ...')
  } else {
    & $ghi ('Render preflight: video-studio probe (tran ' + $t + 's, RENDER_HEAL=0 - khong tu chua) ...')
  }
  # Gom dòng ra rồi mới ghi: video-studio cũ in nguyên bảng trợ giúp (~18 dòng) khi gặp lệnh lạ —
  # mã 2 chỉ cần một dòng nhắc, không cần dồn bảng đó vào log và đuôi tin Telegram.
  $dong = New-Object System.Collections.Generic.List[string]
  $r = Invoke-VideoStudio -Python $Python -OnLine { param($l) $dong.Add([string]$l) }.GetNewClosure() `
         -Arguments $doi
  if ($thang -and $r.code -eq 2 -and (($dong -join "`n") -match 'unrecognized arguments: --heal')) {
    # video-studio 0.2.5/0.2.6: argparse từ chối `--heal` (mã 2 KÈM JSON "tham số không hợp lệ") —
    # không phải cấu hình sai. Probe lại đúng như bản cũ, không có thang.
    & $ghi 'WARN: video-studio < 0.2.7 chua co probe --heal (thang tu chua render ket) - probe nhu cu. Nang video-studio.'
    $dong.Clear()
    $r = Invoke-VideoStudio -Python $Python -OnLine { param($l) $dong.Add([string]$l) }.GetNewClosure() `
           -Arguments $goc
  }
  $cu = ($r.code -eq 2 -and -not $r.result)          # lệnh lạ của video-studio cũ: không JSON
  if (-not $cu) { foreach ($l in $dong) { & $ghi ('probe: ' + $l) } }
  $err = ''
  if ($r.result -and $r.result.error) { $err = [string]$r.result.error }
  $diag = ''
  if ($r.result -and $r.result.diag) { $diag = [string]$r.result.diag }
  if ($r.result -and $r.result.heal -and $r.result.heal.diag) { $diag = [string]$r.result.heal.diag }
  $khongModule = (-not $r.result) -and (($dong -join "`n") -match 'No module named')
  if ($r.code -eq 0) {
    if ($r.result -and $r.result.heal) {
      & $ghi ('WARN: moi truong render KET luc dau, DA TU CHUA (lan ' + $r.result.heal.step + ') - chay tiep. Goi chan doan: ' + $diag)
    }
    & $ghi 'RENDER_PREFLIGHT=ok'; return 0
  }
  if ($r.code -eq 1 -and $err -like 'RENDER_STUCK*') {
    $them = ''
    if ($diag) { $them = ' Goi chan doan: ' + $diag }
    # Dấu ASCII, không so chữ tiếng Việt trong `$err`: dòng ra của lệnh native đi qua bảng mã
    # console — PS 5.1 chưa đặt UTF-8 thì chữ có dấu đã vỡ trước khi tới đây.
    if (($dong -join "`n") -match 'RENDER_HEAL=failed') {
      & $ghi ('ERROR: moi truong render ket - da tu chua (giet Chrome mo coi, xoa profile tam, thu lai) van ket - khoi dong lai may roi chay lai.' + $them)
    } else {
      & $ghi ('ERROR: moi truong render ket (HyperFrames khong mo duoc trang) - khoi dong lai may roi chay lai.' + $them)
    }
    & $ghi 'RENDER_PREFLIGHT=stuck'
    return 5
  }
  if ($r.code -eq 3 -or $khongModule) {
    & $ghi ('ERROR: thieu cong cu render (npx/Node, Chromium hoac goi video_studio trong venv tram giong): ' + $err + ' - chay video-studio doctor.')
    & $ghi 'RENDER_PREFLIGHT=missing'
    return 3
  }
  if ($cu) { & $ghi 'WARN: video-studio chua co lenh probe (can >= 0.2.5) - bo qua phep thu render.'; & $ghi 'RENDER_PREFLIGHT=skipped'; return 0 }
  if ($r.code -eq 2) {
    & $ghi ('ERROR: cau hinh render sai (video-studio probe ma 2): ' + $err + ' - sua cau hinh, chay lai vo ich.')
    & $ghi 'RENDER_PREFLIGHT=config'
    return 2
  }
  & $ghi ('ERROR: phep thu render hong truoc buoc ton kem (ma ' + $r.code + '): ' + $err + ' - chay video-studio doctor --hf.')
  & $ghi 'RENDER_PREFLIGHT=failed'
  return 1
}

function Invoke-LogRotate {
  <#
    Xoay vòng log NGAY TRONG lượt chạy (SUBTASK-WIN-RUNTIME-3 §4): chủ repo gỡ job dọn tuần trên Mac, nên
    đầu mỗi lượt tin/truyện gọi `scripts/lib/log_rotate.py` — xoá `*.log` quá 60 ngày, cắt file trên
    5 MB (giữ 1 MB cuối, không đụng file vừa ghi trong 1 h), xoá thư mục con quá hạn của -OldDirs
    (gói chẩn đoán `render-stuck/<giờ>/`). Luôn kèm `<trạm>/logs/launchd` (log stdout/stderr của
    launchd — chỉ có trên Mac; thư mục không có thì bỏ qua).
    KHÔNG BAO GIỜ làm hỏng lượt chạy: lỗi gì cũng chỉ thành một dòng WARN. -> không trả gì.
  #>
  param([Parameter(Mandatory)][string]$Python, [string[]]$Dirs = @(), [string[]]$OldDirs = @(),
        [scriptblock]$OnLine)
  $ErrorActionPreference = 'Continue'
  $lr = Join-Path (Join-Path (Join-Path $script:RepoRoot 'scripts') 'lib') 'log_rotate.py'
  $tat = @($Dirs | Where-Object { $_ })
  if ($script:Station) { $tat += (Join-Path (Join-Path $script:Station 'logs') 'launchd') }
  $doi = @($lr)
  foreach ($d in $tat) { $doi += @('--dir', $d) }
  foreach ($d in @($OldDirs | Where-Object { $_ })) { $doi += @('--old-dirs', $d) }
  try {
    & $Python @doi 2>&1 | ForEach-Object {
      $l = Format-NativeLine $_
      if ($null -ne $l -and $OnLine) { & $OnLine $l }
    }
  } catch {
    if ($OnLine) { & $OnLine ('WARN: xoay vong log loi - ' + $_.Exception.Message) }
  }
}

function Get-VideoStudioCodeText {
  param([int]$Code)
  switch ($Code) {
    0 { 'ok' }
    1 { 'engine/render hong (thu lai duoc)' }
    2 { 'goi sai / spec sai (sua cau hinh, KHONG thu lai)' }
    3 { 'thieu tram/cong cu (cai dat, KHONG thu lai)' }
    default { 'ma la' }
  }
}

function Set-SecretEnv {
  <#
    Nạp CON TRỎ bí mật (đường dẫn tới file bí mật, không bao giờ là bí mật) vào tiến trình.

    Windows: đọc THẲNG REGISTRY (phạm vi User) và đè giá trị tiến trình — tiến trình khởi
    động TRƯỚC lần `setx` gần nhất sẽ không có biến, và khi đó code lùi về đường cũ.
    Mọi OS: biến còn rỗng thì lấy từ `<repo>/.env` (chỉ chế độ embedded), và CHỈ nhận giá
    trị có hình dạng đường dẫn — cùng luật với `studio_paths.hook_env()`: `.env` không phải
    kênh để đẩy thứ tuỳ ý vào môi trường của một script đăng bài.
    macOS/launchd: biến đã nằm trong plist; hàm này không ném — thiếu biến phải hỏng ở chỗ
    dùng nó, với thông điệp nói rõ thiếu cái gì.

    Dùng `$env:OS -eq 'Windows_NT'` chứ không phải `$IsWindows`: PS 5.1 không có `$IsWindows`.
  #>
  $ten = @('YT_TOKEN_PATH', 'YT_CLIENT_SECRET', 'FB_CONFIG', 'EMAIL_CONFIG')
  if ($env:OS -eq 'Windows_NT') {
    foreach ($t in $ten) {
      $v = [Environment]::GetEnvironmentVariable($t, 'User')
      if ($v) { Set-Item -Path ("env:" + $t) -Value $v }
    }
  }
  $e = Get-RepoDotEnv
  foreach ($t in $ten) {
    if ([Environment]::GetEnvironmentVariable($t)) { continue }
    if ($e.ContainsKey($t) -and (Test-IsPathValue ([string]$e[$t]))) {
      Set-Item -Path ("env:" + $t) -Value (Resolve-Home ([string]$e[$t]).Trim())
    }
  }
}

function Get-TopstoryVisualBrief {
  Get-Content -LiteralPath (Join-Path $script:EngineDir 'news_image_right_brief.md') -Raw -Encoding UTF8
}

function Invoke-TopstoryAssetGate {
  param([Parameter(Mandatory)][string]$Python, [Parameter(Mandatory)][string]$AgentPython,
        [Parameter(Mandatory)][string]$JsonPath, [Parameter(Mandatory)][string]$HistoryDir,
        [int]$ExpectedChapters = 4, [string]$ResearchContext = '', [switch]$NoRepair,
        [scriptblock]$OnLine)
  if ($OnLine) { & $OnLine '=== Asset gate and storyboard ===' }
  $gate = Join-Path $script:EngineDir 'news_asset_gate.py'
  # A weekly edition may need an initial draft before its single repair opportunity.
  $attempts = if (Test-Path -LiteralPath $JsonPath -PathType Leaf) { 2 } else { 3 }
  for ($attempt = 1; $attempt -le $attempts; $attempt++) {
    $assetLines = @(& $Python $gate $JsonPath --history $HistoryDir --expected-chapters $ExpectedChapters 2>&1)
    $assetCode = $LASTEXITCODE
    if ($OnLine) { $assetLines | ForEach-Object { & $OnLine ([string]$_) } }
    if ($assetCode -eq 0) {
      $ready = $JsonPath -replace '-top\.json$', '-ready.json'
      if ($ready -ne $JsonPath -and (Test-Path -LiteralPath $ready -PathType Leaf)) {
        return [pscustomobject]@{ code = 0; path = $ready }
      }
      break
    }
    if ($attempt -eq $attempts -or $NoRepair) { break }
    $feedback = $assetLines -join "`n"
    $brief = Get-TopstoryVisualBrief
    $prompt = @"
Prepare or repair the video-only brief at $JsonPath. Keep the topic and existing editorial
facts. Search again with a different query for scenes missing a relevant standalone still.
Write only the video JSON and local assets in its folder. Do not publish or change the source.
$ResearchContext
$brief
Asset gate feedback:
$feedback
"@
    $fix = Invoke-AgentCall -Python $AgentPython -Prompt $prompt -Cwd (Split-Path -Parent $JsonPath) `
      -Tools ('web,read,write,shell:curl,shell:python,shell:' + $Python) `
      -Expect @($JsonPath + ':800') -OnLine $OnLine
    if ($null -eq $fix -or $null -eq $fix.code) { break }
    if ($fix.code -ne 0) { return [pscustomobject]@{ code = $fix.code; path = $null } }
  }
  return [pscustomobject]@{ code = 2; path = $null }
}
