# -*- coding: utf-8 -*-
"""Skill của repo nằm ở ĐÚNG MỘT thư mục `skills/`, và mọi đường nó nhắc đều mở được.

Bản skill thứ hai (bản chép hay lối vào cho riêng một host) làm host thấy mỗi skill hai lần khi
đã cài plugin. Đường tương đối sai thì agent không mở được tài liệu, mà không có lỗi nào hiện ra.
"""
import importlib.util
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"

# Đường viết theo gốc repo: `knowledge/…`, `scripts/…`, `.agents/…`, `skills/…`
GOC_REPO = r"(?:scripts|templates|knowledge|workflows|output_styles|\.agents|skills|docs|examples)/"


# Đường thuộc repo KHÁC, chỉ nhắc để tra khi đã cài plugin đó.
NGOAI_REPO = {("skills/content-production/references/source-depth.md",
               "skills/02-cowriter/references/05-source-attribution.md")}


def _tai_lieu_skill() -> list[Path]:
    ds = sorted(SKILLS.rglob("*.md"))
    assert any(f.name == "SKILL.md" for f in ds), "không thấy SKILL.md nào dưới skills/"
    return ds


@pytest.mark.skipif(not (shutil.which("git") and (ROOT / ".git").exists()),
                    reason="cần bản clone git")
def test_chi_mot_thu_muc_skill():
    r = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                       cwd=ROOT, capture_output=True, check=True, timeout=60)
    ds = [p for p in r.stdout.decode("utf-8").split("\0")
          if Path(p).name == "SKILL.md" and (ROOT / p).is_file()]
    assert ds, "không thấy SKILL.md nào — cổng đang quét hụt"
    lac = [p for p in ds if not re.fullmatch(r"skills/[^/]+/SKILL\.md", p)]
    assert not lac, "SKILL.md ngoài skills/<tên>/:\n  " + "\n  ".join(lac)


def _duong_trong(f: Path):
    """Sinh (chuỗi đã viết, đích phải tồn tại) cho mọi đường nhắc trong một tài liệu skill."""
    t = f.read_text(encoding="utf-8")
    for d in re.findall(r"\]\(([^)\s]+)\)", t):
        if not re.match(r"[a-z]+:|#", d):
            yield d, f.parent / d.split("#")[0]
    for d in re.findall(r"`([^`\s]+)`", t):
        if any(c in d for c in "<>*{}$…"):
            continue                      # mẫu có chỗ trống
        d_sach = re.sub(r":\d+(?:-\d+)?$", "", d).split("#")[0]   # bỏ số dòng `file:38-52`
        if re.match(r"(?:\.\./|references/)", d_sach):
            yield d, f.parent / d_sach
        elif re.match(GOC_REPO, d_sach):
            yield d, ROOT / d_sach
    for d in re.findall(r"(?<![\w./\\-])(scripts/[\w./-]+\.(?:py|ps1|md))", t):
        yield d, ROOT / d


def test_moi_duong_trong_skill_deu_mo_duoc():
    hong, da_kiem = [], 0
    for f in _tai_lieu_skill():
        for viet, dich in _duong_trong(f):
            if (f.relative_to(ROOT).as_posix(), viet) in NGOAI_REPO:
                continue
            da_kiem += 1
            if not dich.exists():
                hong.append(f"{f.relative_to(ROOT).as_posix()} → {viet}")
    assert da_kiem >= 20, f"chỉ kiểm được {da_kiem} đường — regex hỏng?"
    assert not hong, "skill trỏ vào chỗ không có:\n  " + "\n  ".join(sorted(set(hong)))


def _nap_scripts(monkeypatch):
    for d in ("lib", "pipeline"):
        monkeypatch.syspath_prepend(str(ROOT / "scripts" / d))


def test_duong_lui_cua_agent_call_tim_thay_skill_trong_repo(monkeypatch):
    _nap_scripts(monkeypatch)
    import studio_paths
    # `scripts/pipeline/agent_call.py` là CLI trùng tên: nạp lớp lib theo đường file, tên riêng.
    spec = importlib.util.spec_from_file_location("agent_call_lib", ROOT / "scripts" / "lib" / "agent_call.py")
    AC = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, AC)
    spec.loader.exec_module(AC)
    monkeypatch.setattr(studio_paths, "repo_root", lambda: ROOT)
    roots = AC.skill_roots({})
    assert roots == [SKILLS]
    assert AC.find_skill("marketing-routing", roots) == SKILLS / "marketing-routing" / "SKILL.md"


def test_doctor_dem_du_skill_va_NOT_CHECKED_cho_tung_host(monkeypatch):
    """Doctor đếm được skill; việc host nạp skill thì KHÔNG — phải nói NOT_CHECKED, không xanh."""
    _nap_scripts(monkeypatch)
    import doctor as DR
    monkeypatch.setenv("MARKETING_STUDIO_HOME", str(ROOT))
    so = DR.So()
    DR.kham_host(so, ROOT / "workspace")
    assert so.code == 0 and not so.fail
    so_skill = len(list(SKILLS.glob("*/SKILL.md")))
    assert any(f"skill: {so_skill} skill ở skills/" in x for x in so.info), so.info
    assert [h for h in DR.HOSTS if any(f"host {h}:" in x for x in so.not_checked)] == list(DR.HOSTS)
