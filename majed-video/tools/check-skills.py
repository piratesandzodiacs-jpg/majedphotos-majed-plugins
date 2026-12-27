#!/usr/bin/env python3
"""فحص تلقائي لكل سكلات majed-video — بلا ما يشغّل أي مونتاج ولا يحتاج ملفات فيديو.

    python3 tools/check-skills.py          # كل الفحوص
    python3 tools/check-skills.py --quick  # بدون فحص صياغة الكود

يفحص:
  1. frontmatter كل SKILL.md: name = اسم المجلد، description موجود وطوله ≤ 1024.
  2. كل مسار (references/ scripts/ motion/ studio/ onboarding/) مذكور بأي SKILL.md
     أو أي ملف references/*.md موجود فعلاً داخل video-ad-editor.
  3. صياغة الكود: Python (compile) · Bash (bash -n) · JS/MJS (node --check) · JSON.
  4. تطابق الإصدار: video-ad-editor/VERSION = .claude-plugin/plugin.json (أو هو + لاحقة fork).
  5. عدد السكلات المذكور بوصف plugin.json / marketplace.json = عدد مجلدات السكلات.
  6. باقي البلقنز بجذر المستودع (مثل site-security): نفس فحص frontmatter والمسارات وصياغة الكود،
     وكل بلقن بـ marketplace.json له plugin.json سليم واسمه مطابق.

يطلع بكود 1 لو فيه أي خطأ (❌)، والتحذيرات (⚠️) ما توقف.
يشتغل تلقائياً بكل push / pull request من .github/workflows/check-skills.yml (بجذر المستودع)
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ENGINE = REPO / "video-ad-editor"
QUICK = "--quick" in sys.argv

errors: list[str] = []
warnings: list[str] = []


def rel(p: Path) -> str:
    return str(p.relative_to(REPO))


# ---------- 1. frontmatter ----------
skill_dirs = sorted(p.parent for p in REPO.glob("*/SKILL.md"))
print(f"• السكلات: {len(skill_dirs)} — " + "، ".join(d.name for d in skill_dirs))

def check_frontmatter(d: Path) -> None:
    text = (d / "SKILL.md").read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        errors.append(f"{d.name}/SKILL.md: ما فيه frontmatter بين ---")
        return
    fm = {}
    for line in m.group(1).splitlines():
        if ":" in line and not line.startswith(" "):
            k, v = line.split(":", 1)
            fm[k.strip()] = v.strip()
    if fm.get("name") != d.name:
        errors.append(f"{d.name}/SKILL.md: name = {fm.get('name')!r} لازم يساوي اسم المجلد")
    desc = fm.get("description", "")
    if not desc:
        errors.append(f"{d.name}/SKILL.md: description فاضي")
    elif len(desc) > 1024:
        errors.append(f"{d.name}/SKILL.md: description طوله {len(desc)} (الحد 1024)")
    n_lines = len(text.splitlines())
    if n_lines > 500:
        warnings.append(f"{d.name}/SKILL.md: {n_lines} سطر — طويل (يفضّل < 500)")


for d in skill_dirs:
    check_frontmatter(d)

# ---------- 2. المسارات المذكورة ----------
PATH_RE = re.compile(r"(?<![\w/.-])((?:references|scripts|motion|studio|onboarding)/[A-Za-z0-9_./-]*[A-Za-z0-9_/])")
docs = [d / "SKILL.md" for d in skill_dirs] + sorted((ENGINE / "references").glob("*.md")) \
    + [ENGINE / "motion" / "README.md", ENGINE / "motion" / "ENGINE-API.md", ENGINE / "studio" / "README.md"]
missing: dict[str, set[str]] = {}
checked = 0
for doc in docs:
    for ref in set(PATH_RE.findall(doc.read_text(encoding="utf-8"))):
        ref = ref.rstrip("/.")
        checked += 1
        target = ENGINE / ref
        # مقبول: ملف/مجلد موجود، أو اسم بلا امتداد لأداة تنبني (scripts/hdr2sdr ← hdr2sdr.swift)
        if target.exists() or any(target.parent.glob(target.name + ".*")):
            continue
        # سكل عنده references/ خاص فيه (مثل land-to-villa)
        if (doc.parent / ref).exists():
            continue
        missing.setdefault(ref, set()).add(rel(doc))
print(f"• المسارات المذكورة: فحصت {checked}")
for ref, where in sorted(missing.items()):
    warnings.append(f"مسار مو موجود: {ref}  ← مذكور في {', '.join(sorted(where))}")

# ---------- 3. صياغة الكود ----------
if not QUICK:
    files = [p for p in ENGINE.rglob("*") if p.is_file() and "vendor" not in p.parts and "node_modules" not in p.parts]
    files += [p for p in (REPO / "tools").glob("*") if p.is_file()]
    files += list(REPO.glob(".claude-plugin/*.json"))
    counts = {"py": 0, "sh": 0, "js": 0, "json": 0}
    node = shutil.which("node")
    for p in sorted(files):
        sfx = p.suffix
        try:
            if sfx == ".py":
                counts["py"] += 1
                compile(p.read_text(encoding="utf-8"), str(p), "exec")
            elif sfx == ".sh":
                counts["sh"] += 1
                r = subprocess.run(["bash", "-n", str(p)], capture_output=True, text=True)
                if r.returncode:
                    errors.append(f"Bash: {rel(p)}: {r.stderr.strip()}")
            elif sfx in (".js", ".mjs") and node:
                counts["js"] += 1
                r = subprocess.run([node, "--check", str(p)], capture_output=True, text=True)
                if r.returncode:
                    first = next((l for l in r.stderr.splitlines() if "Error" in l), r.stderr.strip()[:200])
                    errors.append(f"JS: {rel(p)}: {first}")
            elif sfx == ".json":
                counts["json"] += 1
                json.loads(p.read_text(encoding="utf-8"))
        except SyntaxError as e:
            errors.append(f"Python: {rel(p)}:{e.lineno}: {e.msg}")
        except json.JSONDecodeError as e:
            errors.append(f"JSON: {rel(p)}:{e.lineno}: {e.msg}")
    print(f"• صياغة الكود: Python {counts['py']} · Bash {counts['sh']} · JS {counts['js']} · JSON {counts['json']}"
          + ("" if node else "  (node مو موجود — تخطيت JS)"))

# ---------- 4. الإصدار ----------
plugin = json.loads((REPO / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
ver = (ENGINE / "VERSION").read_text(encoding="utf-8").strip()
pver = plugin.get("version", "")
# نسخة مخصّصة (fork) مسموحة: plugin.json = VERSION + "-لاحقة" (مثل 6.8.1-trd.1)،
# وVERSION يبقى رقم الأصل لأن 00_setup.sh يقارنه بآخر إصدار upstream.
if pver != ver and not pver.startswith(ver + "-"):
    errors.append(f"الإصدار: VERSION = {ver} لكن plugin.json = {pver}")
print(f"• الإصدار: {pver} (VERSION = {ver})")

# ---------- 5. عدد السكلات بالأوصاف ----------
market = json.loads((REPO / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))
for name, desc in [("plugin.json", plugin.get("description", ""))] + \
        [("marketplace.json", p.get("description", "")) for p in market.get("plugins", [])]:
    m = re.search(r"\b(\d+)\s+skills\b", desc)
    if m and int(m.group(1)) != len(skill_dirs):
        errors.append(f"{name}: الوصف يقول {m.group(1)} skills لكن الموجود {len(skill_dirs)}")

# ---------- 6. باقي البلقنز بالمستودع (مثل site-security) ----------
# بس البلقنز المذكورة بـ marketplace.json بجذر المستودع (مو .claude/skills المركّبة)
ROOT = REPO.parent
root_market = ROOT / ".claude-plugin" / "marketplace.json"
market_entries = json.loads(root_market.read_text(encoding="utf-8")).get("plugins", []) if root_market.exists() else []
plugin_dirs = [(ROOT / e.get("source", "")).resolve() for e in market_entries]
other_dirs = sorted(s.parent for pd in plugin_dirs if pd != REPO for s in pd.glob("skills/*/SKILL.md"))
print(f"• سكلات البلقنز الثانية: {len(other_dirs)} — " + "، ".join(d.name for d in other_dirs))
for d in other_dirs:
    check_frontmatter(d)
    for doc in [d / "SKILL.md"] + sorted((d / "references").glob("*.md")):
        for ref in set(PATH_RE.findall(doc.read_text(encoding="utf-8"))):
            ref = ref.rstrip("/.")
            if not (d / ref).exists():
                warnings.append(f"مسار مو موجود: {ref}  ← مذكور في {doc.relative_to(ROOT)}")
    if not QUICK:
        for p in sorted(d.rglob("*.py")):
            try:
                compile(p.read_text(encoding="utf-8"), str(p), "exec")
            except SyntaxError as e:
                errors.append(f"Python: {p.relative_to(ROOT)}:{e.lineno}: {e.msg}")
        for p in sorted(d.rglob("*.sh")):
            r = subprocess.run(["bash", "-n", str(p)], capture_output=True, text=True)
            if r.returncode:
                errors.append(f"Bash: {p.relative_to(ROOT)}: {r.stderr.strip()}")

# كل بلقن بالـ marketplace (بجذر المستودع) لازم له plugin.json سليم واسمه = اسمه بالـ marketplace
for entry, pdir in zip(market_entries, plugin_dirs):
    pj = pdir / ".claude-plugin" / "plugin.json"
    if not pj.exists():
        errors.append(f"marketplace.json: {entry.get('name')} ← ما فيه {pj.relative_to(ROOT) if pdir.is_relative_to(ROOT) else pj}")
        continue
    try:
        data = json.loads(pj.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        errors.append(f"JSON: {pj.relative_to(ROOT)}:{e.lineno}: {e.msg}")
        continue
    if data.get("name") != entry.get("name"):
        errors.append(f"{pj.relative_to(ROOT)}: name = {data.get('name')!r} لكن marketplace.json يقول {entry.get('name')!r}")
    if not data.get("version"):
        errors.append(f"{pj.relative_to(ROOT)}: ما فيه version")

# ---------- النتيجة ----------
print()
for w in warnings:
    print("⚠️ ", w)
for e in errors:
    print("❌", e)
if errors:
    print(f"\n❌ {len(errors)} خطأ · {len(warnings)} تحذير")
    sys.exit(1)
print(f"✅ كل السكلات سليمة ({len(skill_dirs) + len(other_dirs)} سكل) · {len(warnings)} تحذير")
