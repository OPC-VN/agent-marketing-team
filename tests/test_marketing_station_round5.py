import json
import shutil
import subprocess
import sys

import pytest

from test_marketing_station_review import CHANNELS, ROOT, dat_opcos_gia, kho_kenh
from test_opcos_station import chay_init, checkout


@pytest.mark.parametrize("has_registry", [False, True])
def test_story_uploader_requires_registry_for_default_opcos_store(
    checkout, tmp_path, monkeypatch, has_registry,
):
    workspace = tmp_path / "opcos" / "workspaces"
    dat_opcos_gia(monkeypatch, tmp_path, workspace)
    store = workspace / "03_MARKETING" / CHANNELS
    if has_registry:
        kho_kenh(store)
    engine = store / "engine"
    engine.mkdir(parents=True)
    (engine / "youtube_upload.py").touch()
    story = checkout / "scripts/runners/story"
    story.mkdir(parents=True)
    shutil.copyfile(ROOT / "scripts/runners/story/truyen_paths.py", story / "truyen_paths.py")

    result = subprocess.run(
        [sys.executable, "-B", "-c",
         "import truyen_paths; print(truyen_paths.upload_engine_dir(registry=False, require_uploader=True))"],
        cwd=story, capture_output=True, encoding="utf-8", timeout=30,
    )
    if has_registry:
        assert result.returncode == 0, result.stdout + result.stderr
        assert result.stdout.strip() == str(engine.resolve())
    else:
        assert result.returncode != 0, result.stdout + result.stderr
        assert "WS_SLOT_MISSING" in result.stderr and "CHANNELS.md" in result.stderr


def test_opcos_forecast_keeps_unprovisioned_store_for_planning(checkout, tmp_path, monkeypatch):
    workspace = tmp_path / "opcos" / "workspaces"
    dat_opcos_gia(monkeypatch, tmp_path, workspace)
    store = workspace / "03_MARKETING" / CHANNELS
    init = chay_init(checkout, "--dry-run")
    assert init.returncode == 0, init.stdout + init.stderr
    assert json.loads(init.stdout)["station"] == str(store.resolve())
    pipeline = checkout / "scripts/pipeline"
    shutil.copyfile(ROOT / "scripts/pipeline/studio.py", pipeline / "studio.py")
    forecast = subprocess.run(
        [sys.executable, "-B", "-c",
         "from pathlib import Path; import studio; print(studio.goi_y_dich(Path.cwd().parents[1]))"],
        cwd=pipeline, capture_output=True, encoding="utf-8", timeout=30,
    )
    assert forecast.returncode == 0, forecast.stdout + forecast.stderr
    assert forecast.stdout.strip() == str(store.resolve())
    assert not store.exists()
