"""SPR-226 TK2: trạm năng lực trong tiến trình chạy tay và tiến trình theo lịch."""
import json
import os
import plistlib
import shutil
import subprocess
import sys
import venv
from base64 import b64decode
from pathlib import Path

import pytest

import studio_paths as SP
from test_runner_brand_paths import _ban_sao_khong_registry

ROOT = Path(__file__).resolve().parents[1]
for directory in ("scripts/runners", "scripts/pipeline", "scripts/runners/story"):
    sys.path.insert(0, str(ROOT / directory))

import init_station as INIT
import install_launchd as IL
import truyen_paths as TP
import voice as V

LABEL = "studio.marketing.daily-story"
PS = os.environ.get("BRAND_PATHS_PS") or shutil.which("powershell") or shutil.which("pwsh")


@pytest.fixture
def stations(repo_gia, tmp_path, monkeypatch):
    for name in ("VOICE_STATION", "OMNIVOICE_DIR", "VIDEO_STATION", "VIDEO_ROOT"):
        monkeypatch.delenv(name, raising=False)
    opcos = tmp_path / "opcos"
    resolver = opcos / "system/operations/lib/ws_resolve.py"
    resolver.parent.mkdir(parents=True)
    mapped = {key: tmp_path / "mapped" / key for key in (SP.REPO_GIONG, SP.REPO_VIDEO)}
    for key, target in mapped.items():
        target.mkdir(parents=True)
        sibling = repo_gia.parent / key
        (sibling / "workspaces").mkdir(parents=True)
        (sibling / "pyproject.toml").write_text(f'[project]\nname = "{key}"\n')
    resolver.write_text(
        "import sys\nfrom pathlib import Path\n"
        "assert sys.argv[1] == 'station'\n"
        "print(Path(__file__).parents[4] / 'mapped' / sys.argv[2])\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("OPCOS_ROOT", str(opcos))
    return repo_gia, resolver, mapped


def test_v2_thang_repo_anh_em(stations):
    _, _, mapped = stations
    assert SP.voice_station() == mapped[SP.REPO_GIONG]
    assert SP.video_station() == mapped[SP.REPO_VIDEO]
    assert TP.voice_station(registry=False) == str(mapped[SP.REPO_GIONG])
    assert TP.engine_dir(registry=False) == str(mapped[SP.REPO_GIONG] / "omnivoice")
    assert TP.video_station(registry=False) == str(mapped[SP.REPO_VIDEO])


@pytest.mark.parametrize("source", ["raise SystemExit(7)", "print('relative')", "print(sys.argv[0])"])
def test_v2_hong_dung_truoc_khi_do_anh_em(stations, source):
    _, resolver, _ = stations
    resolver.write_text("import sys\n" + source + "\n")
    with pytest.raises(SP.StudioPathsError, match=r"ws_resolve\.py.*agent-voice-studio"):
        SP.voice_station()
    with pytest.raises(SP.StudioPathsError, match=r"ws_resolve\.py.*agent-video-studio"):
        TP.video_station(registry=False)


def test_v2_duong_tuyet_doi_khong_ton_tai(stations):
    _, resolver, mapped = stations
    mapped[SP.REPO_GIONG].rmdir()
    with pytest.raises(SP.StudioPathsError, match=r"ws_resolve\.py.*agent-voice-studio"):
        SP.voice_station()


@pytest.mark.parametrize("caller", [V.list_profiles, V.inventory, TP.available_profiles])
def test_loi_phan_giai_di_qua_lop_liet_ke_giong(stations, monkeypatch, caller):
    _, resolver, _ = stations
    resolver.unlink()
    monkeypatch.setenv("OMNIVOICE_PY", sys.executable)
    with pytest.raises(SP.StudioPathsError, match=r"ws_resolve\.py.*OPCOS_ROOT"):
        caller()


def test_kho_giong_cu_khong_nuot_loi_cau_hinh(monkeypatch):
    def fail(_):
        raise SP.StudioPathsError("OMNIVOICE_DIR invalid")

    monkeypatch.setattr(V, "list_profiles", lambda _: None)
    monkeypatch.setattr(V, "voices_dir", fail)
    with pytest.raises(SP.StudioPathsError, match="OMNIVOICE_DIR"):
        V.inventory()


@pytest.fixture
def shell_station(tmp_path):
    if not PS:
        pytest.skip("khong co PowerShell")
    opcos = tmp_path / "May OpcOS"
    repo = opcos / "plugins" / "marketing"
    files = (
        "scripts/runners/run-weekly-cleanup.ps1",
        "scripts/runners/weekly_cleanup.py", "scripts/pipeline/campaign_cfg.py",
        "scripts/pipeline/prune_media.py",
        "scripts/lib/log_rotate.py", "scripts/lib/publish_evidence.py", "install.ps1",
    )
    _ban_sao_khong_registry(
        repo / "scripts/runners/brand-paths.ps1",
        '(& { Add-Content -LiteralPath $env:TEST_REGISTRY_LOG -Value $Name; '
        '[Environment]::GetEnvironmentVariable("TEST_USER_$Name") })',
    )
    for name in files:
        target = repo / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / name).read_bytes())
    mkt = repo / "workspaces"
    mkt.mkdir()
    (repo / "studio.local.json").write_text('{"mode":"embedded"}')
    for key, creator in ((SP.REPO_GIONG, "voice-studio"), (SP.REPO_VIDEO, "video-studio")):
        sibling = repo.parent / key
        for station in (sibling / "workspaces", opcos / "mapped" / key):
            station.mkdir(parents=True)
            (station / "station.json").write_text(json.dumps({"created_by": creator}))
        (sibling / "pyproject.toml").write_text(f'[project]\nname = "{key}"\n')
    home = tmp_path / "home"
    home.mkdir()
    drive, tail = os.path.splitdrive(home)
    # PSModuleAnalysisCachePath: máy CI Windows đặt chỗ lưu đệm dò module bằng biến này. Nhà giả không
    # có AppData\Local, nên bỏ biến thì mọi lượt PowerShell đều dò lại module và lượt đầu quá 30 giây.
    env = {k: os.environ[k] for k in ("SystemRoot", "WINDIR", "COMSPEC", "OS", "PATHEXT",
                                      "PSModuleAnalysisCachePath") if k in os.environ}
    env.update(PATH=str(Path(sys.executable).parent), USERPROFILE=str(home), HOME=str(home),
               HOMEDRIVE=drive, HOMEPATH=tail, TEMP=str(tmp_path), TMP=str(tmp_path),
               TEST_REGISTRY_LOG=str(tmp_path / "registry.txt"),
               MARKETING_STUDIO_PY=sys.executable, PYTHONDONTWRITEBYTECODE="1")
    return repo / files[0], opcos, env


