import shutil
import subprocess
import sys

import pytest

from test_marketing_station_review import (
    LEGACY_ENV, PS, ROOT, SLOT_ENV, dat_opcos_gia, directory_link,
    fake_campaign, kho_kenh, powershell, probe_runner, python_script,
)
from test_opcos_station import chay_init, checkout


def test_installed_opcos_without_station_configuration_keeps_standalone(checkout, tmp_path):
    import studio_paths as sp

    (tmp_path / "home/OpcOS/system").mkdir(parents=True)
    assert sp.goc_opcos() is None
    assert sp.resolve_station() == (checkout / "workspaces", "default")


def test_init_dry_run_checks_template_destinations(checkout, tmp_path):
    if not PS:
        pytest.skip("PowerShell unavailable")
    station = tmp_path / "channels"
    station.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    directory_link(station / "CHANNELS.md", outside)
    result = chay_init(checkout, "--mode", "separate", "--station", str(station), "--dry-run")
    assert result.returncode != 0, result.stdout + result.stderr
    assert "WS_SLOT_OUTSIDE_STATION" in result.stdout + result.stderr
    assert not list(outside.iterdir())


@pytest.mark.parametrize("entry", ["run", "brand"])
@pytest.mark.parametrize("registered", [False, True])
def test_campaign_must_belong_to_selected_store(checkout, tmp_path, monkeypatch, entry, registered):
    channel = kho_kenh(tmp_path / "store-a") / "external-channel"
    run = fake_campaign(checkout, channel / "campaign")
    probe_runner(run.parent / "probe.ps1", "ran")
    ws = tmp_path / "opcos" / "workspaces"
    dat_opcos_gia(monkeypatch, tmp_path, ws)
    store = kho_kenh(tmp_path / "store-b")
    monkeypatch.setenv(LEGACY_ENV if entry == "run" else SLOT_ENV, str(store))
    monkeypatch.setenv("MARKETING_STUDIO_PY", sys.executable)
    monkeypatch.setenv("MARKETING_STUDIO_HOME", str(checkout))
    if registered:
        (store / "CHANNELS.md").write_text(
            f'---\nchannels:\n  - id: external\n    path: "{channel.as_posix()}"\n---\n',
            encoding="utf-8",
        )
    if entry == "run":
        result = powershell(run)
    else:
        probe = run.parent / "test-brand.ps1"
        probe.write_text(
            "$ErrorActionPreference = 'Stop'\n"
            "$Config = Join-Path $PSScriptRoot 'logs/config.json'\n"
            f". '{ROOT / 'scripts/runners/brand-paths.ps1'}'\n"
            "Get-StationRoot\n",
            encoding="utf-8",
        )
        result = powershell(probe)
    output = result.stdout + result.stderr
    if registered:
        assert result.returncode == 0, output
        assert str(store) in output
    else:
        assert result.returncode != 0, output
        assert "WS_SLOT_OUTSIDE_STATION" in output
        assert not (run.parent / "logs").exists()


def test_run_rejects_logs_junction_before_snapshot(checkout, tmp_path, monkeypatch):
    if not PS:
        pytest.skip("PowerShell unavailable")
    monkeypatch.setenv("MARKETING_STUDIO_PY", sys.executable)
    run = fake_campaign(checkout, kho_kenh(tmp_path / "channels") / "campaign")
    probe_runner(run.parent / "probe.ps1", "ran")
    outside = tmp_path / "outside"
    outside.mkdir()
    directory_link(run.parent / "logs", outside)
    result = powershell(run)
    assert result.returncode != 0, result.stdout + result.stderr
    assert "WS_SLOT_OUTSIDE_STATION" in result.stdout + result.stderr
    assert not list(outside.iterdir())


@pytest.mark.parametrize("broken_lib", [False, True])
def test_detached_story_requires_station_library(tmp_path, monkeypatch, broken_lib):
    story = tmp_path / "scripts/runners/story"
    story.mkdir(parents=True)
    shutil.copyfile(ROOT / "scripts/runners/story/truyen_paths.py", story / "truyen_paths.py")
    if broken_lib:
        lib = tmp_path / "scripts/lib"
        lib.mkdir()
        (lib / "studio_paths.py").write_text("raise ImportError('fixture')\n", encoding="utf-8")
    store = kho_kenh(tmp_path / "channels")
    (store / "engine").mkdir()
    (store / "engine/youtube_upload.py").touch()
    monkeypatch.setenv(LEGACY_ENV, str(store))
    monkeypatch.delenv("MARKETING_STUDIO_HOME", raising=False)
    result = subprocess.run(
        [sys.executable, "-B", "-c", "import truyen_paths as p; print(p.upload_engine_dir())"],
        cwd=story, capture_output=True, encoding="utf-8", timeout=15,
    )
    assert result.returncode != 0, result.stdout + result.stderr
    assert "studio_paths.py" in result.stderr


