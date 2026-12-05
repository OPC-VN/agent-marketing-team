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
OPCOS_STATION = Path("03_MARKETING/02_CREATIVE_PRODUCTION/agent-marketing-team")
MANIFEST = {
    "version": 1,
    "repo_key": "agent-marketing-team",
    "station_env": "WS_AGENT_MARKETING_TEAM",
    "area_id": "marketing",
}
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
        assert args[:3] == ["station", "agent-marketing-team", "--manifest"] and len(args) == 4
        root = Path(__file__).resolve().parents[3]
        mapping = json.loads((root / "station-map.json").read_text(encoding="utf-8"))
        expected = {
            "version": 1,
            "repo_key": args[1],
            "station_env": "WS_AGENT_MARKETING_TEAM",
            "area_id": mapping["area_id"],
        }
        try:
            manifest = json.loads(Path(args[3]).read_text(encoding="utf-8"))
            if type(manifest["version"]) is not int or manifest != expected:
                raise ValueError("invalid declaration")
        except (OSError, ValueError, KeyError, TypeError):
            print("WS_BAD_MANIFEST: khai báo trạm sai hoặc thiếu", file=sys.stderr)
            sys.exit(2)
        workspace = os.environ.get("OPCOS_WORKSPACES", "").strip()
        workspace = Path(workspace).expanduser() if workspace else root / "workspaces"
        print(os.path.abspath(workspace / mapping["target"]))
        """), encoding="utf-8")
    (root / "station-map.json").write_text(
        json.dumps({"area_id": "marketing", "target": target.as_posix()}), encoding="utf-8")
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
    shutil.copyfile(ROOT / "install.ps1", repo / "install.ps1")
    shutil.copytree(ROOT / "templates" / "workspace", repo / "templates" / "workspace")
    (repo / "workspace.station.json").write_text(json.dumps(MANIFEST), encoding="utf-8")
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.setenv("MARKETING_STUDIO_HOME", str(repo))
    for name in ("OPCOS_ROOT", "OPCOS_WORKSPACES", "MARKETING_STUDIO_DATA", "VOICE_STATION",
                 "OMNIVOICE_DIR", "VIDEO_ROOT", "VIDEO_STATION"):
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
    ("version", "1"),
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
    assert "WS_BAD_MANIFEST: khai báo trạm sai hoặc thiếu" in result.stderr.splitlines()


def test_init_theo_dich_trong_ban_do(checkout, tmp_path, monkeypatch):
    workspace = tmp_path / "workspaces"
    dat_opcos_gia(monkeypatch, tmp_path, workspace)
    for target in (OPCOS_STATION, Path("tram-do-ban-do-doi")):
        tao_resolver_gia(tmp_path / "opcos", target)
        result = chay_init(checkout, "--dry-run")
        assert result.returncode == 0, result.stderr
        assert Path(json.loads(result.stdout)["station"]) == workspace / target


def test_chi_co_workspaces_thi_tim_resolver_o_cha(checkout, tmp_path, monkeypatch):
    root = tmp_path / "opcos"
    tao_resolver_gia(root)
    monkeypatch.setenv("OPCOS_WORKSPACES", str(root / "workspaces"))
    result = chay_init(checkout, "--dry-run")
    assert result.returncode == 0, result.stderr
    assert Path(json.loads(result.stdout)["station"]) == root / "workspaces" / OPCOS_STATION


def test_chi_co_root_van_chon_tram_opcos(checkout, tmp_path, monkeypatch):
    root = tmp_path / "opcos"
    tao_resolver_gia(root)
    monkeypatch.setenv("OPCOS_ROOT", str(root))
    result = chay_init(checkout, "--dry-run")
    assert result.returncode == 0, result.stderr
    assert Path(json.loads(result.stdout)["station"]) == root / "workspaces" / OPCOS_STATION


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
    (checkout / "workspace.station.json").unlink()
    cli, env, config = (tmp_path / name for name in ("cli", "env", "config"))
    (checkout / "studio.local.json").write_text(
        json.dumps({"mode": "separate", "station_path": str(config)}), encoding="utf-8")
    monkeypatch.setenv("MARKETING_STUDIO_DATA", str(env))
    scenarios = [(cli, ("--station", str(cli))), (env, ())]
    for target, args in scenarios:
        result = chay_init(checkout, "--dry-run", *args)
        assert result.returncode == 0, result.stderr
        assert Path(json.loads(result.stdout)["station"]) == target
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
