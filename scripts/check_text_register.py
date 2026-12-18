#!/usr/bin/env python3
"""Check that every visible catalog title has an entry in the human text-verification register."""
import re
from pathlib import Path

root = Path(__file__).resolve().parents[1]
html = (root / "index.html").read_text(encoding="utf-8")
register_path = root / "TEXT_VERIFICATION_REGISTER_AR.md"
if not register_path.is_file():
    raise SystemExit("Missing TEXT_VERIFICATION_REGISTER_AR.md")
register = register_path.read_text(encoding="utf-8")
audit_path = root / "TEXT_AUDIT_AR.md"
if not audit_path.is_file():
    raise SystemExit("Missing TEXT_AUDIT_AR.md")
audit = audit_path.read_text(encoding="utf-8")
if "31 عنوانًا نشطًا" not in audit:
    raise SystemExit("TEXT_AUDIT_AR.md must explicitly state the current 31 active-title count")
if "سجل العناوين الـ33" in audit:
    raise SystemExit("TEXT_AUDIT_AR.md still labels the current catalog as 33 titles")

books_match = re.search(r"const books=\[(.*?)\];", html, re.S)
if not books_match:
    raise SystemExit("Could not find catalog in index.html")
catalog_ids = re.findall(r'\{id:"([^"]+)"', books_match.group(1))

# Rows in the register begin with a catalog id in the first Markdown table column.
register_ids = re.findall(r'^\|\s*([a-z]{2}\d+)\s*\|', register, re.M)
catalog_duplicates = sorted({item for item in catalog_ids if catalog_ids.count(item) > 1})
duplicates = sorted({item for item in register_ids if register_ids.count(item) > 1})
missing = sorted(set(catalog_ids) - set(register_ids))
orphaned = sorted(set(register_ids) - set(catalog_ids))
if catalog_duplicates or duplicates or missing or orphaned:
    if catalog_duplicates:
        print("Duplicate catalog IDs: " + ", ".join(catalog_duplicates))
    if duplicates:
        print("Duplicate register entries: " + ", ".join(duplicates))
    if missing:
        print("Catalog titles missing from register: " + ", ".join(missing))
    if orphaned:
        print("Register entries absent from visible catalog: " + ", ".join(orphaned))
    raise SystemExit(1)

if "fi6" not in register or "مستبعد" not in register:
    raise SystemExit("Register must preserve the exclusion decision for the misattributed fi6 item")
if "بوابة إغلاق مرحلة النصوص" not in register:
    raise SystemExit("Register is missing the text-phase closure gate")

print(f"Validated {len(catalog_ids)} visible catalog titles against {len(register_ids)} verification-register entries, with no duplicate IDs.")
print("This checks register coverage only; it does not establish authorship or scholarly collation.")