def test_story_resolves_slot_before_legacy(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts/runners/story"))
    import truyen_paths
    here = tmp_path / "detached/story"
    here.mkdir(parents=True)
    slot = kho_kenh(tmp_path / "slot")
    legacy = kho_kenh(tmp_path / "legacy")
    for store in (slot, legacy):
        engine = store / "engine"
        engine.mkdir()
        (engine / "youtube_upload.py").touch()
    selected = truyen_paths.upload_engine_dir(
        {SLOT_ENV: str(slot), LEGACY_ENV: str(legacy)}, registry=False, here=here,
    )
    assert selected == str(slot / "engine")


@pytest.mark.parametrize("kind", ["cache", "relative-escape", "junction", "occupied"])
def test_create_channel_checks_every_destination(tmp_path, kind):
    store = kho_kenh(tmp_path / "channels")
    if kind == "cache":
        target = tmp_path / ".codex/plugins/new"
        arg = str(target)
    elif kind == "relative-escape":
        target = tmp_path / "out"
        arg = "../out"
    elif kind == "junction":
        if not PS:
            pytest.skip("PowerShell unavailable")
        outside = tmp_path / "outside"
        outside.mkdir()
        directory_link(store / "escape", outside)
        target = outside / "new"
        arg = str(store / "escape" / "new")
    else:
        target = store / "new"
        target.mkdir()
        (target / "continuity.json").write_text("existing", encoding="utf-8")
        arg = str(target)
    before = (store / "CHANNELS.md").read_bytes()
    result = python_script(ROOT, "scripts/pipeline/new_channel.py", "--station", str(store),
                           "--id", "test", "--label", "Test", "--path", arg)
    assert result.returncode == 2, result.stdout + result.stderr
    assert (store / "CHANNELS.md").read_bytes() == before
    assert not (target / "channel.yml").exists()
    if kind == "occupied":
        assert (target / "continuity.json").read_text(encoding="utf-8") == "existing"
    else:
        assert not target.exists()


@pytest.mark.parametrize("kind", ["occupied", "junction"])
def test_create_campaign_preflights_child_targets(tmp_path, kind):
    store = kho_kenh(tmp_path / "channels")
    (store / "CHANNELS.md").write_text(
        "---\nchannels:\n  - id: test\n    path: ./test\n---\n", encoding="utf-8",
    )
    channel = store / "test"
    campaign = channel / "CMP-2612-fixture"
    campaign.mkdir(parents=True)
    (channel / "channel.yml").write_text("{}\n", encoding="utf-8")
    ledger = channel / "CAMPAIGNS.md"
    shutil.copyfile(ROOT / "templates/station/_channel/CAMPAIGNS.md", ledger)
    before = ledger.read_bytes()
    runner = campaign / "run.ps1"
    if kind == "occupied":
        runner.write_text("existing", encoding="utf-8")
    else:
        if not PS:
            pytest.skip("PowerShell unavailable")
        outside = tmp_path / "outside"
        outside.mkdir()
        directory_link(campaign / "prompt.txt", outside)
    result = python_script(ROOT, "scripts/pipeline/new_campaign.py", "--station", str(store),
                           "--channel", "test", "--id", campaign.name, "--name", "Test",
                           "--prefix", "FX", "--runner", "probe.ps1")
    assert result.returncode == 2, result.stdout + result.stderr
    if kind == "occupied":
        assert runner.read_text(encoding="utf-8") == "existing"
    else:
        assert "WS_SLOT_OUTSIDE_STATION" in result.stderr
        assert not list(outside.iterdir())
        assert not runner.exists()
    assert ledger.read_bytes() == before
    assert not (campaign / "campaign.md").exists()


def test_run_rejects_attached_parameter_without_logging_it(checkout, tmp_path, monkeypatch):
    monkeypatch.setenv("MARKETING_STUDIO_PY", sys.executable)
    run = fake_campaign(checkout, kho_kenh(tmp_path / "channels") / "campaign")
    probe_runner(run.parent / "probe.ps1", "ran")
    result = powershell(run, "-Marker=synthetic-value")
    assert result.returncode != 0
    assert "synthetic-value" not in result.stdout + result.stderr
