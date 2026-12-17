#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tạo MỘT kênh mới và ghi địa chỉ nó vào CHANNELS.md.

⚠️ `--path` KHÔNG CÓ GIÁ TRỊ MẶC ĐỊNH, và đó là chủ ý.

Chỗ lưu kênh là quyết định của người, không phải của máy: kênh có thể cần nằm trên ổ khác,
trong thư mục công ty, hay trong một kho được đồng bộ riêng. Agent đoán hộ rồi tạo ra một
cây thư mục ở chỗ người dùng không ngờ tới là bắt họ đi dọn.

Thiếu `--path` → exit 3 và in ra đúng câu cần hỏi. Agent gặp mã 3 thì HỎI NGƯỜI DÙNG,
không tự chọn.
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
import md_io  # noqa: E402
import studio_paths as SP  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
TPL = REPO / "templates"
# Cây mẫu phản chiếu ĐÚNG hình dạng một trạm thật — mở `templates/station/` ra là thấy
# ngay kênh lồng chiến dịch lồng bài. Trước đây 15 file nằm phẳng một chỗ, đọc tên phải
# tự đoán cái nào lồng trong cái nào.
TPL_STATION = TPL / "station"
TPL_KENH    = TPL_STATION / "_channel"
TPL_CAM     = TPL_KENH / "_campaign"
TPL_BAI     = TPL_CAM / "_content"

CAU_HOI = """Chưa biết lưu kênh ở đâu.

HỎI NGƯỜI DÙNG: "Anh muốn lưu kênh này ở đâu?"
  · trong STATION  → --path ./<ten-kenh>
  · nơi khác       → --path "D:/duong/dan/rieng"   (kênh KHÔNG bắt buộc nằm trong STATION;
                                                     CHANNELS.md sẽ giữ địa chỉ)
Đừng tự chọn hộ."""


PLATFORM_HOP_LE = {"web_blog", "youtube", "facebook"}


