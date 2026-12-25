import json
import shutil
import subprocess
import sys

import pytest

from test_marketing_station_review import (
    CHANNELS, LEGACY_ENV, ROOT, dat_opcos_gia, fake_campaign, kho_kenh, powershell, python_script,
)
from test_opcos_station import checkout
from test_run_args import _gon


@pytest.mark.parametrize("decoy", [False, True])
def test_weekly_runner_uses_verified_external_channel(checkout, tmp_path, monkeypatch, decoy):
    workspace = tmp_path / "opcos" / "workspaces"
    dat_opcos_gia(monkeypatch, tmp_path, workspace)
    store = kho_kenh(workspace / "03_MARKETING" / CHANNELS)
    channel = tmp_path / "external" / "ai-news"
    run = fake_campaign(checkout, channel / "campaign")
    (store / "CHANNELS.md").write_text(
        f'---\nchannels:\n  - id: ai\n    path: "{channel.as_posix()}"\n---\n',
        encoding="utf-8",
    )
    if decoy:
        (store / "ai-news").mkdir()
    monkeypatch.setenv(LEGACY_ENV, str(store))
    monkeypatch.setenv("MARKETING_STUDIO_PY", sys.executable)
    monkeypatch.setenv("OS", "fixture")
    runners = ROOT / "scripts/runners"
    shutil.copyfile(runners / "brand-paths.ps1", run.parent / "brand-paths.ps1")
    # Chạy phần khởi động của runner tuần thật đến hết Get-BrandDir. Bỏ
    # thao tác nạp cấu hình đăng và dừng trước các bước còn lại của runner.
    weekly = (runners / "run-weekly-news.ps1").read_text(encoding="utf-8-sig")
    startup, stop, _ = weekly.partition("\n$cfg = Get-Cfg ")
    assert stop and "\nSet-SecretEnv\n" in startup
    (run.parent / "probe.ps1").write_text(
        startup.replace("\nSet-SecretEnv\n", "\n")
        + "\nif (-not $brandDir) { exit 2 }\nWrite-Output ('weekly-brand-dir=' + $brandDir)\nexit 0\n",
        encoding="utf-8-sig",
    )
    result = powershell(run)
    assert result.returncode == 0, result.stdout + result.stderr
    assert f"weekly-brand-dir={channel.resolve()}" in result.stdout.splitlines()


def test_default_opcos_runner_requires_channel_registry(checkout, tmp_path, monkeypatch):
    workspace = tmp_path / "opcos" / "workspaces"
    dat_opcos_gia(monkeypatch, tmp_path, workspace)
    store = workspace / "03_MARKETING" / CHANNELS
    store.mkdir(parents=True)
    monkeypatch.setenv("MARKETING_STUDIO_PY", sys.executable)
    monkeypatch.setenv("OS", "fixture")
    forecast = subprocess.run(
        [sys.executable, "-B", "-c",
         "import studio_paths; print(studio_paths.goc_opcos()[1])"],
        cwd=checkout / "scripts/lib", capture_output=True, encoding="utf-8", timeout=30,
    )
    assert forecast.returncode == 0 and forecast.stdout.strip() == str(store)
    python = python_script(checkout, "scripts/lib/studio_paths.py")
    assert python.returncode != 0 and "CHANNELS.md" in python.stderr
    # Dot-source bản sao trong `checkout`, không phải cây thật: brand-paths.ps1 lấy gốc repo từ
    # vị trí của chính nó, và cây thật đã cài embedded thì chọn `<repo>/workspaces`, không hỏi OpcOS.
    runner = checkout / "scripts/runners/brand-paths.ps1"
    runner.parent.mkdir()
    shutil.copyfile(ROOT / "scripts/runners/brand-paths.ps1", runner)
    # Mốc để Get-StudioRepo nhận `checkout` là gốc repo.
    shutil.copyfile(ROOT / "scripts/pipeline/campaign_cfg.py", checkout / "scripts/pipeline/campaign_cfg.py")
    probe = tmp_path / "probe.ps1"
    probe.write_text(
        "$ErrorActionPreference = 'Stop'\n"
        f". '{runner}'\nGet-StationRoot\n",
        encoding="utf-8-sig",
    )
    result = powershell(probe)
    output = result.stdout + result.stderr
    assert result.returncode != 0, output
    assert "CHANNELS.md" in output
    # PowerShell 7 ngắt dòng lỗi dài theo độ rộng cửa sổ (macOS trên CI): so bằng `_gon`, vẫn đòi đủ câu.
    assert _gon("Co du lieu cu o noi khac? Dung --station") in _gon(output), output
    assert python.returncode == 3


@pytest.mark.parametrize("mode", ["help", "dry-run", "thumbnail"])
def test_detached_story_checks_uploader_only_for_publishing(tmp_path, monkeypatch, mode):
    story = tmp_path / "story"
    story.mkdir()
    for name in ("truyen_publish.py", "truyen_paths.py"):
        shutil.copyfile(ROOT / "scripts/runners/story" / name, story / name)
    monkeypatch.delenv("MARKETING_STUDIO_HOME", raising=False)
    monkeypatch.setenv("YT_TOKEN_PATH__NGHE_TIEN_TRUYEN", str(tmp_path / "unused"))
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"chapters": [
        {"num": 1, "name": "Thu", "start": 0},
    ]}), encoding="utf-8")
    video = tmp_path / "video.mp4"
    if mode == "help":
        args = ["--help"]
    elif mode == "dry-run":
        args = ["--dry-run", "--manifest", str(manifest), "--video", str(video)]
    else:
        video.touch()
        args = ["--set-thumb-only", "--video-id", "fixture", "--video", str(video)]
    result = python_script(story, "truyen_publish.py", *args)
    if mode == "thumbnail":
        assert result.returncode != 0 and "WS_BAD_CONFIG" in result.stderr
    else:
        assert result.returncode == 0, result.stdout + result.stderr
        assert ("usage:" if mode == "help" else "=== TITLE ===") in result.stdout
