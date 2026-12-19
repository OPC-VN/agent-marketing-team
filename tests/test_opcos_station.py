"""Hợp đồng chọn trạm OpcOS qua điểm vào init_station.py."""
import json
import os
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
OPCOS_STATION = Path("03_MARKETING")
CHANNELS = Path("04_SOCIAL_CONTENT/channels")
OPCOS_CHANNELS = OPCOS_STATION / CHANNELS
MANIFEST = json.loads((ROOT / "workspace.station.json").read_text(encoding="utf-8"))
RESOLVER = Path("system/operations/lib/ws_resolve.py")


def tao_resolver_gia(root, target=OPCOS_STATION):
    resolver = root / RESOLVER
    resolver.parent.mkdir(parents=True, exist_ok=True)
    resolver.write_text(textwrap.dedent("""\
        import json
        import os
        import sys
        from pathlib import Path

        args = sys.argv[1:]
        root = Path(__file__).resolve().parents[3]
        if args in (["station", "agent-voice-studio"], ["station", "agent-video-studio"]):
            print(root / "external-stations" / args[1])
            sys.exit(0)
        assert args[1] == "agent-marketing-team" and args[-2] == "--manifest"
        mapping = json.loads((root / "station-map.json").read_text(encoding="utf-8"))
        expected = {
            "version": 2,
            "repo_key": args[1],
            "station_env": "WS_AGENT_MARKETING_TEAM",
            "area_id": mapping["area_id"],
        }
        try:
            manifest = json.loads(Path(args[-1]).read_text(encoding="utf-8"))
            if any(manifest.get(key) != value for key, value in expected.items()):
                raise ValueError("invalid declaration")
        except (OSError, ValueError, KeyError, TypeError):
            print("WS_BAD_MANIFEST: khai báo trạm sai hoặc thiếu", file=sys.stderr)
            sys.exit(2)
        workspace = os.environ.get("OPCOS_WORKSPACES", "").strip()
        workspace = Path(workspace).expanduser() if workspace else root / "workspaces"
        base = workspace / mapping["target"]
        if args[0] == "slot":
            assert args[2:4] == ["channels_root", "--path-only"]
            slot = manifest["slots"]["channels_root"]
            override = (os.environ.get("WS_AGENT_MARKETING_TEAM__SLOT_CHANNELS_ROOT")
                        or os.environ.get(slot["legacy_env"]))
            base = Path(override) if override else base / slot["path"]
        else:
            assert args[0] == "station" and len(args) == 4
        print(os.path.abspath(base))
        """), encoding="utf-8")
    (root / "station-map.json").write_text(
        json.dumps({"area_id": "marketing_workspace", "target": target.as_posix()}), encoding="utf-8")
    for key in ("agent-voice-studio", "agent-video-studio"):
        (root / "external-stations" / key).mkdir(parents=True, exist_ok=True)
    return resolver


def dat_opcos_gia(monkeypatch, tmp_path, workspace):
    root = tmp_path / "opcos"
    tao_resolver_gia(root)
    monkeypatch.setenv("OPCOS_ROOT", str(root))
    monkeypatch.setenv("OPCOS_WORKSPACES", str(workspace))


@pytest.fixture
def checkout(tmp_path, monkeypatch):
    repo = tmp_path / "checkout marketing"
    shutil.copytree(ROOT / "scripts" / "lib", repo / "scripts" / "lib")
    (repo / "scripts" / "pipeline").mkdir()
    shutil.copyfile(ROOT / "scripts" / "pipeline" / "init_station.py",
                    repo / "scripts" / "pipeline" / "init_station.py")
    resolver = ROOT / "scripts" / "station_resolve.py"
    if resolver.is_file():
        shutil.copyfile(resolver, repo / "scripts" / resolver.name)
    shutil.copyfile(ROOT / "install.ps1", repo / "install.ps1")
    shutil.copytree(ROOT / "templates" / "workspace", repo / "templates" / "workspace")
    (repo / "workspace.station.json").write_text(json.dumps(MANIFEST), encoding="utf-8")
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.setenv("MARKETING_STUDIO_HOME", str(repo))
    for name in ("OPCOS_ROOT", "OPCOS_WORKSPACES", "MARKETING_STUDIO_DATA", "VOICE_STATION",
                 "OMNIVOICE_DIR", "VIDEO_ROOT", "VIDEO_STATION", "WS_AGENT_MARKETING_TEAM",
                 "WS_AGENT_MARKETING_TEAM__SLOT_CHANNELS_ROOT"):
        monkeypatch.delenv(name, raising=False)
    return repo


def chay_init(repo, *args):
    return subprocess.run(
        [sys.executable, "-B", str(repo / "scripts" / "pipeline" / "init_station.py"),
         "--yes", "--json", "--no-doctor", *args],
        cwd=repo.parent, stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", timeout=30,
    )


def chup_cay(root):
    return {p.relative_to(root): p.read_bytes() if p.is_file() else None for p in root.rglob("*")}


@pytest.mark.parametrize("field, value", [
    (None, None),
    ("version", "2"),
    ("repo_key", "agent-video-studio"),
    ("station_env", "WS_AGENT_VIDEO_STUDIO"),
    ("area_id", "video"),
])
def test_manifest_sai_khong_ghi_gi(checkout, tmp_path, monkeypatch, field, value):
    dat_opcos_gia(monkeypatch, tmp_path, tmp_path / "workspaces")
    manifest = checkout / "workspace.station.json"
    if field is None:
        manifest.unlink()
    else:
        manifest.write_text(json.dumps({**MANIFEST, field: value}), encoding="utf-8")
    before = chup_cay(tmp_path)
    result = chay_init(checkout)
    assert chup_cay(tmp_path) == before
    assert result.returncode == 2
    assert any(line.startswith("WS_BAD_MANIFEST:") for line in result.stderr.splitlines())