def _loc_platforms(yml: str, giu: list[str]) -> str:
    """Bỏ khỏi `channel.yml` những mục `- channel: X` không nằm trong `giu`.

    Cắt theo dòng, không dùng thư viện YAML: `yaml.safe_dump` sẽ **xoá sạch chú thích**, mà
    chú thích trong file này chính là phần giải thích vì sao mỗi trường tồn tại — thứ người
    mở file ra cần đọc nhất.
    """
    ra, bo = [], False
    for d in yml.splitlines():
        if d.startswith("  - channel:"):
            bo = d.split(":", 1)[1].strip() not in giu
        elif bo and d and not d[0].isspace():
            bo = False          # hết khối platforms
        if not bo:
            ra.append(d)
    return "\n".join(ra) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Tạo kênh mới.")
    ap.add_argument("--id", required=True, help="a-z0-9- ; cũng là tên thư mục")
    ap.add_argument("--label", required=True)
    ap.add_argument("--path", default=None, help="BẮT BUỘC — hỏi người dùng, đừng đoán")
    ap.add_argument("--station", default=None)
    ap.add_argument("--platforms", default="web_blog,youtube,facebook",
                    help="nền tảng kênh này đăng, phân tách bằng dấu phẩy")
    ap.add_argument("--home-domain", default="")
    ap.add_argument("--owner", default="")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)

    if not a.path:
        sys.stderr.write(CAU_HOI + "\n")
        return 3
    if not a.id.replace("-", "").isalnum() or a.id != a.id.lower():
        sys.stderr.write(f"--id phải là a-z0-9- viết thường: {a.id!r}\n")
        return 2

    chon = [x.strip() for x in a.platforms.split(",") if x.strip()]
    la = [x for x in chon if x not in PLATFORM_HOP_LE]
    if la:
        sys.stderr.write(f"--platforms có giá trị lạ: {la}. Hợp lệ: "
                         f"{', '.join(sorted(PLATFORM_HOP_LE))}\n")
        return 2
    can_web = {"build-index.ps1": "web_blog", "subscribe.gs": "web_blog",
               "send_newsletter.py": "web_blog", "build_yt_desc.py": "youtube"}
    scripts = [name for name, platform in can_web.items()
               if platform in chon and (TPL_KENH / name).is_file()]
    try:
        station = SP.root(a.station)
        declared = Path(a.path).expanduser()
        # Chỉ đường tuyệt đối được khai làm kênh ngoài.
        inside = (not declared.is_absolute()
                  or Path(os.path.abspath(declared)).is_relative_to(station))
        dest = SP.kiem_dich(station / declared, source="thư mục kênh",
                            within=station if inside else None)
        for name in ("continuity.json", "channel.yml", "CAMPAIGNS.md"):
            SP.kiem_tep_ghi(dest / name, within=dest)
        for name in ("brand.md", *scripts):
            SP.kiem_tep_ghi(dest / name, within=dest, allow_existing=True)
        so = SP.kiem_tep_ghi(station / "CHANNELS.md", within=station, allow_existing=True)
    except SP.StudioPathsError as error:
        sys.stderr.write(f"{error}\n")
        return 2

    # Mã kênh đã có trong SỔ = kênh đã tồn tại, dù ở đường khác. Trước bản vá này script chỉ
    # kiểm ĐÍCH MỚI, rồi lặng lẽ thay dòng cũ trong CHANNELS.md bằng đường mới — kênh thật với
    # mọi chiến dịch biến mất khỏi index.html, check_tree và Excel mà không dòng nào báo, vì
    # mọi script tìm kênh QUA SỔ chứ không dò thư mục. Đổi chỗ kênh = sửa `path` trong sổ.
    create_ledger = not so.is_file()
    if not create_ledger:
        fm_cu, _ = md_io.read_fm(so)
        trung = [c for c in (fm_cu.get("channels") or []) if c.get("id") == a.id]
        if trung:
            sys.stderr.write(
                f"mã kênh {a.id!r} đã có trong {so}, đang trỏ {trung[0].get('path')!r}.\n"
                f"Tạo lại sẽ XOÁ đăng ký cũ — kênh đó biến mất khỏi mọi công cụ mà không báo.\n"
                f"Đổi chỗ kênh thì sửa `path` trong CHANNELS.md; kênh khác thì đổi --id.\n")
            return 2

    if a.dry_run:
        print(f"  [dry-run] sẽ tạo {dest} và thêm dòng vào {station / 'CHANNELS.md'}")
        return 0

    # --- thư mục kênh
    # Thư mục kênh chỉ có FILE PHẲNG + các thư mục chiến dịch. profile/ và memory/ trước
    # đây mỗi cái chứa đúng MỘT file — lồng thêm một cấp chỉ để phải bấm thêm một lần.
    dest.mkdir(parents=True, exist_ok=True)
    with (dest / "continuity.json").open("x", encoding="utf-8", newline="\n") as file:
        file.write("[]\n")

    yml = (TPL_KENH / "channel.yml").read_text(encoding="utf-8")
    yml = (yml.replace("id: ten-kenh", f"id: {a.id}")
              .replace('label: "Tên kênh đọc được"', f'label: "{a.label}"')
              .replace("created: 2026-01-01", f"created: {date.today()}"))
    if a.home_domain:
        yml = yml.replace("home_domain: example.vn", f"home_domain: {a.home_domain}")
    if a.owner:
        yml = yml.replace('owner: "Người phụ trách"', f'owner: "{a.owner}"')

    # --platforms: trước bản vá này CỜ NÀY BỊ BỎ QUA HOÀN TOÀN — người dùng khai
    # `--platforms web_blog` rồi nhận về một channel.yml có đủ ba nền tảng, không ai báo.
    # Cờ khai ra mà không làm gì tệ hơn không có cờ: nó nói dối về việc mình đã làm.
    if set(chon) != PLATFORM_HOP_LE:
        yml = _loc_platforms(yml, chon)
    with (dest / "channel.yml").open("x", encoding="utf-8", newline="\n") as file:
        file.write(yml)

    campaign = (TPL_KENH / "CAMPAIGNS.md").read_text(encoding="utf-8")
    campaign = (campaign.replace("channel: ten-kenh", f"channel: {a.id}")
              .replace("updated: 2026-01-01", f"updated: {date.today()}")
              .replace("# Sổ chiến dịch — Tên kênh", f"# Sổ chiến dịch — {a.label}"))
    with (dest / "CAMPAIGNS.md").open("x", encoding="utf-8", newline="\n") as file:
        file.write(campaign)

    # `brand.md` — hồ sơ kênh cho NGƯỜI đọc: nhận diện, giọng, chính kiến, cái không làm.
    #
    # Trước 07/09/2026 chỗ này sinh `profile.md`, và câu chữ nhận diện (tagline, welcome…)
    # nằm ở một `brand.json` riêng. Hai file cho một thứ nghĩa là sớm muộn chúng nói khác
    # nhau. Nay gộp làm một; khoá MÁY thì về `channel.yml:brand`.
    #
    # Bước viết bài đọc file này FAIL-CLOSED: đọc không được thì DỪNG, không viết tiếp với
    # chính kiến rỗng. Ba bài đầu của một kênh cũ từng viết với chính kiến rỗng suốt mà
    # không ai biết, vì tham số là optional và script im lặng chạy tiếp.
    if not (dest / "brand.md").exists():
        mau = TPL_KENH / "brand.md"
        if mau.is_file():
            fm_b, body_b = md_io.read_fm(mau)
            fm_b.update({"channel": a.id, "label": a.label})
            md_io.write_fm(dest / "brand.md", fm_b,
                           body_b.replace("<Tên kênh>", a.label), create=True)
        else:
            with (dest / "brand.md").open("xb") as file:
                file.write((TPL_KENH / "channel.yml").read_bytes())

    # ── Script cấp kênh: chỉ chép khi kênh THẬT SỰ có nền tảng cần tới chúng.
    #
    # Kênh chỉ đăng YouTube (audio truyện chẳng hạn) mà nhận `build-index.ps1` và
    # `subscribe.gs` thì mang theo bốn file không ai chạy — sáu tháng sau không ai dám xoá
    # vì không biết chúng có được dùng không. Thà thiếu rồi chép thêm, hơn là thừa rồi ngại.
    #
    # `build-index.ps1` được chưng cất TỪ BẢN ĐANG CHẠY THẬT (13 số tuần), không phải viết
    # mới: chạy lại nó trên repo cũ ra HTML trùng từng byte (md5 71d13765d65727b0).
    # Nhận diện đọc từ bản chụp `-Config`; không có thì dùng mặc định trong file.
    for name in scripts:
        if not (dest / name).exists():
            with (dest / name).open("xb") as file:
                file.write((TPL_KENH / name).read_bytes())

    # --- ghi vào sổ kênh
    fm, body = md_io.read_fm(TPL_STATION / "CHANNELS.md" if create_ledger else so)
    if create_ledger:
        fm["channels"] = []
        body = body.replace("## ten-kenh\nKênh này của ai, đăng ở đâu, vì sao tách riêng.\n", "")

    ds = [c for c in (fm.get("channels") or []) if c.get("id") != a.id]
    try:
        p_ghi = "./" + str(dest.relative_to(station)).replace("\\", "/")
    except ValueError:
        p_ghi = str(dest).replace("\\", "/")      # kênh nằm NGOÀI station -> đường tuyệt đối
    ds.append({"id": a.id, "label": a.label, "path": p_ghi, "status": "active", "note": ""})
    fm["channels"] = ds
    fm["updated"] = str(date.today())
    station.mkdir(parents=True, exist_ok=True)
    md_io.write_fm(so, fm, body, create=create_ledger)

    print(f"  kênh   : {dest}")
    print(f"  sổ kênh: {so}  ({len(ds)} kênh)")
    print(f"  tiếp   : new_campaign.py --channel {a.id} --id CMP-YYMM-slug --name \"…\" --prefix XXX")
    print("  token  : channel.yml mới khai tên biến MẪU — nối vào tài khoản thật theo")
    print("           knowledge/toolchains/SECRETS.md. Cấu hình giữ TÊN BIẾN, không giữ giá trị.")
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    raise SystemExit(main())
