"""SPR-226 TK2: trạm năng lực trong tiến trình chạy tay và tiến trình theo lịch."""
import json
import os
import plistlib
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
