"""Rào đường dẫn kho kênh dùng chung cho Python và các điểm vào PowerShell."""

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


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2:
        sys.exit("WS_BAD_INPUT: cần đúng một đường kho kênh.")
    try:
        print(validate_station_target(sys.argv[1]))
    except StationTargetError as error:
        sys.exit(str(error))
