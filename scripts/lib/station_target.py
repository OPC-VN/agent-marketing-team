"""Rào đường dẫn kho kênh dùng chung cho Python và các điểm vào PowerShell."""

import argparse
import os
import sys
from pathlib import Path

STATION_ENV = "WS_AGENT_MARKETING_TEAM"
SLOT_ENV = "WS_AGENT_MARKETING_TEAM__SLOT_CHANNELS_ROOT"
LEGACY_ENV = "MARKETING_STUDIO_DATA"
FORBIDDEN = {"_confidential", "_private", "_transfer"}
CACHES = ("/.gemini/config/plugins/", "/.claude/plugins/cache/",
          "/.codex/plugins/", "/site-packages/")


class StationTargetError(ValueError):
    """Đường kho chưa qua kiểm, không được dùng để đọc/ghi dữ liệu."""


def validate_station_target(path: str | Path, *, source: str = "kho kênh",
                            within: Path | None = None) -> Path:
    """Kiểm cả tên khai và đích thật, rồi trả đường tuyệt đối đã phân giải."""
    declared = Path(path)
    if not declared.is_absolute() or any(c in os.fspath(path) for c in "\x00\r\n"):
        raise StationTargetError(f"WS_BAD_CONFIG: {source} phải là đường tuyệt đối.")
    try:
        target = declared.resolve()
    except (OSError, RuntimeError, ValueError) as error:
        raise StationTargetError(f"WS_BAD_CONFIG: không phân giải được đường {source}.") from error
    for candidate in (declared, target):
        if any(part.casefold() in FORBIDDEN for part in candidate.parts):
            raise StationTargetError(f"WS_SLOT_FORBIDDEN: đích {source} thuộc vùng cấm.")
        normalized = candidate.as_posix().replace("\\", "/").casefold().rstrip("/") + "/"
        if any(segment in normalized for segment in CACHES):
            raise StationTargetError(f"WS_STATION_UNSET: đích {source} nằm trong cache plugin.")
    if within is not None and not target.is_relative_to(within):
        raise StationTargetError(f"WS_SLOT_OUTSIDE_STATION: đích {source} nằm ngoài cây kho kênh.")
    return target


def _store_above(start: Path | None) -> Path | None:
    if start is None:
        return None
    for candidate in (start, *start.parents):
        if (candidate / "CHANNELS.md").is_file():
            return validate_station_target(candidate)
    return None


def _studio_paths():
    # PowerShell gọi tệp này bằng Python -I. Chỉ cần thư viện đầy đủ khi phân
    # giải OpcOS hoặc khi phải đối chiếu đăng ký kênh ở ngoài kho.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        import studio_paths
    except ImportError as error:
        raise StationTargetError("WS_BAD_CONFIG: thiếu bộ phân giải studio_paths.py.") from error
    return studio_paths


def _opcos_store(*, override: bool) -> Path | None:
    sp = _studio_paths()
    try:
        if override:
            selected = sp.channels_override()
            return selected[0] if selected else None
        mapped = sp.goc_opcos()
        return Path(mapped[1]) if mapped else None
    except sp.StudioPathsError as error:
        raise StationTargetError(str(error)) from error


def campaign_store(*, campaign=None, snapshot=None, engine=None, fallback=None, local=None,
                   embedded=False, defer_local=False) -> Path | None:
    """Chọn và kiểm cùng một kho khi vào chiến dịch hoặc gọi runner trực tiếp."""
    config = Path(snapshot).absolute() if snapshot else None
    if campaign:
        declared = Path(campaign)
    elif config:
        parent = config.parent
        declared = parent.parent if parent.name.casefold() == "logs" else parent
    else:
        declared = None
    actual = validate_station_target(declared, source="chiến dịch") if declared else None
    if config:
        logs = validate_station_target(config.parent, source="thư mục nhật ký", within=actual)
        validate_station_target(config, source="bản chụp cấu hình", within=logs)
    if campaign:
        validate_station_target(declared / "campaign.md", source="hồ sơ chiến dịch", within=actual)

    contextual = _store_above(declared) or _store_above(actual) or _store_above(engine)
    configured = any(os.environ.get(name, "").strip()
                     for name in ("OPCOS_ROOT", "OPCOS_WORKSPACES", STATION_ENV))
    slot = os.environ.get(SLOT_ENV, "").strip()
    legacy = os.environ.get(LEGACY_ENV, "").strip()
    if slot or (configured and legacy):
        store = _opcos_store(override=True)
    elif contextual:
        store = contextual
    elif legacy:
        store = validate_station_target(legacy, source=LEGACY_ENV)
    elif actual and configured:
        store = _opcos_store(override=False)
    elif defer_local:
        return None
    elif local:
        store = validate_station_target(local)
    elif configured and not embedded:
        store = _opcos_store(override=False)
    else:
        store = validate_station_target(fallback) if fallback else None
    if store is None:
        raise StationTargetError(
            "WS_STATION_UNSET: khong xac dinh duoc tram. Kiem tra CHANNELS.md "
            "hoac dat MARKETING_STUDIO_DATA.")

    if actual and (contextual or configured or slot) and not actual.is_relative_to(store):
        sp = _studio_paths()
        try:
            registered = any(actual.is_relative_to(c["dir"]) for c in sp.channels(store))
        except sp.StudioPathsError as error:
            raise StationTargetError(str(error)) from error
        if not registered:
            raise StationTargetError(
                "WS_SLOT_OUTSIDE_STATION: chiến dịch nằm ngoài kho và các kênh đã khai.")
    return store


def _main(argv):
    if len(argv) == 1 and not argv[0].startswith("--"):
        return validate_station_target(argv[0])
    parser = argparse.ArgumentParser(description="Kiểm kho kênh của chiến dịch.")
    parser.add_argument("--campaign")
    parser.add_argument("--snapshot")
    parser.add_argument("--engine", type=Path)
    parser.add_argument("--fallback")
    parser.add_argument("--local")
    parser.add_argument("--embedded", action="store_true")
    parser.add_argument("--defer-local", action="store_true")
    return campaign_store(**vars(parser.parse_args(argv)))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        selected = _main(sys.argv[1:])
    except (ValueError, RuntimeError, OSError) as error:
        sys.exit(str(error))
    if selected is None:
        sys.exit(4)  # Không có kho từ chiến dịch hoặc biến tiến trình. Còn cấu hình runner.
    print(selected)
