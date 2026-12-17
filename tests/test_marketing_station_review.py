"""Regression checks from the station v2 review."""
import os
import shutil
import subprocess
import sys
import venv
from pathlib import Path

import pytest

from test_opcos_station import CHANNELS, checkout, chay_init, dat_opcos_gia
from test_ps1_portable import PS


ROOT = Path(__file__).resolve().parents[1]
SLOT_ENV = "WS_AGENT_MARKETING_TEAM__SLOT_CHANNELS_ROOT"
LEGACY_ENV = "MARKETING_STUDIO_DATA"


def python_script(repo, script, *args):
    return subprocess.run(
        [sys.executable, "-B", str(repo / script), *map(str, args)],
        cwd=repo, capture_output=True, encoding="utf-8", timeout=30,
    )


def kho_kenh(path):
    path.mkdir(parents=True, exist_ok=True)
    (path / "CHANNELS.md").write_text("---\nchannels: []\n---\n", encoding="utf-8")
    return path


def test_p1_slot_override_matches_canonical(checkout, tmp_path, monkeypatch):
    room = tmp_path / "department"
    room.mkdir()
    legacy = kho_kenh(tmp_path / "legacy")
    override = kho_kenh(tmp_path / "outside" / "selected")
    monkeypatch.setenv("WS_AGENT_MARKETING_TEAM", str(room))
    monkeypatch.setenv(LEGACY_ENV, str(legacy))
    monkeypatch.setenv(SLOT_ENV, str(override))
    expected = python_script(checkout, "scripts/station_resolve.py", "slot", "channels_root")
    actual = python_script(checkout, "scripts/lib/studio_paths.py")
    assert expected.returncode == 0, expected.stderr
    assert actual.returncode == 0, actual.stderr
    assert Path(actual.stdout.strip()) == Path(expected.stdout.strip()) == override.resolve()


@pytest.mark.parametrize("target", ["relative", "_private", "_transfer", "_confidential"])
def test_p1_legacy_override_requires_safe_absolute_target(checkout, tmp_path, monkeypatch, target):
    path = target if target == "relative" else str(kho_kenh(tmp_path / target / "channels"))
    monkeypatch.setenv(LEGACY_ENV, path)
    result = python_script(checkout, "scripts/lib/studio_paths.py")
    assert result.returncode != 0
    assert ("WS_BAD_CONFIG" if target == "relative" else "WS_SLOT_FORBIDDEN") in result.stderr


def test_p2_embedded_dry_run_rejects_plugin_cache(checkout, tmp_path, monkeypatch):
    cached = tmp_path / ".codex" / "plugins" / "cache" / "checkout"
    shutil.copytree(checkout, cached)
    monkeypatch.setenv("MARKETING_STUDIO_HOME", str(cached))
    result = chay_init(cached, "--mode", "embedded", "--dry-run")
    assert result.returncode == 2, result.stdout + result.stderr
    assert "WS_STATION_UNSET" in result.stderr
    assert not (cached / "workspaces").exists()


def test_p2_detached_runner_needs_station_guard(tmp_path, monkeypatch):
    runner = tmp_path / "detached" / "paths.py"
    runner.parent.mkdir()
    shutil.copyfile(ROOT / "scripts/runners/paths.py", runner)
    monkeypatch.delenv("MARKETING_STUDIO_HOME", raising=False)
    monkeypatch.setenv(LEGACY_ENV, str(tmp_path / ".codex" / "plugins" / "data"))
    result = subprocess.run(
        [sys.executable, "-B", "-c", "import paths; paths.station()"],
        cwd=runner.parent, capture_output=True, encoding="utf-8", timeout=15,
    )
    assert result.returncode != 0
    assert "studio_paths.py" in result.stderr


def test_p2_import_preflights_links_before_writing(tmp_path):
    import json
    import zipfile
    from test_station_export_import import SM, STN

    if os.name == "nt" and not PS:
        pytest.skip("PowerShell unavailable for the junction fixture")
    dest = tmp_path / "destination"
    dest.mkdir()
    external = tmp_path / "other-tree"
    external.mkdir()
    directory_link(dest / "channel", external)
    archive = tmp_path / "data.zip"
    payload = b"fixture"
    files = ["first.txt", "channel/new.txt"]
    with zipfile.ZipFile(archive, "w") as package:
        package.writestr(SM.MANIFEST, json.dumps({
            "kind": SM.KIND, "format": SM.FORMAT,
            "files": [{"path": part, "size": len(payload), "sha256": SM.sha256_bytes(payload)}
                      for part in files],
        }))
        for part in files:
            package.writestr(part, payload)
    with pytest.raises(STN.SC.ContractError, match="WS_SLOT_OUTSIDE_STATION"):
        STN.import_station(archive, dest)
    assert not (dest / "first.txt").exists()
    assert not (external / "new.txt").exists()


