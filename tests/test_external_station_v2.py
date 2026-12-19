"""SPR-226 TK2: trạm năng lực trong tiến trình chạy tay và tiến trình theo lịch."""
import json
import os
import plistlib
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import studio_paths as SP

ROOT = Path(__file__).resolve().parents[1]
for directory in ("scripts/runners", "scripts/pipeline", "scripts/runners/story"):
    sys.path.insert(0, str(ROOT / directory))

import init_station as INIT
import install_launchd as IL
import truyen_paths as TP
import voice as V

LABEL = "studio.marketing.daily-story"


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


PS = (os.environ.get("BRAND_PATHS_PS") or shutil.which("powershell") or shutil.which("pwsh"))


@pytest.fixture
def shell_station(tmp_path):
    if not PS:
        pytest.skip("khong co PowerShell")
    opcos = tmp_path / "May OpcOS"
    repo = opcos / "plugins" / "marketing"
    files = (
        "scripts/runners/run-weekly-cleanup.ps1", "scripts/runners/brand-paths.ps1",
        "scripts/runners/weekly_cleanup.py", "scripts/pipeline/campaign_cfg.py",
        "scripts/pipeline/prune_media.py", "scripts/lib/studio_contract.py",
        "scripts/lib/studio_paths.py", "scripts/lib/station_target.py",
        "scripts/lib/log_rotate.py", "scripts/lib/publish_evidence.py", "install.ps1",
    )
    for name in files:
        target = repo / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)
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
    env = {k: os.environ[k] for k in ("SystemRoot", "WINDIR", "COMSPEC", "OS", "PATHEXT") if k in os.environ}
    env.update(PATH=str(Path(sys.executable).parent), USERPROFILE=str(home), HOME=str(home),
               TEMP=str(tmp_path), TMP=str(tmp_path),
               MARKETING_STUDIO_PY=sys.executable, PYTHONDONTWRITEBYTECODE="1")
    return repo / files[0], opcos, env


def _install_fake_resolver(opcos):
    resolver = opcos / "system/operations/lib/ws_resolve.py"
    resolver.parent.mkdir(parents=True)
    resolver.write_text("import sys\nfrom pathlib import Path\n"
                        "print(Path(__file__).parents[3] / 'mapped' / sys.argv[2])\n")


def _run_ps(args, script, env):
    return subprocess.run([PS, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", *args],
                          cwd=script.parent, env=env, capture_output=True, encoding="utf-8",
                          errors="replace", timeout=30)


@pytest.mark.parametrize("source", [None, "missing", "OPCOS_ROOT", "OPCOS_WORKSPACES"])
def test_weekly_cleanup_vo_that_moi_truong_toi_thieu(shell_station, source):
    script, opcos, env = shell_station
    if source:
        _install_fake_resolver(opcos)
    if source in ("OPCOS_ROOT", "OPCOS_WORKSPACES"):
        env[source] = str(opcos if source == "OPCOS_ROOT" else opcos / "workspaces")
    run = _run_ps(["-File", str(script), "-DryRun"], script, env)
    output = run.stdout + run.stderr
    if source == "missing":
        assert run.returncode == 2 and "OPCOS_ROOT" in output and "OPCOS_WORKSPACES" in output, output
        assert "CLEANUP_PRUNE" not in output
    else:
        assert run.returncode == 0 and "CLEANUP_PRUNE mode=dry-run" in output, output
        for key in (SP.REPO_GIONG, SP.REPO_VIDEO):
            target = opcos / "mapped" / key if source else opcos / "plugins" / key / "workspaces"
            assert str(target.resolve()) in output


@pytest.mark.skipif(os.name != "nt", reason="Windows Task Scheduler")
@pytest.mark.parametrize("source", ["flags", "env"])
def test_register_tuan_ghim_goc_va_chay_lai_qua_notify_gia(shell_station, source):
    script, opcos, env = shell_station
    _install_fake_resolver(opcos)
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
        "if ($env:TEST_ROOT) { & $Script -Register -OpcosRoot $env:TEST_ROOT "
        "-OpcosWorkspaces $env:TEST_WORKSPACES } else { & $Script -Register }\n"
        "exit $LASTEXITCODE\n"
    )
    root_key, ws_key = (("TEST_ROOT", "TEST_WORKSPACES") if source == "flags" else
                        ("OPCOS_ROOT", "OPCOS_WORKSPACES"))
    registration_env = dict(env, NOTIFY_RUN=str(notify))
    registration_env.update({root_key: str(opcos), ws_key: str(opcos / "workspaces")})
    installed = _run_ps(["-File", str(register), str(script)], script, registration_env)
    assert installed.returncode == 0, installed.stdout + installed.stderr
    action, *_ = installed.stdout.splitlines()
    assert "-ScriptArgs" in action and "-OpcosContext " in action, installed.stdout
    run = subprocess.run(subprocess.list2cmdline([PS]) + " " + action, cwd=script.parent,
                         env=env, capture_output=True, encoding="utf-8", errors="replace", timeout=30)
    assert run.returncode == 0, run.stdout + run.stderr
    assert str((opcos / "mapped" / SP.REPO_GIONG).resolve()) in run.stdout
    assert str((opcos / "mapped" / SP.REPO_VIDEO).resolve()) in run.stdout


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