def _install_fake_resolver(opcos):
    resolver = opcos / "system/operations/lib/ws_resolve.py"
    resolver.parent.mkdir(parents=True)
    resolver.write_text("import sys\nfrom pathlib import Path\n"
                        "print(Path(__file__).parents[3] / 'mapped' / sys.argv[2])\n")
    return resolver


def _run_ps(args, script, env):
    return subprocess.run([PS, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", *args],
                          cwd=script.parent, env=env, capture_output=True, encoding="utf-8",
                          errors="replace", timeout=30)


@pytest.mark.parametrize("source", [None, "unrelated", "missing", "outside-root",
                                     "OPCOS_ROOT", "OPCOS_WORKSPACES"])
def test_weekly_cleanup_vo_that_moi_truong_toi_thieu(shell_station, source):
    script, opcos, env = shell_station
    if source == "unrelated":
        (opcos / "system").mkdir()
    elif source:
        _install_fake_resolver(opcos)
    if source in ("unrelated", "missing"):
        (opcos / "paths.json").write_text("{}")
    elif source == "outside-root":
        state = opcos.parent / "state"
        state.mkdir()
        (state / "paths.json").write_text("{}")
    if source in ("OPCOS_ROOT", "OPCOS_WORKSPACES"):
        env[source] = str(opcos if source == "OPCOS_ROOT" else opcos / "workspaces")
    run = _run_ps(["-File", str(script), "-DryRun"], script, env)
    output = run.stdout + run.stderr
    if source in ("missing", "outside-root"):
        assert run.returncode == 2 and "OPCOS_ROOT" in output and "OPCOS_WORKSPACES" in output, output
        assert "CLEANUP_PRUNE" not in output
    else:
        assert run.returncode == 0 and "CLEANUP_PRUNE mode=dry-run" in output, output
        for key in (SP.REPO_GIONG, SP.REPO_VIDEO):
            target = (opcos / "mapped" / key if source in ("OPCOS_ROOT", "OPCOS_WORKSPACES")
                      else opcos / "plugins" / key / "workspaces")
            assert str(target.resolve()) in output


def test_weekly_cleanup_tim_python_runtime_khi_path_khong_co_python(shell_station):
    script, opcos, env = shell_station
    _install_fake_resolver(opcos)
    venv.EnvBuilder().create(opcos / "runtime/venvs/agent-marketing-team")
    env.pop("MARKETING_STUDIO_PY")
    env.update(PATH=env["HOME"], OPCOS_ROOT=str(opcos))
    run = _run_ps(["-File", str(script), "-DryRun"], script, env)
    output = run.stdout + run.stderr
    assert run.returncode == 0 and "CLEANUP_PRUNE mode=dry-run" in output, output


@pytest.mark.skipif(os.name != "nt", reason="Windows Task Scheduler")
@pytest.mark.parametrize("inherited_auto", [False, True])
def test_weekly_cleanup_dry_run_chon_tram_khai_qua_registry(shell_station, inherited_auto):
    script, opcos, env = shell_station
    _install_fake_resolver(opcos)
    keys = (SP.REPO_GIONG, SP.REPO_VIDEO)
    declared = [opcos / "plugins" / key / "workspaces" for key in keys]
    mapped = [opcos / "mapped" / key for key in keys]
    env.update(OPCOS_ROOT=str(opcos), TEST_USER_VOICE_STATION=str(declared[0]),
               TEST_USER_VIDEO_STATION=str(declared[1]))
    if inherited_auto:
        auto = dict(VOICE_STATION=str(mapped[0]), VIDEO_STATION=str(mapped[1]))
        env.update(auto, MARKETING_AUTO_STATIONS=json.dumps(auto))
    run = _run_ps(["-File", str(script), "-DryRun"], script, env)
    output = run.stdout + run.stderr
    assert run.returncode == 0 and "CLEANUP_PRUNE mode=dry-run" in output, output
    assert all(str(path) in output for path in declared), output
    assert all(str(path) not in output for path in mapped), output


@pytest.mark.skipif(os.name != "nt", reason="Windows Task Scheduler")
@pytest.mark.parametrize(("root_source", "station_source"), [
    ("flags", "flags"), ("env", "env"), ("env", "registry"), ("flags", "legacy"),
    ("env", None), (None, "env"), ("env", "session"),
])
def test_register_tuan_ghim_khai_bao_va_chay_lai_qua_notify_gia(shell_station, root_source, station_source):
    script, opcos, env = shell_station
    resolver = _install_fake_resolver(opcos)
    notify = script.parent / "notify fake.ps1"
    notify.write_text("param($Title, $Script, $ScriptArgs)\n"
                      "$parts = $ScriptArgs -split ' '\n"
                      "& $Script -DryRun -OpcosContext $parts[1]\nexit $LASTEXITCODE\n")
    register = script.parent / "register fake.ps1"
    register.write_text(
        "param($Script)\n"
        "function New-ScheduledTaskAction { param($Execute, $Argument); return $Argument }\n"
        "function New-ScheduledTaskTrigger {}\nfunction New-ScheduledTaskSettingsSet {}\n"
        "function Register-ScheduledTask { param($Action); Write-Host $Action }\n"
        "$options = @{}\n"
        "if ($env:TEST_ROOT) { $options.OpcosRoot = $env:TEST_ROOT; "
        "$options.OpcosWorkspaces = $env:TEST_WORKSPACES }\n"
        "if ($env:TEST_VOICE) { $options.VoiceStation = $env:TEST_VOICE; "
        "$options.VideoStation = $env:TEST_VIDEO }\n"
        "if ($env:TEST_SESSION_VOICE) { $env:VOICE_STATION = $env:TEST_SESSION_VOICE; "
        "$env:VIDEO_STATION = $env:TEST_SESSION_VIDEO }\n"
        "& $Script -Register @options\n"
        "exit $LASTEXITCODE\n"
    )
    registration_env = dict(env, NOTIFY_RUN=str(notify))
    expected_context = {}
    if root_source:
        expected_context.update(OPCOS_ROOT=str(opcos), OPCOS_WORKSPACES=str(opcos / "workspaces"))
        if root_source == "flags":
            registration_env.update(TEST_ROOT=expected_context["OPCOS_ROOT"],
                                    TEST_WORKSPACES=expected_context["OPCOS_WORKSPACES"])
        else:
            registration_env.update(expected_context)
    declared = [opcos / "plugins" / key / "workspaces" for key in (SP.REPO_GIONG, SP.REPO_VIDEO)]
    if station_source:
        voice, video = map(str, declared)
        if station_source == "legacy":
            expected_context.update(OMNIVOICE_DIR=str(declared[0] / "engine"), VIDEO_ROOT=video)
            registration_env.update(OMNIVOICE_DIR=expected_context["OMNIVOICE_DIR"], VIDEO_ROOT=video)
        else:
            expected_context.update(VOICE_STATION=voice, VIDEO_STATION=video)
            keys = {"flags": ("TEST_VOICE", "TEST_VIDEO"),
                    "env": ("VOICE_STATION", "VIDEO_STATION"),
                    "registry": ("TEST_USER_VOICE_STATION", "TEST_USER_VIDEO_STATION"),
                    "session": ("TEST_SESSION_VOICE", "TEST_SESSION_VIDEO")}
            registration_env.update(zip(keys[station_source], (voice, video)))
    installed = _run_ps(["-File", str(register), str(script)], script, registration_env)
    assert installed.returncode == 0, installed.stdout + installed.stderr
    action, *_ = installed.stdout.splitlines()
    assert "-ScriptArgs" in action and "-OpcosContext " in action, installed.stdout
    token = action.split("-OpcosContext ", 1)[1].split('"', 1)[0]
    assert json.loads(b64decode(token)) == expected_context
    if station_source == "registry":
        reads = Path(env["TEST_REGISTRY_LOG"]).read_text().splitlines()
        assert {"VOICE_STATION", "VIDEO_STATION"}.issubset(reads)

    # Bản đồ có thể đổi sau khi cài lịch. Trạm chưa khai phải lấy đích mới.
    remapped = opcos / "remapped"
    shutil.copytree(opcos / "mapped", remapped)
    resolver.write_text(resolver.read_text().replace("'mapped'", "'remapped'"))
    if not root_source:
        env["OPCOS_ROOT"] = str(opcos)
    run = subprocess.run(subprocess.list2cmdline([PS]) + " " + action, cwd=script.parent,
                         env=env, capture_output=True, encoding="utf-8", errors="replace", timeout=30)
    assert run.returncode == 0, run.stdout + run.stderr
    expected = declared if station_source else [remapped / SP.REPO_GIONG, remapped / SP.REPO_VIDEO]
    assert all(str(path.resolve()) in run.stdout for path in expected), run.stdout


@pytest.mark.skipif(os.name != "nt", reason="Windows Task Scheduler")
def test_register_tuan_sau_dry_run_cung_phien_khong_ghim_tram(shell_station):
    script, opcos, env = shell_station
    _install_fake_resolver(opcos)
    notify = script.parent / "notify fake.ps1"
    notify.touch()
    run_both = script.parent / "run both.ps1"
    run_both.write_text(
        "param($Script)\n"
        "function New-ScheduledTaskAction { param($Execute, $Argument); return $Argument }\n"
        "function New-ScheduledTaskTrigger {}\nfunction New-ScheduledTaskSettingsSet {}\n"
        "function Register-ScheduledTask { param($Action); Write-Host $Action }\n"
        "$before = [Environment]::GetEnvironmentVariables()\n"
        "& $Script -DryRun\n"
        "if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }\n"
        "& $Script -Register\n"
        "if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }\n"
        "$after = [Environment]::GetEnvironmentVariables()\n"
        "$changed = @($before.Keys) + @($after.Keys) | Sort-Object -Unique |\n"
        "  Where-Object { $before[$_] -cne $after[$_] }\n"
        "Write-Output ('ENV_CHANGED=' + ($changed -join ','))\n"
    )
    env.update(NOTIFY_RUN=str(notify), OPCOS_ROOT=str(opcos), PYTHONIOENCODING="ascii")
    run = _run_ps(["-File", str(run_both), str(script)], script, env)
    output = run.stdout + run.stderr
    assert run.returncode == 0 and "CLEANUP_PRUNE mode=dry-run" in output, output
    token = output.split("-OpcosContext ", 1)[1].split('"', 1)[0]
    assert json.loads(b64decode(token)) == {"OPCOS_ROOT": str(opcos)}
    assert "ENV_CHANGED=" in run.stdout.splitlines(), output


@pytest.mark.skipif(os.name != "nt", reason="Windows Task Scheduler")
@pytest.mark.parametrize("marker", ["{", "[{}]", "null", pytest.param("", id="empty")])
@pytest.mark.parametrize("register", [True, False])
def test_weekly_cleanup_dau_tu_phan_giai_hong_dung_truoc_khi_chay(shell_station, marker, register):
    script, opcos, env = shell_station
    notify = script.with_name("notify fake.ps1")
    notify.touch()
    task = script.with_name("task.txt")
    task.write_text("existing task", encoding="utf-8")
    cleanup = script.with_name("cleanup.txt")
    script.with_name("weekly_cleanup.py").write_text(
        "from pathlib import Path\nPath('cleanup.txt').touch()\n", encoding="utf-8",
    )
    wrapper = script.with_name("check rejected marker.ps1")
    wrapper.write_text(
        "param($Script)\n"
        "function New-ScheduledTaskAction {}\n"
        "function New-ScheduledTaskTrigger {}\n"
        "function New-ScheduledTaskSettingsSet {}\n"
        "function Register-ScheduledTask { Set-Content -LiteralPath 'task.txt' -Value 'changed' }\n"
        "$before = [Environment]::GetEnvironmentVariables()\n"
        "& $Script -Register:($env:TEST_REGISTER -eq 'yes')\n"
        "$code = $LASTEXITCODE\n"
        "$after = [Environment]::GetEnvironmentVariables()\n"
        "$changed = @($before.Keys) + @($after.Keys) | Sort-Object -Unique |\n"
        "  Where-Object { $before[$_] -cne $after[$_] }\n"
        "Write-Output ('ENV_CHANGED=' + ($changed -join ','))\n"
        "exit $code\n",
        encoding="utf-8",
    )
    env.update(
        NOTIFY_RUN=str(notify), OPCOS_ROOT=str(opcos), PYTHONIOENCODING="ascii",
        VOICE_STATION=str(opcos / "mapped" / SP.REPO_GIONG),
        VIDEO_STATION=str(opcos / "mapped" / SP.REPO_VIDEO),
        TEST_REGISTER="yes" if register else "no",
    )
    env["MARKETING_AUTO_STATIONS" if marker else "marketing_auto_stations"] = marker
    run = _run_ps(["-File", str(wrapper), str(script)], script, env)
    output = run.stdout + run.stderr
    assert run.returncode == 2 and "MARKETING_AUTO_STATIONS" in output, output
    assert "PowerShell" in output and "Remove-Item Env:MARKETING_AUTO_STATIONS" in output
    assert task.read_text(encoding="utf-8") == "existing task"
    assert not cleanup.exists()
    assert "ENV_CHANGED=" in run.stdout.splitlines(), output


@pytest.fixture
def story_runner(shell_station):
    script, opcos, env = shell_station
    _install_fake_resolver(opcos)
    daily = script.with_name("run-daily-truyen.ps1")
    shutil.copyfile(ROOT / "scripts/runners" / daily.name, daily)
    notify = script.with_name("notify fake.ps1")
    notify.touch()
    store = script.parents[2] / "workspaces"
    (store / "CHANNELS.md").write_text("---\nchannels: []\n---\n")
    campaign = store / "channel" / "campaign"
    campaign.mkdir(parents=True)
    (campaign / "truyen-state.json").write_text("{}")
    config = campaign / "logs" / "config.json"
    config.parent.mkdir()
    config.write_text("{}")
    env.update(OPCOS_ROOT=str(opcos), NOTIFY_RUN=str(notify))
    # ResolveOnly tìm Python của trạm giọng rồi dừng trước khi gọi nó.
    for voice in (opcos / "mapped" / SP.REPO_GIONG, opcos / "plugins" / SP.REPO_GIONG / "workspaces"):
        voice_python = voice / "omnivoice/.venv/Scripts/python.exe"
        voice_python.parent.mkdir(parents=True)
        voice_python.touch()
    return script, opcos, env, daily, campaign, config


@pytest.mark.skipif(os.name != "nt", reason="Windows PowerShell runner")
@pytest.mark.parametrize("marker", ["{", "[{}]", "null", pytest.param("", id="empty")])
def test_runner_truyen_giu_nguyen_dau_tu_phan_giai_hong(story_runner, marker):
    script, _, env, daily, campaign, config = story_runner
    env["MARKETING_AUTO_STATIONS" if marker else "marketing_auto_stations"] = marker
    wrapper = script.with_name("check preserved marker.ps1")
    wrapper.write_text(
        "param($Daily, $Campaign, $Config)\n"
        "& $Daily -ResolveOnly -Campaign $Campaign -Config $Config 3>&1 | ForEach-Object {\n"
        "  if ($_ -is [System.Management.Automation.WarningRecord]) { Write-Output ('WARN=' + $_.Message) }\n"
        "  else { Write-Output $_ }\n"
        "}\n"
        "$code = $LASTEXITCODE\n"
        "$entries = [Environment]::GetEnvironmentVariables()\n"
        "foreach ($name in $entries.Keys -eq 'MARKETING_AUTO_STATIONS') {\n"
        "  Write-Output ('AUTO_STATIONS=' + $entries[$name])\n"
        "}\n"
        "exit $code\n",
        encoding="utf-8",
    )
    run = _run_ps(["-File", str(wrapper), str(daily), str(campaign), str(config)], script, env)
    output = run.stdout + run.stderr
    assert run.returncode == 0 and "[truyen] ResolveOnly:" in output, output
    assert f"AUTO_STATIONS={marker}" in run.stdout.splitlines(), output
    warnings = [line for line in run.stdout.splitlines() if line.startswith("WARN=")]
    assert len(warnings) == 1 and "MARKETING_AUTO_STATIONS" in warnings[0], output


@pytest.mark.skipif(os.name != "nt", reason="Windows Task Scheduler")
@pytest.mark.parametrize("legacy", [False, True])
def test_register_tuan_sau_resolve_only_truyen_khong_ghim_tram(story_runner, legacy):
    script, opcos, env, daily, campaign, config = story_runner
    expected_context = {"OPCOS_ROOT": str(opcos)}
    if legacy:
        voice = opcos / "plugins" / SP.REPO_GIONG / "workspaces"
        declared = {"OMNIVOICE_DIR": str(voice / "omnivoice"),
                    "VIDEO_ROOT": str(opcos / "plugins" / SP.REPO_VIDEO / "workspaces")}
        env.update(declared)
        expected_context.update(declared)

    run_both = script.with_name("resolve and register.ps1")
    run_both.write_text(
        "param($Daily, $Weekly, $Campaign, $Config)\n"
        "function New-ScheduledTaskAction { param($Execute, $Argument); return $Argument }\n"
        "function New-ScheduledTaskTrigger {}\nfunction New-ScheduledTaskSettingsSet {}\n"
        "function Register-ScheduledTask { param($Action); Write-Host $Action }\n"
        "foreach ($run in 1..2) {\n"
        "  & $Daily -ResolveOnly -Campaign $Campaign -Config $Config\n"
        "  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }\n"
        "  Write-Output ('AUTO_STATIONS=' + $env:MARKETING_AUTO_STATIONS)\n"
        "}\n"
        "& $Weekly -Register\n"
        "exit $LASTEXITCODE\n"
    )
    run = _run_ps(["-File", str(run_both), str(daily), str(script), str(campaign), str(config)], script, env)
    output = run.stdout + run.stderr
    assert run.returncode == 0 and output.count("[truyen] ResolveOnly:") == 2, output
    assert "-OpcosContext " in output, output
    markers = [line.split("=", 1)[1] for line in run.stdout.splitlines() if line.startswith("AUTO_STATIONS=")]
    assert len(markers) == 2 and json.loads(markers[0]) == json.loads(markers[1]), output
    token = run.stdout.split("-OpcosContext ", 1)[1].split('"', 1)[0]
    assert json.loads(b64decode(token)) == expected_context, output


def _plist(repo, monkeypatch):
    monkeypatch.setattr(IL, "REPO", repo)
    slots, _ = IL.cho_trong(repo / "workspaces")
    slots.update(__CHANNEL__="kenh", __CAMPAIGN__="chien-dich", __RUNNER__="runner",
                 __NOTIFY_TITLE__="story")
    return plistlib.loads(IL.render(LABEL, slots))["EnvironmentVariables"]


def _run_resolution(env):
    source = (
        "import json, sys; sys.path.insert(0, sys.argv[1]); import studio_paths as sp; "
        "print(json.dumps([str(sp.voice_station()), str(sp.video_station())]))"
    )
    return subprocess.run([sys.executable, "-B", "-c", source, str(ROOT / "scripts/lib")],
                          env=env, capture_output=True, encoding="utf-8", timeout=30)


@pytest.mark.parametrize("source", ["OPCOS_ROOT", "OPCOS_WORKSPACES", "legacy"])
def test_launchd_va_chay_tay_cung_tram_voi_moi_truong_toi_thieu(stations, monkeypatch, source):
    repo, resolver, _ = stations
    if source == "OPCOS_WORKSPACES":
        monkeypatch.setenv("OPCOS_WORKSPACES", str(resolver.parents[3] / "workspaces"))
    if source != "OPCOS_ROOT":
        monkeypatch.delenv("OPCOS_ROOT")
    if source == "legacy":
        monkeypatch.setenv("OMNIVOICE_DIR", str(repo / "khai-giong" / "engine"))
        monkeypatch.setenv("VIDEO_ROOT", str(repo / "khai-video"))
    manual = [str(SP.voice_station()), str(SP.video_station())]
    plist_env = _plist(repo, monkeypatch)
    assert [plist_env["VOICE_STATION"], plist_env["VIDEO_STATION"]] == (
        manual if source == "legacy" else ["", ""]
    )
    assert ("OPCOS_ROOT" in plist_env) is (source == "OPCOS_ROOT")
    assert ("OPCOS_WORKSPACES" in plist_env) is (source == "OPCOS_WORKSPACES")
    assert plist_env["OMNIVOICE_PY"] == ""
    job = {k: os.environ[k] for k in ("SystemRoot", "USERPROFILE") if k in os.environ}
    job.update({k: v for k, v in plist_env.items() if v})
    job.update(PATH=str(Path(sys.executable).parent), PYTHONIOENCODING="utf-8")
    run = _run_resolution(job)
    assert run.returncode == 0, run.stderr
    assert json.loads(run.stdout) == manual
    if source != "legacy":
        resolver.unlink()
        run = _run_resolution(job)
        assert run.returncode != 0 and "ws_resolve.py" in run.stderr and source in run.stderr


def test_init_khong_ghim_tram_tu_dong(stations):
    repo, _, _ = stations
    INIT._ghi_local(repo, "embedded", repo / "workspaces", [])
    config = SP.local_config(repo)
    assert "voice_station" not in config and "video_station" not in config
