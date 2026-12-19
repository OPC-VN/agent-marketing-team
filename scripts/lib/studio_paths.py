# -*- coding: utf-8 -*-
"""Phân giải đường dẫn 4 tầng: STATION → kênh → chiến dịch → bài.

KÊNH KHÔNG BẮT BUỘC NẰM TRONG STATION. Người dùng có thể để một kênh ở ổ khác, thư mục
công ty, hay đâu tuỳ ý. `CHANNELS.md` ở STATION giữ địa chỉ; đó là **cạnh duy nhất** được
phép trỏ ra ngoài cây. Vì thế mọi script tìm kênh qua `CHANNELS.md`, KHÔNG dò thư mục —
dò thư mục thì kênh ngoài STATION vô hình.

Đi lên thì tìm bằng file mốc (`channel.yml`, `campaign.md`) chứ không đếm số cấp thư mục:
đếm cấp là giả định người không bao giờ lồng thêm thư mục, mà giả định đó sai sớm muộn.

## Hai chế độ cài (F17) — và vì sao thứ tự phân giải nằm ở ĐÂY, một chỗ duy nhất

Trạm là một KHÁI NIỆM, không phải một đường dẫn cố định. Người dùng cài theo hai kiểu:

    embedded   trạm = `<repo>/workspaces/`, biến cấu hình ở `<repo>/.env` — "mở một folder
               là thấy hết". MẶC ĐỊNH và là khuyến nghị cho người mới. Cùng tên thư mục
               `workspaces` với khi cài cùng OpcOS; khác ở chỗ nằm trong repo (đã là của riêng
               repo này nên không cần thêm tầng `marketing`) chứ không nằm trong
               gốc workspaces của OpcOS (ở đó vị trí lấy từ `ws-resolve station`).
    separate   trạm ngoài repo (thư mục người dùng chọn), biến đặt
               ở cấp user, bí mật ở kho secret của máy — cho người nhiều máy, hoặc repo
               public của chính họ.

Lựa chọn ghi ở `<repo>/studio.local.json` (bị gitignore). Thứ tự phân giải trạm:

    --station → MARKETING_STUDIO_DATA → studio.local.json → slot channels_root của OpcOS
                → <repo>/workspaces/ (Standalone)
                (tầng tương thích: nếu CHƯA có, mà `<repo>/workspace/` cũ mang `CHANNELS.md`
                thì nhận thư mục cũ đó)

Biến môi trường đứng TRƯỚC `studio.local.json` là có chủ đích: máy nào đã đặt biến từ
trước (máy chạy lịch thật) thì một file cấu hình lạc vào repo không được phép cướp trạm.

Không có gì khai ⇒ trạm là `<repo>/workspaces/` (có thật hay chưa). KHÔNG có
đường lùi về một thư mục trong nhà người dùng: trạm ngoài repo chỉ có khi người dùng chỉ
định (biến, `--station`, hoặc chọn `separate` lúc cài). Bộ cài mới KHÔNG bao giờ tạo
`<repo>/workspace/` số ít; thư mục đó chỉ còn được NHẬN nếu đã có sẵn từ bản cài cũ.

Bí mật đi theo thứ tự riêng: biến môi trường → `<repo>/.env` (**chỉ** khi `mode=embedded`)
→ kho secret của máy. Luật ba tầng không đổi: biến/`.env` giữ **đường dẫn**, file ngoài git
giữ **giá trị**. Chế độ `separate` KHÔNG bao giờ tự nạp `.env` — ở đó repo có thể là repo
public của chính người dùng, và tự nạp một file lạ trong repo là mở cửa cho nó.

## Repo anh em và repo web: theo THƯ MỤC CHA, không theo tên thư mục của máy nào

Không đường nào trong repo được giả định tên thư mục chứa các bản clone (`Code`, `Repo`…). Trạm
giọng/video và python của trạm giọng đi theo thứ tự:

    biến môi trường → <repo>/.env (embedded) → studio.local.json
    → bản đồ trạm OpcOS → repo anh em cùng thư mục cha (nhận bằng pyproject.toml: name) → chưa có

Đường repo web (`brand.repo`, `web_target.repo`, `WEB_REPO_DIR`) nhận `${TÊN}` và đường
TƯƠNG ĐỐI — tương đối tính theo thư mục cha của bản clone này (`duong_repo_web`).
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import studio_contract as SC  # noqa: E402
from station_target import (LEGACY_ENV, SLOT_ENV, STATION_ENV, StationTargetError,
                            validate_station_target)  # noqa: E402

MOC_KENH = "channel.yml"
MOC_CHIEN_DICH = "campaign.md"
SO_KENH = "CHANNELS.md"

# Hợp đồng F17 — tên file/thư mục dùng chung với `agent-voice-studio`, `agent-video-studio`.
LOCAL_CONFIG = "studio.local.json"
WORKSPACE = "workspaces"                   # trạm embedded = chính `<repo>/workspaces` (tương đối từ gốc repo)
WORKSPACE_CU = "workspace"                 # bố cục CŨ (số ít): chỉ còn được NHẬN, không bao giờ được tạo
MODES = ("embedded", "separate")


class StudioPathsError(SC.ContractError):
    """Cấu hình đường dẫn hỏng: phải SỬA rồi chạy lại, chạy lại nguyên trạng thì vẫn thế."""


def repo_root() -> Path | None:
    """Gốc bản clone repo: `$MARKETING_STUDIO_HOME` → thư mục chứa chính file này.

    Trả `None` khi không xác định được (file lib bị chép đi nơi khác) — người gọi phải
    xử lý, vì đoán bừa một gốc repo là đoán bừa luôn chỗ đặt trạm.
    """
    ung = []
    bien = (os.environ.get("MARKETING_STUDIO_HOME") or "").strip()
    if bien:
        ung.append(Path(bien).expanduser())
    ung.append(Path(__file__).resolve().parents[2])
    for p in ung:
        if (p / "scripts" / "lib").is_dir() and (p / "install.ps1").is_file():
            return p.resolve()
    return None


def _doc_json(p: Path) -> dict:
    """File không có ⇒ {}. JSON hỏng ⇒ LỖI có tên file — không nuốt, vì nuốt ở đây nghĩa là
    lặng lẽ rơi về trạm mặc định và người dùng mất cả cây nội dung mà không biết vì sao."""
    if not p.is_file():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise StudioPathsError(f"{p.name} hỏng ({p}): {e} — sửa tay hoặc xoá rồi chạy lại")
    if not isinstance(data, dict):
        raise StudioPathsError(f"{p.name} không phải object JSON ({p})")
    return data


def local_config(repo=None) -> dict:
    """Nội dung `<repo>/studio.local.json` (lựa chọn chế độ cài); {} nếu chưa có."""
    repo = Path(repo) if repo else repo_root()
    return _doc_json(repo / LOCAL_CONFIG) if repo else {}


def mode(repo=None) -> str | None:
    """Chế độ cài đã chọn: `embedded` · `separate` · None (chưa chạy bộ cài)."""
    m = (local_config(repo).get("mode") or "").strip()
    return m if m in MODES else None


def _la_ten_nhung(sp: str, lc: dict) -> bool:
    """`station_path` của một bản cài EMBEDDED chỉ là TÊN thư mục nhúng tương đối (`workspace` do
    bộ cài cũ ghi, `workspaces` do bộ cài mới ghi). Chuỗi đó KHÔNG được tin: tin nó thì (B) đổi tên
    thư mục theo gợi ý là mất trạm, (C) có cả hai thì vẫn dùng bố cục cũ. Những giá trị này đi qua
    `tram_nhung`. Chế độ `separate` hoặc đường khác (tuyệt đối, tên lạ) giữ nguyên."""
    if (lc.get("mode") or "").strip() != "embedded" or os.path.isabs(os.path.expanduser(sp)):
        return False
    chuan = os.path.normpath(sp.replace("\\", "/")).replace("\\", "/")
    return chuan in (WORKSPACE, WORKSPACE_CU)


def kiem_dich(path: str | Path, *, source: str = "kho kênh",
              within: Path | None = None) -> Path:
    """Dùng cùng rào đích với CLI được PowerShell gọi."""
    try:
        return validate_station_target(path, source=source, within=within)
    except StationTargetError as error:
        raise StudioPathsError(str(error)) from error


def _kho_kenh(path) -> Path:
    return kiem_dich(Path(path).expanduser().absolute())


def kiem_tep_ghi(path: Path, *, within: Path, allow_existing=False) -> Path:
    """Kiểm đích ghi và chỉ cho phép giữ/cập nhật tệp thật đã có khi bên gọi yêu cầu."""
    target = kiem_dich(path, source=path.name, within=within)
    if os.path.lexists(path) and not (allow_existing and target == path
                                     and not path.is_symlink() and path.is_file()):
        raise StudioPathsError(f"đã có đích {path.name} ở {path.parent} — dừng, không ghi đè")
    return target


def channels_override(env=None) -> tuple[Path, str] | None:
    """Hai biến cấp kho dùng cùng thứ tự với slot, kể cả khi cài riêng."""
    values = os.environ if env is None else env
    for source in (SLOT_ENV, LEGACY_ENV):
        value = (values.get(source) or "").strip()
        if value:
            target = kiem_dich(value, source=source)
            mapped = goc_opcos(include_overrides=True) if env is None else None
            return (Path(mapped[1]) if mapped else target), source
    return None


def resolve_station(station=None) -> tuple[Path, str]:
    """-> (gốc kho kênh, nguồn). Đọc lại cấu hình mỗi lần gọi.

    `default` = không ai khai gì: trạm là `<repo>/workspaces/` dù thư mục chưa có
    (hàm này KHÔNG tạo nó — bộ cài tạo, `doctor` báo thiếu). Nguồn `workspace` = bố cục cũ
    `<repo>/workspace/` (số ít) được nhận vì đã có `CHANNELS.md` mà bố cục mới chưa có.
    Không xác định được repo mà cũng không có gì khai → `StudioPathsError`, không đoán một
    thư mục trong nhà."""
    if station:
        return _kho_kenh(station), "--station"
    override = channels_override()
    if override:
        return override
    repo = repo_root()
    if repo:
        lc = local_config(repo)
        sp = str(lc.get("station_path") or "").strip()
        if sp and not _la_ten_nhung(sp, lc):
            q = Path(sp).expanduser()
            return _kho_kenh(q if q.is_absolute() else repo / q), LOCAL_CONFIG
        if lc.get("mode") == "embedded":
            ws, nguon = tram_nhung(repo)
            return _kho_kenh(ws), nguon
    opcos = goc_opcos()
    if opcos:
        return Path(opcos[1]), "channels_root"
    if repo:
        ws, nguon = tram_nhung(repo)
        return _kho_kenh(ws), nguon
    raise StudioPathsError(
        "không xác định được trạm: không có --station, biến MARKETING_STUDIO_DATA chưa đặt, "
        "và không tìm ra bản clone repo (đặt MARKETING_STUDIO_HOME) để dùng "
        "<repo>/workspaces/")


def root(station=None) -> Path:
    """STATION theo thứ tự F17.3 (xem docstring module)."""
    return resolve_station(station)[0]


def workspace_dir(repo=None) -> Path | None:
    """`<repo>/workspaces/` — chỗ trạm nằm ở chế độ embedded (có tồn tại hay chưa
    thì tuỳ). Đây là bố cục MỚI; muốn biết trạm embedded đang thật sự ở đâu (có thể là
    bố cục cũ còn sót) thì dùng `tram_nhung`."""
    repo = Path(repo) if repo else repo_root()
    return (repo / WORKSPACE) if repo else None


def workspace_cu_dir(repo=None) -> Path | None:
    """`<repo>/workspace/` (số ít) — bố cục cũ, chỉ để nhận ra, không bao giờ để tạo."""
    repo = Path(repo) if repo else repo_root()
    return (repo / WORKSPACE_CU) if repo else None


def tram_nhung(repo) -> tuple[Path, str]:
    """-> (trạm embedded, nguồn) của một bản clone. Nguồn ∈ `workspaces` (bố cục mới có
    thật) · `workspace` (bố cục cũ số ít còn sót, mang `CHANNELS.md`, mà bố cục mới chưa có) ·
    `default` (cả hai chưa có: trạm mới sẽ ở `workspaces`). Cả hai cùng có ⇒ ưu
    tiên bố cục mới. Cùng luật với `Get-StationRoot` bên PowerShell: bố cục mới chỉ cần là
    thư mục, bố cục cũ phải mang dấu trạm."""
    repo = Path(repo)
    moi = repo / WORKSPACE
    cu = repo / WORKSPACE_CU
    if moi.is_dir():
        return moi, WORKSPACE
    if (cu / SO_KENH).is_file():
        return cu, WORKSPACE_CU
    return moi, "default"


def bo_cuc_cu_con_sot(repo) -> Path | None:
    """`<repo>/workspace/` nếu nó là một trạm (có `CHANNELS.md`) — nghĩa là bản cài này còn
    dùng/để sót bố cục cũ và nên được đổi tên thành `workspaces`; không thì None."""
    cu = Path(repo) / WORKSPACE_CU
    return cu if (cu / SO_KENH).is_file() else None


def goi_y_doi_bo_cuc(repo) -> str | None:
    """MỘT dòng khuyến nghị khi còn bố cục cũ; None khi không có gì để nhắc."""
    cu = bo_cuc_cu_con_sot(repo)
    if not cu:
        return None
    moi = Path(repo) / WORKSPACE
    if moi.is_dir():
        return (f"có cả {cu} (bố cục cũ) lẫn {moi}: đang dùng {moi}. Dời nội dung còn lại ở "
                f"{cu.name}/ sang đó rồi xoá thư mục cũ.")
    return (f"trạm đang ở {cu} (bố cục cũ): vẫn chạy bình thường. Nên đổi tên/dời sang "
            f"{moi} — không phải sửa gì khác: {LOCAL_CONFIG} chỉ ghi tên, bộ phân giải tự theo thư mục có thật.")


def duong_nguoi_go(s) -> str:
    """Làm sạch một đường dẫn do NGƯỜI gõ/dán: bỏ khoảng trắng hai đầu và MỘT cặp ngoặc kép
    (hoặc đơn) bao quanh toàn chuỗi — 'Copy as path' của Windows dán vào kèm `"..."`. Không
    đụng ngoặc nằm giữa đường. Chuỗi rỗng giữ rỗng."""
    s = (s or "").strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in "\"'":
        s = s[1:-1].strip()
    return s


def opcos_root(env=None, home=None, *, allow_home=True, repo=None) -> Path | None:
    """Tìm gốc OpcOS đã khai, hoặc dò dấu OpcOS theo vị trí được phép."""
    env = os.environ if env is None else env
    root = (env.get("OPCOS_ROOT") or "").strip()
    if root:
        return Path(root).expanduser().absolute()
    workspaces = (env.get("OPCOS_WORKSPACES") or "").strip()
    if workspaces:
        return Path(workspaces).expanduser().absolute().parent
    if repo is not None:
        for folder in Path(repo).resolve().parents:
            system = folder.parent / "system"
            if (folder.name.casefold() == "plugins" and system.is_dir()
                    and (system / "operations/lib/ws_resolve.py").is_file()):
                return folder.parent
    if not allow_home:
        return None
    default = (Path(home) if home is not None else Path.home()) / "OpcOS"
    return default if (default / "system").is_dir() else None


def goc_opcos(*, include_overrides: bool = False) -> tuple[str, str] | None:
    """Trả OPCOS_WORKSPACES (có thể rỗng) và slot kho kênh khi có cấu hình trạm v2."""
    bien = (os.environ.get("OPCOS_WORKSPACES") or "").strip()
    goc = opcos_root(allow_home=False)
    station_env = (os.environ.get(STATION_ENV) or "").strip()
    if not (goc or bien or station_env):
        return None

    resolver = Path(__file__).resolve().parents[1] / "station_resolve.py"
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    # Doctor so đường trong bản đồ với kho đang dùng. Biến cũ đã được ưu tiên
    # ở resolve_station(), còn goc_opcos() trả đường được cấu hình cho phòng.
    if not include_overrides:
        for name in (SLOT_ENV, LEGACY_ENV):
            env.pop(name, None)
    if goc:
        env["OPCOS_ROOT"] = str(goc)
    if bien:
        env["OPCOS_WORKSPACES"] = os.path.abspath(os.path.expanduser(bien))
    try:
        result = subprocess.run(
            [sys.executable, "-B", str(resolver), "slot", "channels_root"],
            capture_output=True, encoding="utf-8", env=env, timeout=90,
        )
    except (OSError, UnicodeError, subprocess.TimeoutExpired) as e:
        raise StudioPathsError(f"WS_BAD_CONFIG: không chạy được {resolver} cho channels_root: {e}") from e
    duong = result.stdout.splitlines()
    chan_doan = result.stderr.splitlines()
    if result.returncode:
        # Khuôn đã kiểm rào đích trước khi báo WS_SLOT_MISSING. Cần đường đích này
        # để dự thảo init/migrate và để doctor báo trạm đang thiếu, không tạo thư mục.
        thieu_slot = "WS_SLOT_MISSING: chưa có thư mục "
        if result.returncode == 3 and not duong and chan_doan and chan_doan[-1].startswith(thieu_slot):
            duong = [chan_doan.pop().removeprefix(thieu_slot)]
        else:
            ma = re.findall(r"(?m)^WS_[A-Z0-9_]+(?=:)", "\n".join(chan_doan))
            chuan_doan = "\n".join(f"{item}: lỗi hợp đồng bộ phân giải." for item in ma)
            if not chuan_doan:
                chuan_doan = f"mã thoát {result.returncode}, thiếu mã chẩn đoán"
            loi = StudioPathsError(
                f"Không phân giải được channels_root ({resolver.name}). "
                f"Kiểm tra OPCOS_ROOT hoặc OPCOS_WORKSPACES.\n{chuan_doan}")
            loi.code = result.returncode
            raise loi
    if chan_doan:
        print("Bộ phân giải channels_root có cảnh báo.", file=sys.stderr)
    if len(duong) != 1 or "\x00" in duong[0] or not Path(duong[0]).is_absolute():
        raise StudioPathsError(f"WS_BAD_CONFIG: {resolver} không trả về một dòng đường dẫn tuyệt đối")
    return bien, str(kiem_dich(duong[0], source="channels_root"))


def tram_opcos() -> Path | None:
    """Trả trạm OpcOS nếu đường đã phân giải mang dấu trạm (`CHANNELS.md`)."""
    d = goc_opcos()
    return Path(d[1]) if d and (Path(d[1]) / SO_KENH).is_file() else None


def require_channels_registry(store: Path) -> None:
    """Kiểm kho mặc định đã sẵn sàng để runner dùng."""
    registry = kiem_dich(store / SO_KENH, source="sổ kênh", within=store)
    if not registry.is_file():
        raise SC.StationMissing(f"WS_SLOT_MISSING: Kho kênh {store} thiếu {SO_KENH}.")


# ── runtime/ của OpcOS (hợp đồng `runtime-resource-v1`) ────────────────────────────────
#
# Máy có OpcOS cất venv/engine ở `R` (runtime). Repo này không SỞ HỮU gì ở đó — chỉ `use` venv giọng của
# `agent-voice-studio` (khai ở `opcos-runtime.json`). Hai hàm dưới là bản cục bộ của bộ phân giải chung (voice
# giữ bản gốc); chỉ đọc `os.environ` + `<home>/OpcOS/paths.json`, KHÔNG đọc `.env` của repo: `OPCOS_*` do máy
# cấp, không phải cấu hình của repo này. Không tạo, không ghi.

RUNTIME_CATEGORIES = ("mcp", "engines", "tools", "venvs", "scripts", "bin", "maintenance", "state",
                      "logs", "cache", "backups", "_archive")
# slugPattern + windowsReservedPattern + slugMaxLength của runtime-layout-v2.json
_SLUG = re.compile(r"^[a-z0-9][a-z0-9-]*$")
_WIN_RESERVED = re.compile(r"^(con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\..*)?$", re.IGNORECASE)
_SLUG_MAX = 64


def _khoa_sai(cai, gia_tri, ly_do) -> ValueError:
    return ValueError(f"RT_BAD_KEY {cai} {gia_tri!r}: {ly_do}")


def _kiem_slug(cai, gia_tri):
    if (not isinstance(gia_tri, str) or not _SLUG.match(gia_tri) or len(gia_tri) > _SLUG_MAX
            or _WIN_RESERVED.match(gia_tri)):
        raise _khoa_sai(cai, gia_tri, f"phải khớp {_SLUG.pattern}, dài ≤ {_SLUG_MAX}, "
                                      "không phải tên dành riêng của Windows")


def runtime_root(env=None, home=None, isfile=None) -> Path | None:
    """Gốc runtime R, hoặc None khi máy không có OpcOS (`RT_NO_OPCOS` — KHÔNG phải lỗi, dùng đường cũ).

        $OPCOS_RUNTIME → gốc OpcOS/runtime → đường runtime cũ khi có paths.json → None

    `env`/`home`/`isfile` chỉ để test thuần. Biến rỗng hoặc toàn khoảng trắng coi như chưa đặt."""
    moi = os.environ if env is None else env

    def lay(ten):
        return (moi.get(ten) or "").strip()

    if lay("OPCOS_RUNTIME"):
        return Path(lay("OPCOS_RUNTIME"))
    if lay("OPCOS_ROOT"):
        return Path(lay("OPCOS_ROOT")) / "runtime"
    opcos = opcos_root(moi, home)
    if opcos:
        return opcos / "runtime"
    co = (isfile or os.path.isfile)
    nha = Path(home) if home is not None else Path.home()
    return nha / "OpcOS" / "runtime" if co(nha / "OpcOS" / "paths.json") else None


def runtime_resource(category, repo_key, resource_key, env=None, home=None, isfile=None) -> Path | None:
    """`R/<category>/<repo_key>/<resource_key>`; None khi máy không có R. Không kiểm tồn tại — chỗ gọi tự kiểm.

    Khoá sai ⇒ `ValueError("RT_BAD_KEY …")`, kiểm TRƯỚC khi tìm R để máy không OpcOS cũng không nuốt khoá sai.
    `shared` dành riêng cho tài nguyên dùng chung nên không làm `repo_key` của tài nguyên riêng."""
    if category not in RUNTIME_CATEGORIES:
        raise _khoa_sai("category", category, "không thuộc 12 category của runtime-layout-v2")
    _kiem_slug("repoKey", repo_key)
    if repo_key == "shared":
        raise _khoa_sai("repoKey", repo_key, "`shared` dành riêng cho tài nguyên dùng chung")
    _kiem_slug("resourceKey", resource_key)
    goc = runtime_root(env=env, home=home, isfile=isfile)
    return None if goc is None else goc / category / repo_key / resource_key


# ── bí mật: biến môi trường → <repo>/.env (chỉ embedded) → kho secret của máy ──────────

# Chốt của BỘ TEST (P1-18): `.env` của bản clone ghi trong biến này KHÔNG được đọc. Máy chạy
# lịch có `.env` điền con trỏ tới secret thật; test lọt ra đọc nó là đọc — và từng GỬI — bằng
# secret thật. `tests/conftest.py` đặt biến = bản clone đang test, nên chốt đi theo môi trường
# sang cả tiến trình con. Chạy thật không ai đặt nó; `.env` của repo khác (repo giả trong
# thư mục tạm) vẫn đọc bình thường.
BIEN_CHAN_ENV_FILE = "MARKETING_STUDIO_TEST_NO_DOTENV"


def env_file(repo=None) -> Path | None:
    """`<repo>/.env` khi và CHỈ KHI chế độ là `embedded` và file có thật; không thì None."""
    repo = Path(repo) if repo else repo_root()
    if not repo or mode(repo) != "embedded":
        return None
    chan = (os.environ.get(BIEN_CHAN_ENV_FILE) or "").strip()
    if chan and Path(chan).expanduser().resolve() == Path(repo).resolve():
        return None
    f = repo / ".env"
    return f if f.is_file() else None


def doc_env_file(repo=None) -> dict:
    """Đọc `<repo>/.env` thành dict. Định dạng tối giản, CỐ Ý không hỗ trợ gì thêm:
    `TEN=giá trị` mỗi dòng, bỏ qua dòng trống và dòng `#`, bỏ `export ` đầu dòng, gỡ một
    lớp nháy bao ngoài. Không nội suy `$BIEN`, không nối dòng — mỗi tính năng thêm là một
    cách nữa để một file text trở thành mã chạy được."""
    f = env_file(repo)
    if not f:
        return {}
    ra = {}
    for dong in f.read_text(encoding="utf-8", errors="replace").splitlines():
        d = dong.strip()
        if not d or d.startswith("#") or "=" not in d:
            continue
        if d.startswith("export "):
            d = d[len("export "):]
        ten, _, gia = d.partition("=")
        ten, gia = ten.strip(), gia.strip()
        if len(gia) >= 2 and gia[0] == gia[-1] and gia[0] in "\"'":
            gia = gia[1:-1]
        if ten:
            ra[ten] = gia
    return ra


def secret_env(name: str, repo=None) -> str | None:
    """Giá trị của một biến hợp đồng: `os.environ` → `<repo>/.env` (chỉ embedded) → None.

    Trả ĐƯỜNG DẪN hoặc cấu hình, không bao giờ là token: luật ba tầng của repo này nói
    biến giữ đường dẫn, file ngoài git giữ giá trị (`knowledge/toolchains/SECRETS.md`).
    """
    gia = (os.environ.get(name) or "").strip()
    if gia:
        return gia
    gia = (doc_env_file(repo).get(name) or "").strip()
    return gia or None


# ── con trỏ bí mật: biến giữ ĐƯỜNG DẪN tới file bí mật (không bao giờ giữ bí mật) ────────
#
# Tên gốc + hậu tố theo kênh/tài khoản (`YT_TOKEN_PATH__KENH_B`, `FB_CONFIG_A` — xem
# `knowledge/toolchains/SECRETS.md`). Đây là bộ tên mà `hook_env()` được phép mang từ
# `<repo>/.env` sang tiến trình con và `install_launchd.py` được phép ghi vào plist. Bộ lọc
# theo TÊN là rào: `.env` có thể chứa thứ khác, và thứ khác không được đi theo.
CON_TRO_BI_MAT = ("TG_CONFIG", "YT_CLIENT_SECRET", "YT_TOKEN_PATH", "FB_CONFIG",
                  "EMAIL_CONFIG", "CODEX_BRIDGE")
_TEN_CON_TRO = re.compile(r"^(?:" + "|".join(CON_TRO_BI_MAT) + r")(?:_[A-Z0-9_]+)?$")


def la_con_tro_bi_mat(name: str) -> bool:
    """Tên có thuộc bộ con trỏ bí mật (kể cả hậu tố theo kênh) không."""
    return bool(_TEN_CON_TRO.match(name or ""))


def la_duong_dan(gia: str) -> bool:
    """Giá trị trông như một ĐƯỜNG DẪN (tuyệt đối, `~`, hoặc ổ đĩa Windows).

    Dùng để từ chối ghi một token trần vào nơi chỉ được giữ đường dẫn (plist, môi trường
    của hook): token trần trong biến môi trường thì mọi tiến trình con đều đọc được."""
    g = (gia or "").strip()
    return g.startswith(("/", "~")) or bool(re.match(r"^[A-Za-z]:[\\/]", g))


def secret_path(name: str, repo=None) -> str:
    """Đường tới file bí mật mà biến `name` trỏ tới — cùng thứ tự với `secret_env`
    (biến môi trường → `<repo>/.env` khi embedded), `~` đã mở rộng.

    Thiếu thì NÉM `StudioPathsError` nêu đúng tên biến và hai chỗ đặt nó — không trả chuỗi
    rỗng để nơi gọi đi tiếp rồi chết bằng một `FileNotFoundError` không ai hiểu. Giá trị
    không phải đường dẫn cũng ném, và thông báo KHÔNG in giá trị (có thể là token trần)."""
    gia = secret_env(name, repo)
    if not gia:
        raise StudioPathsError(
            f"thiếu biến {name}: đặt nó (đường dẫn tới file bí mật, không phải bí mật) ở "
            f"biến môi trường, hoặc trong <repo>/.env nếu cài chế độ embedded. "
            f"Xem knowledge/toolchains/SECRETS.md")
    if not la_duong_dan(gia):
        raise StudioPathsError(
            f"{name} phải là ĐƯỜNG DẪN tới file bí mật, không phải giá trị bí mật — "
            f"xem knowledge/toolchains/SECRETS.md")
    return str(Path(gia).expanduser())


def hook_env(repo=None) -> dict:
    """Môi trường cho tiến trình con (hook đăng bài): `os.environ` + các CON TRỎ bí mật chỉ
    khai ở `<repo>/.env` (chế độ embedded).

    Biến môi trường thật luôn thắng — cùng luật với `secret_env`. Chỉ tên thuộc
    `CON_TRO_BI_MAT` (kèm hậu tố kênh) được mang sang, và chỉ khi giá trị là đường dẫn:
    `.env` không phải kênh để đẩy thứ tuỳ ý vào môi trường của một script đăng bài."""
    ra = dict(os.environ)
    for ten, gia in doc_env_file(repo).items():
        if (la_con_tro_bi_mat(ten) and not (ra.get(ten) or "").strip()
                and la_duong_dan(gia)):
            ra[ten] = str(Path(gia.strip()).expanduser())
    return ra


# ── hai trạm năng lực kia (hợp đồng ba trạm, §2.4a của kế hoạch) ───────────────────────

def _duong_tram_ngoai(value, source) -> Path | None:
    value = str(value or "").strip()
    if not value:
        return None
    try:
        path = Path(value).expanduser()
    except RuntimeError as error:
        raise StudioPathsError(f"{source}: không mở rộng được thư mục người dùng") from error
    if not path.is_absolute() or any(c in value for c in "\x00\r\n"):
        raise StudioPathsError(f"{source} phải trỏ tới một đường dẫn tuyệt đối")
    return Path(os.path.normpath(path))


def _declared_voice_paths(read) -> tuple[Path | None, Path | None]:
    station = _duong_tram_ngoai(read("VOICE_STATION"), "VOICE_STATION")
    engine = _duong_tram_ngoai(read("OMNIVOICE_DIR"), "OMNIVOICE_DIR")
    if engine is not None:
        if station is not None and station.resolve() != engine.parent.resolve():
            raise StudioPathsError("VOICE_STATION và OMNIVOICE_DIR trỏ tới hai trạm giọng khác nhau")
        return station or engine.parent, engine
    return station, None


def declared_external_station(kind, repo=None, *, read_env=None) -> Path | None:
    """Chỉ đọc biến được khai, dùng chung cho bộ cài và bước đầu khi chạy."""
    read = read_env if read_env is not None else lambda name: secret_env(name, repo)
    if kind == "voice":
        return _declared_voice_paths(read)[0]
    return (_duong_tram_ngoai(read("VIDEO_STATION"), "VIDEO_STATION")
            or _duong_tram_ngoai(read("VIDEO_ROOT"), "VIDEO_ROOT"))


def _opcos_external_station(repo_key, env, repo) -> Path | None:
    root = opcos_root(env, allow_home=False)
    if root is None:
        if repo is not None and opcos_root(env, allow_home=False, repo=repo) is not None:
            raise StudioPathsError(f"WS_BAD_CONFIG: {repo_key}: thiếu OPCOS_ROOT hoặc OPCOS_WORKSPACES "
                                   "cho bản cài trong cây plugins của OpcOS")
        return None
    resolver = root / "system/operations/lib/ws_resolve.py"
    source = f"WS_BAD_CONFIG: ws_resolve.py cho {repo_key} (OPCOS_ROOT={root})"
    if not resolver.is_file():
        raise StudioPathsError(f"{source}: không tìm thấy bộ phân giải; kiểm OPCOS_ROOT/OPCOS_WORKSPACES")
    child_env = {**env, "OPCOS_ROOT": str(root), "PYTHONIOENCODING": "utf-8"}
    workspaces = (env.get("OPCOS_WORKSPACES") or "").strip()
    if workspaces:
        child_env["OPCOS_WORKSPACES"] = str(Path(workspaces).expanduser().absolute())
    try:
        result = subprocess.run(
            [sys.executable, "-B", str(resolver), "station", repo_key],
            env=child_env, capture_output=True, encoding="utf-8", timeout=30,
        )
    except (OSError, UnicodeError, subprocess.TimeoutExpired) as error:
        raise StudioPathsError(f"{source}: không chạy được bộ phân giải") from error
    if result.returncode:
        raise StudioPathsError(f"{source}: mã thoát {result.returncode}")
    lines = result.stdout.splitlines()
    if len(lines) != 1 or "\x00" in lines[0] or not Path(lines[0]).is_absolute():
        raise StudioPathsError(f"{source}: bộ phân giải phải trả đúng một đường tuyệt đối")
    path = Path(lines[0])
    if not path.is_dir():
        raise StudioPathsError(f"{source}: đường trả về không phải thư mục trạm đang tồn tại")
    return path.resolve()


def _tram_ngoai(kind, repo_key, repo, env) -> Path | None:
    """Các nấc phân giải sau biến tường minh."""
    # Môi trường giả do bên gọi truyền vào không được dò repo thật khi không chỉ định repo.
    use_repo = repo is not None or env is None
    key = f"{kind}_station"
    local = _duong_tram_ngoai(local_config(repo).get(key), f"{LOCAL_CONFIG}#{key}") if use_repo else None
    if local is not None:
        return local
    detected_repo = (repo or repo_root()) if use_repo else None
    mapped = _opcos_external_station(repo_key, os.environ if env is None else env, detected_repo)
    if mapped is not None:
        return mapped
    return tram_anh_em(repo_key, repo) if use_repo else None


def _voice_paths(repo, env, read_env) -> tuple[Path | None, Path | None]:
    read = read_env if read_env is not None else (env.get if env is not None else
                                                  lambda name: secret_env(name, repo))
    station, engine = _declared_voice_paths(read)
    if station is None:
        station = _tram_ngoai("voice", REPO_GIONG, repo, env)
    return station, engine


def voice_station(repo=None, *, env=None, read_env=None) -> Path | None:
    """Trạm giọng từ biến khai → studio.local.json → OpcOS v2 → repo anh em."""
    return _voice_paths(repo, env, read_env)[0]


def voice_engine_dir(repo=None, *, env=None, read_env=None) -> Path | None:
    """Đường engine cũ, dùng chung quy tắc chọn trạm với `voice_station`."""
    station, engine = _voice_paths(repo, env, read_env)
    return (engine or station / "omnivoice") if station is not None else None


def video_station(repo=None, *, env=None, read_env=None) -> Path | None:
    """Trạm video: `VIDEO_STATION` → `VIDEO_ROOT` (tên cũ) → `studio.local.json: video_station`
    → OpcOS v2 → repo anh em → None."""
    if env is not None and read_env is None:
        read_env = env.get
    return (declared_external_station("video", repo, read_env=read_env)
            or _tram_ngoai("video", REPO_VIDEO, repo, env))


# ── repo anh em: suy từ THƯ MỤC CHA của bản clone, không từ một tên thư mục cố định ─────
#
# Máy nào cũng được clone các repo vào một thư mục tuỳ ý (`Code`, `Repo`, `D:\du-an`…).
# Tên thư mục cha KHÔNG phải hằng số của chương trình: mọi đường tới repo anh em suy ra từ
# vị trí thật của bản clone đang chạy. Repo anh em được nhận bằng DẤU HIỆU NỘI DUNG
# (`pyproject.toml: name`), nên đổi tên thư mục clone (`agent-voice-studio-2`) vẫn nhận ra.
REPO_GIONG = "agent-voice-studio"
REPO_VIDEO = "agent-video-studio"
_TEN_DU_AN = re.compile(r'^\s*name\s*=\s*["\']([^"\']+)["\']', re.M)


def thu_muc_cha(repo=None) -> Path | None:
    """Thư mục CHA chứa bản clone repo này (nơi các repo anh em nằm cạnh nhau)."""
    repo = Path(repo) if repo else repo_root()
    return repo.resolve().parent if repo else None


def _ten_du_an(d: Path) -> str | None:
    """`[project] name` trong `<d>/pyproject.toml`; None nếu không có/không đọc được."""
    f = d / "pyproject.toml"
    try:
        if not f.is_file():
            return None
        m = _TEN_DU_AN.search(f.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return None
    return m.group(1).strip() if m else None


def repo_anh_em(ten: str, repo=None) -> Path | None:
    """Bản clone `ten` (vd `agent-voice-studio`) nằm CÙNG thư mục cha với repo này.

    Thử thư mục cùng tên trước (rẻ), rồi quét một tầng các thư mục con của thư mục cha.
    Cả hai đều phải qua dấu hiệu nội dung — một thư mục trùng tên mà không phải repo đó
    thì không được nhận. Không có ⇒ None (người gọi rơi về nấc sau)."""
    goc = Path(repo).resolve() if repo else repo_root()
    cha = thu_muc_cha(goc)
    if not cha or not cha.is_dir():
        return None
    ung = [cha / ten]
    try:
        ung += sorted(d for d in cha.iterdir()
                      if d.name != ten and not d.name.startswith(".") and d.is_dir())
    except OSError:
        pass
    for d in ung:
        if d.is_dir() and d.resolve() != goc and _ten_du_an(d) == ten:
            return d.resolve()
    return None


def tram_cua_repo(r: Path) -> Path | None:
    """Trạm mà một repo anh em đã CHỌN: `studio.local.json: station_path` (tương đối tính
    từ repo đó) → `<repo>/workspaces/` (bố cục mới) → `<repo>/workspace/` (bố cục cũ số ít)
    nếu có thư mục. Chưa chọn/chưa init ⇒ None — không đoán."""
    try:
        lc = _doc_json(Path(r) / LOCAL_CONFIG)
    except StudioPathsError:
        return None
    sp = str(lc.get("station_path") or "").strip()
    if sp and not _la_ten_nhung(sp, lc):
        q = Path(sp).expanduser()
        q = q if q.is_absolute() else Path(r) / q
        return q.resolve() if q.is_dir() else None
    for q in (Path(r) / WORKSPACE, Path(r) / WORKSPACE_CU):
        if q.is_dir():
            return q.resolve()
    return None


def tram_anh_em(ten: str, repo=None) -> Path | None:
    """Trạm của repo anh em `ten` (xem `repo_anh_em`, `tram_cua_repo`); None nếu không có."""
    r = repo_anh_em(ten, repo)
    return tram_cua_repo(r) if r else None


# ── đường repo web (`brand.repo`, `web_target.repo`, `WEB_REPO_DIR`) ──────────────────
_BIEN_TRONG_DUONG = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")


def duong_repo_web(gia, repo=None, nguon: str = "repo") -> Path:
    """Đường tới một repo web khai trong cấu hình, KHÔNG giả định thư mục cha của máy nào.

        `${TÊN}`   → giá trị biến (môi trường → `<repo>/.env` khi embedded, như `secret_env`)
        `~`        → thư mục nhà
        tương đối  → tính theo THƯ MỤC CHA của bản clone repo này (vd `news/ai` →
                     `<thư mục chứa các repo>/news/ai`)

    Biến chưa đặt hoặc đường rỗng ⇒ `StudioPathsError` nêu đúng tên biến và nơi khai —
    không để một `${X}` sống sót thành tên thư mục thật."""
    s = str(gia or "").strip()
    if not s:
        raise StudioPathsError(f"{nguon}: đường repo web rỗng")

    def _thay(m):
        v = secret_env(m.group(1), repo)
        if not v:
            raise StudioPathsError(
                f"{nguon}: {s!r} dùng biến {m.group(1)} nhưng biến chưa đặt — đặt nó ở biến "
                f"môi trường hoặc trong <repo>/.env (chế độ embedded)")
        return v
    s = _BIEN_TRONG_DUONG.sub(_thay, s)
    q = Path(s).expanduser()
    if q.is_absolute():
        return q.resolve()
    if re.match(r"^[A-Za-z]:[\\/]", s):
        return q                    # đường ổ đĩa Windows đọc trên máy khác: giữ nguyên
    cha = thu_muc_cha(repo)
    if not cha:
        raise StudioPathsError(
            f"{nguon}: {s!r} là đường tương đối (tính theo thư mục cha của repo) nhưng không "
            f"xác định được bản clone repo — đặt MARKETING_STUDIO_HOME hoặc viết đường tuyệt đối")
    return (cha / q).resolve()


def _no_duong(p: str, src: Path) -> Path:
    """Mở rộng ~ và ${BIEN}; đường tương đối tính theo thư mục chứa CHANNELS.md."""
    p = os.path.expandvars(str(p)).strip()
    q = Path(p).expanduser()
    return kiem_dich(q if q.is_absolute() else src / q, source="kênh trong CHANNELS.md")


def channels(station=None) -> list[dict]:
    """Đọc CHANNELS.md. Mỗi mục có thêm khoá `dir` = Path đã phân giải.

    Không có CHANNELS.md -> trả [] (STATION rỗng là trạng thái hợp lệ, không phải lỗi).
    """
    src = root(station)
    so = kiem_dich(src / SO_KENH, source="sổ kênh", within=src)
    if not so.is_file():
        return []
    import md_io

    fm, _ = md_io.read_fm(so)
    ra = []
    for c in (fm.get("channels") or []):
        c = dict(c)
        c["dir"] = _no_duong(c.get("path", ""), src)
        ra.append(c)
    return ra


def channel_dir(channel_id: str, station=None) -> Path:
    for c in channels(station):
        if c.get("id") == channel_id:
            return c["dir"]
    raise KeyError(f"không có kênh {channel_id!r} trong {root(station) / SO_KENH}. "
                   f"Kênh phải được khai ở đó, kể cả khi nằm ngoài STATION.")


def _di_len(bat_dau, moc: str) -> Path:
    p = Path(bat_dau).resolve()
    for q in [p, *p.parents]:
        if (q / moc).is_file():
            return q
    raise FileNotFoundError(f"đi lên từ {p} không thấy {moc}")


def channel_of(path) -> Path:
    """Thư mục kênh chứa `path` (tìm ngược lên tới file có channel.yml)."""
    return _di_len(path, MOC_KENH)


def campaign_of(path) -> Path:
    """Thư mục chiến dịch chứa `path`."""
    return _di_len(path, MOC_CHIEN_DICH)


def campaigns(channel_dir_: Path) -> list[Path]:
    """Mọi thư mục chiến dịch của một kênh (có campaign.md), sắp theo tên."""
    return sorted(d for d in Path(channel_dir_).iterdir()
                  if d.is_dir() and (d / MOC_CHIEN_DICH).is_file())


def posts(campaign_dir: Path) -> list[Path]:
    """Mọi thư mục bài của một chiến dịch (có meta.json)."""
    return sorted(d for d in Path(campaign_dir).iterdir()
                  if d.is_dir() and (d / "meta.json").is_file())


# Hậu tố post_id theo nền tảng × định dạng. post_id = "<content_id>-<hậu tố>".
HAU_TO = {
    ("web_blog", "blog_article"): "web",
    ("youtube", "youtube_video"): "yt",
    ("youtube", "youtube_short"): "short",
    ("facebook", "facebook_post"): "fb",
    ("facebook", "reel"): "reel",
    ("facebook", "carousel"): "car",
    ("facebook", "infographic"): "info",
}

# Neo trong content.md mà mỗi định dạng lấy text từ đó.
NEO = {
    "blog_article": "post:blog_article",
    "youtube_video": "post:youtube_desc",
    "youtube_short": "post:youtube_short",
    "facebook_post": "post:facebook_post",
    "reel": "post:reel",
    "carousel": "post:carousel",
    "infographic": "post:infographic",
}


def post_id(content_id: str, channel: str, post_format: str) -> str:
    hau = HAU_TO.get((channel, post_format))
    if not hau:
        raise KeyError(f"chưa khai hậu tố cho ({channel}, {post_format}) — thêm vào HAU_TO")
    return f"{content_id}-{hau}"


if __name__ == "__main__":
    try:
        if len(sys.argv) == 3 and sys.argv[1] == "--external-stations":
            repo = Path(sys.argv[2])
            # Get-EnvVar của runner giữ thứ tự tiến trình, registry User và .env.
            sys.stdin.reconfigure(encoding="utf-8-sig")
            try:
                supplied = json.load(sys.stdin)
            except ValueError as error:
                raise StudioPathsError("studio_paths.py: đầu vào trạm giọng/video phải là JSON UTF-8") from error
            if not isinstance(supplied, dict):
                raise StudioPathsError("studio_paths.py: đầu vào trạm giọng/video phải là một object JSON")
            voice = voice_station(repo, read_env=supplied.get)
            video = video_station(repo, read_env=supplied.get)
            print(json.dumps({"voice": str(voice) if voice else None,
                              "video": str(video) if video else None}))
            sys.exit(0)
        kho_kenh, nguon = resolve_station()
        if nguon == "channels_root":
            require_channels_registry(kho_kenh)
        print(kho_kenh)
    except SC.StationMissing as error:
        print(error, SC.GOI_Y_DU_LIEU_CU, file=sys.stderr)
        sys.exit(error.code)
    except StudioPathsError as error:
        print(error, file=sys.stderr)
        sys.exit(error.code)