def test_init_theo_dich_trong_ban_do(checkout, tmp_path, monkeypatch):
    workspace = tmp_path / "workspaces"
    dat_opcos_gia(monkeypatch, tmp_path, workspace)
    for target in (OPCOS_STATION, Path("tram-do-ban-do-doi")):
        tao_resolver_gia(tmp_path / "opcos", target)
        result = chay_init(checkout, "--dry-run")
        assert result.returncode == 0, result.stderr
        assert Path(json.loads(result.stdout)["station"]) == workspace / target / CHANNELS
        assert not (workspace / target).exists()


def test_chi_co_workspaces_thi_tim_resolver_o_cha(checkout, tmp_path, monkeypatch):
    root = tmp_path / "opcos"
    tao_resolver_gia(root)
    (root / "workspaces" / OPCOS_STATION / CHANNELS).mkdir(parents=True)
    monkeypatch.setenv("OPCOS_WORKSPACES", str(root / "workspaces"))
    result = chay_init(checkout, "--dry-run")
    assert result.returncode == 0, result.stderr
    assert Path(json.loads(result.stdout)["station"]) == root / "workspaces" / OPCOS_STATION / CHANNELS


def test_chi_co_root_van_chon_tram_opcos(checkout, tmp_path, monkeypatch):
    root = tmp_path / "opcos"
    tao_resolver_gia(root)
    (root / "workspaces" / OPCOS_STATION / CHANNELS).mkdir(parents=True)
    monkeypatch.setenv("OPCOS_ROOT", str(root))
    result = chay_init(checkout, "--dry-run")
    assert result.returncode == 0, result.stderr
    assert Path(json.loads(result.stdout)["station"]) == root / "workspaces" / OPCOS_STATION / CHANNELS


def test_department_and_channels_root(checkout, tmp_path, monkeypatch):
    workspace = tmp_path / "workspaces"
    dat_opcos_gia(monkeypatch, tmp_path, workspace)
    room = workspace / OPCOS_STATION
    channels = room / CHANNELS
    legacy = tmp_path / "legacy channels"
    for folder in (channels, legacy):
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "CHANNELS.md").touch()

    assert MANIFEST["station_kind"] == "department"
    assert "MARKETING_STUDIO_DATA" not in MANIFEST.get("legacy_envs", [])

    def invoke(script, *args):
        result = subprocess.run(
            [sys.executable, "-B", str(checkout / "scripts" / script), *args],
            cwd=checkout, capture_output=True, encoding="utf-8", timeout=30,
        )
        assert result.returncode == 0, result.stderr
        return Path(result.stdout.strip())

    for selected in (channels, legacy):
        if selected == legacy:
            monkeypatch.setenv("MARKETING_STUDIO_DATA", str(legacy))
        assert invoke("station_resolve.py", "root") == room
        assert invoke("station_resolve.py", "slot", "channels_root") == selected
        assert invoke("lib/studio_paths.py") == selected


def test_kho_kenh_khong_nam_trong_cache_plugin(checkout, tmp_path, monkeypatch):
    cache = tmp_path / ".codex" / "plugins" / "cache" / "agent-marketing-team"
    monkeypatch.setenv("MARKETING_STUDIO_DATA", str(cache))
    result = chay_init(checkout, "--dry-run")
    assert result.returncode == 2
    assert "WS_STATION_UNSET" in result.stderr


def test_root_da_khai_nhung_thieu_resolver_thi_dung(checkout, tmp_path, monkeypatch):
    tao_resolver_gia(tmp_path)
    monkeypatch.setenv("OPCOS_WORKSPACES", str(tmp_path / "workspaces"))
    monkeypatch.setenv("OPCOS_ROOT", str(tmp_path / "root-khong-co-resolver"))
    before = chup_cay(tmp_path)
    result = chay_init(checkout)
    assert chup_cay(tmp_path) == before
    assert result.returncode == 2
    assert "WS_BAD_CONFIG" in result.stderr


def test_uu_tien_station_bien_rieng_roi_cau_hinh(checkout, tmp_path, monkeypatch):
    dat_opcos_gia(monkeypatch, tmp_path, tmp_path / "workspaces")
    manifest = checkout / "workspace.station.json"
    manifest.unlink()
    cli, env, config = (tmp_path / name for name in ("cli", "env", "config"))
    (checkout / "studio.local.json").write_text(
        json.dumps({"mode": "separate", "station_path": str(config)}), encoding="utf-8")
    monkeypatch.setenv("MARKETING_STUDIO_DATA", str(env))
    result = chay_init(checkout, "--dry-run", "--station", str(cli))
    assert result.returncode == 0, result.stderr
    assert Path(json.loads(result.stdout)["station"]) == cli
    assert "WS_BAD_MANIFEST" in chay_init(checkout, "--dry-run").stderr
    manifest.write_text(json.dumps(MANIFEST), encoding="utf-8")
    result = chay_init(checkout, "--dry-run")
    assert result.returncode == 0, result.stderr
    assert Path(json.loads(result.stdout)["station"]) == env
    manifest.unlink()
    monkeypatch.delenv("MARKETING_STUDIO_DATA")
    result = chay_init(checkout, "--dry-run")
    assert result.returncode == 0, result.stderr
    assert Path(json.loads(result.stdout)["station"]) == config


def test_cai_rieng_khong_doc_manifest(checkout):
    (checkout / "workspace.station.json").unlink()
    result = chay_init(checkout)
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["mode"] == "embedded"
    assert Path(payload["station"]) == checkout / "workspaces"
    assert (checkout / "workspaces" / "CHANNELS.md").is_file()