def fake_campaign(repo, directory):
    cfg = repo / "scripts/pipeline/campaign_cfg.py"
    cfg.write_text(
        "import json, pathlib, sys\n"
        "pathlib.Path(sys.argv[-1]).write_text(json.dumps({'runner': 'probe.ps1'}))\n"
        "print('config-python=' + sys.executable)\n",
        encoding="utf-8",
    )
    directory.mkdir(parents=True, exist_ok=True)
    run = directory / "run.ps1"
    shutil.copyfile(ROOT / "templates/station/_channel/_campaign/run.ps1", run)
    return run


def powershell(run, *args):
    if not PS:
        pytest.skip("PowerShell unavailable")
    return subprocess.run(
        [PS, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(run), *args],
        cwd=run.parent, capture_output=True, encoding="utf-8", errors="replace", timeout=30,
    )


def probe_runner(path, marker):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "param([string]$Config, [string]$Marker)\n"
        f"Write-Output '{marker}'\n"
        "Write-Output ('runner-python=' + $env:MARKETING_STUDIO_PY)\nexit 0\n",
        encoding="utf-8",
    )


def directory_link(link, target):
    if os.name != "nt":
        link.symlink_to(target, target_is_directory=True)
        return
    result = subprocess.run(
        [PS, "-NoProfile", "-Command",
         f"New-Item -ItemType Junction -Path '{link}' -Target '{target}' | Out-Null"],
        capture_output=True, text=True, timeout=15,
    )
    if result.returncode or not link.exists():
        pytest.skip("host cannot create a junction in temporary workspace")


@pytest.mark.parametrize("alias_target", ["forbidden", "junction-cache", "junction-valid"])
def test_p3_powershell_checks_physical_channels_target(checkout, tmp_path, monkeypatch, alias_target):
    if not PS:
        pytest.skip("PowerShell unavailable")
    if alias_target == "forbidden":
        station = kho_kenh(tmp_path / "_private" / "channels")
    else:
        parent = tmp_path / ".codex" / "plugins" if alias_target == "junction-cache" else tmp_path
        target = kho_kenh(parent / "channels")
        station = tmp_path / "legacy-alias"
        directory_link(station, target)
    monkeypatch.setenv(LEGACY_ENV, str(station))
    monkeypatch.setenv("MARKETING_STUDIO_PY", sys.executable)
    run = fake_campaign(checkout, tmp_path / "campaign")
    probe_runner(run.parent / "probe.ps1", "ran")
    result = powershell(run)
    if alias_target == "junction-valid":
        assert result.returncode == 0, result.stdout + result.stderr
    else:
        assert result.returncode != 0, result.stdout + result.stderr
        code = "WS_SLOT_FORBIDDEN" if alias_target == "forbidden" else "WS_STATION_UNSET"
        assert code in result.stdout + result.stderr
        assert not (run.parent / "logs").exists()


@pytest.mark.parametrize("source", ["workspaces", "department"])
def test_p4_station_and_runtime_are_independent(checkout, tmp_path, monkeypatch, source):
    ws = tmp_path / "opcos" / "workspaces"
    if source == "workspaces":
        dat_opcos_gia(monkeypatch, tmp_path, ws)
        monkeypatch.delenv("OPCOS_ROOT")
    else:
        monkeypatch.setenv("WS_AGENT_MARKETING_TEAM", str(ws / "03_MARKETING"))
    store = kho_kenh(ws / "03_MARKETING" / CHANNELS)
    channel = tmp_path / "external-channel"
    (store / "CHANNELS.md").write_text(
        f'---\nchannels:\n  - id: external\n    path: "{channel.as_posix()}"\n---\n',
        encoding="utf-8",
    )
    runtime = tmp_path / "runtime elsewhere"
    monkeypatch.setenv("OPCOS_RUNTIME", str(runtime))
    monkeypatch.setenv("MARKETING_STUDIO_PY", sys.executable)
    run = fake_campaign(checkout, channel / "campaign")
    probe_runner(runtime / "engines/agent-marketing-team/probe.ps1", "shared-runtime")
    result = powershell(run)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "shared-runtime" in result.stdout


def test_p5_runtime_python_is_passed_to_runner(checkout, tmp_path, monkeypatch):
    opcos = tmp_path / "opcos"
    (opcos / "system").mkdir(parents=True)
    monkeypatch.setenv("OPCOS_ROOT", str(opcos))
    monkeypatch.delenv("OPCOS_RUNTIME", raising=False)
    monkeypatch.delenv("MARKETING_STUDIO_PY", raising=False)
    env = opcos / "runtime/venvs/agent-marketing-team"
    venv.EnvBuilder(with_pip=False, symlinks=False).create(env)
    expected = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    run = fake_campaign(checkout, kho_kenh(tmp_path / "channels") / "campaign")
    probe_runner(run.parent / "probe.ps1", "ran")
    result = powershell(run)
    assert result.returncode == 0, result.stdout + result.stderr
    assert f"config-python={expected}" in result.stdout
    assert f"runner-python={expected}" in result.stdout


@pytest.mark.skipif(os.name != "nt", reason="Windows runtime must use the native executable")
def test_p5_runtime_cmd_wrapper_is_never_probed(checkout, tmp_path, monkeypatch):
    runtime = tmp_path / "runtime"
    shim = runtime / "venvs/agent-marketing-team/Scripts/python.cmd"
    shim.parent.mkdir(parents=True)
    marker = tmp_path / "wrapper-called.txt"
    shim.write_text(f'@echo off\n> "{marker}" echo called\n"{sys.executable}" %*\n', encoding="utf-8")
    monkeypatch.setenv("OPCOS_RUNTIME", str(runtime))
    monkeypatch.delenv("MARKETING_STUDIO_PY", raising=False)
    run = fake_campaign(checkout, kho_kenh(tmp_path / "channels") / "campaign")
    probe_runner(run.parent / "probe.ps1", "ran")
    result = powershell(run)
    assert result.returncode == 0, result.stdout + result.stderr
    assert not marker.exists()


def test_p5_runtime_venv_cannot_escape_through_link(checkout, tmp_path, monkeypatch):
    if not PS:
        pytest.skip("PowerShell unavailable")
    runtime = tmp_path / "runtime"
    (runtime / "venvs").mkdir(parents=True)
    outside = tmp_path / "outside-venv"
    venv.EnvBuilder(with_pip=False, symlinks=False).create(outside)
    alias = runtime / "venvs" / "agent-marketing-team"
    directory_link(alias, outside)
    monkeypatch.setenv("OPCOS_RUNTIME", str(runtime))
    monkeypatch.delenv("MARKETING_STUDIO_PY", raising=False)
    run = fake_campaign(checkout, kho_kenh(tmp_path / "channels") / "campaign")
    probe_runner(run.parent / "probe.ps1", "ran")
    result = powershell(run)
    assert result.returncode == 0, result.stdout + result.stderr
    selected = next(line.partition("=")[2] for line in result.stdout.splitlines()
                    if line.startswith("runner-python="))
    assert selected and not Path(selected).resolve().is_relative_to(outside.resolve())


def test_n1_channel_parent_path_keeps_allowed_external_destination(checkout, tmp_path, monkeypatch):
    channels = kho_kenh(tmp_path / "channels")
    outside = tmp_path / "outside"
    outside.mkdir()
    (channels / "CHANNELS.md").write_text(
        "---\nchannels:\n  - id: separate\n    path: ../outside\n---\n", encoding="utf-8",
    )
    monkeypatch.setenv(LEGACY_ENV, str(channels))
    result = subprocess.run(
        [sys.executable, "-B", "-c", "import studio_paths; print(studio_paths.channel_dir('separate'))"],
        cwd=checkout / "scripts/lib", capture_output=True, encoding="utf-8", timeout=15,
    )
    assert result.returncode == 0, result.stderr
    assert Path(result.stdout.strip()) == outside


@pytest.mark.skipif(os.name != "nt", reason="Windows UNC path grammar")
def test_n1_unc_path_syntax_keeps_share_root_without_network(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts/lib"))
    from station_target import validate_station_target

    absolute_share = Path(r"\\fixture-server\fixture-share\channels")
    monkeypatch.setattr(type(absolute_share), "resolve", lambda self: self)
    assert validate_station_target(absolute_share) == absolute_share


def test_n2_runner_argument_values_are_not_logged(checkout, tmp_path, monkeypatch):
    monkeypatch.setenv("MARKETING_STUDIO_PY", sys.executable)
    run = fake_campaign(checkout, kho_kenh(tmp_path / "channels") / "campaign")
    probe_runner(run.parent / "probe.ps1", "ran")
    result = powershell(run, "-Marker", "synthetic-private-value")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "-Marker" in result.stdout
    assert "synthetic-private-value" not in result.stdout + result.stderr


def test_n3_missing_slot_unknown_diagnostic_fails_closed(checkout, tmp_path, monkeypatch):
    root = tmp_path / "opcos"
    dat_opcos_gia(monkeypatch, tmp_path, root / "workspaces")
    resolver = root / "system/operations/lib/ws_resolve.py"
    resolver.write_text(
        f"import sys\n"
        f"if sys.argv[1] == 'station':\n    print({str(root / 'room')!r})\n"
        f"else:\n    print('WS_SLOT_MISSING: unknown format', file=sys.stderr)\n    sys.exit(3)\n",
        encoding="utf-8",
    )
    result = python_script(checkout, "scripts/lib/studio_paths.py")
    assert result.returncode == 3
    assert not result.stdout.strip()
    assert "WS_SLOT_MISSING:" in result.stderr
    assert "unknown format" not in result.stderr
