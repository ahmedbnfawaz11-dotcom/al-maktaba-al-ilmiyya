#!/usr/bin/env python3
"""Validate catalog mappings and completeness signals for imported book texts."""
import re
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
html = (root / "index.html").read_text(encoding="utf-8")

books_match = re.search(r"const books=\[(.*?)\];", html, re.S)
mapping_match = re.search(r'const textPath=\(\{(.*?)\}\)\[id\];', html, re.S)
sources_match = re.search(r'const sources=\{(.*?)\};const src=sources\[id\];', html, re.S)
if not books_match or not mapping_match or not sources_match:
    raise SystemExit("Could not find the book catalog, text mapping, or source references in index.html")

book_ids = re.findall(r'\{id:"([^"]+)"', books_match.group(1))
mapping = dict(re.findall(r'([A-Za-z0-9_]+):"texts/([^"]+\.md)"', mapping_match.group(1)))
source_ids = re.findall(r'([A-Za-z0-9_]+):\[', sources_match.group(1))

errors = []
for book_id in sorted(set(book_ids) - set(mapping)):
    errors.append(f"{book_id}: no text-file mapping")
for book_id in sorted(set(mapping) - set(book_ids)):
    errors.append(f"{book_id}: text mapping has no catalog entry")
for book_id in sorted(set(book_ids) - set(source_ids)):
    errors.append(f"{book_id}: no source reference")
for book_id in sorted(set(source_ids) - set(book_ids)):
    errors.append(f"{book_id}: source reference has no catalog entry")

for book_id, filename in mapping.items():
    path = root / "texts" / filename
    if not path.is_file():
        errors.append(f"{book_id}: missing texts/{filename}")
        continue
    content = path.read_text(encoding="utf-8").strip()
    if len(content) < 500:
        errors.append(f"{book_id}: suspiciously short text ({len(content)} chars)")
    if not content.startswith("# "):
        errors.append(f"{book_id}: missing Markdown title heading")
    if "لم يُدرج نص" in content or "جارٍ تحميل النص" in content:
        errors.append(f"{book_id}: placeholder found instead of book text")
    if not re.search(r"المصدر|رابط المصدر|Source:", content, re.I):
        errors.append(f"{book_id}: source metadata is missing")

    # Preserve all numbered Shamela pages in order; detect gaps, duplicates,
    # and empty/truncated page sections before deployment.
    page_headers = [int(n) for n in re.findall(r"^## صفحة الشاملة (\d+)\s*$", content, re.M)]
    if page_headers:
        expected = list(range(1, len(page_headers) + 1))
        if page_headers != expected:
            errors.append(f"{book_id}: Shamela page sequence is incomplete or out of order")
        sections = re.split(r"^## صفحة الشاملة \d+\s*$", content, flags=re.M)[1:]
        for number, section in enumerate(sections, start=1):
            if len(section.strip()) < 20:
                errors.append(f"{book_id}: Shamela page {number} is empty or suspiciously short")

# Verify that every catalog text and study guide is included in both offline download lists.
guide_match = re.search(r'const guidePath=\(\{(.*?)\}\)\[id\];', html, re.S)
guides = dict(re.findall(r'([A-Za-z0-9_]+):"texts/([^"]+\.md)"', guide_match.group(1))) if guide_match else {}
expected_offline_files = {"texts/" + filename for filename in mapping.values()} | {"texts/" + filename for filename in guides.values()}
offline_match = re.search(r'const offlineFiles=\[(.*?)\];', html, re.S)
sw_path = root / "sw.js"
sw_content = sw_path.read_text(encoding="utf-8") if sw_path.is_file() else ""
sw_match = re.search(r'const APP_FILES = \[(.*?)\];', sw_content, re.S)
if not offline_match:
    errors.append("index.html: offlineFiles list is missing")
else:
    offline_files = set(re.findall(r"['\"](texts/[^'\"]+\.md)['\"]", offline_match.group(1)))
    mapped_files = expected_offline_files
    for filename in sorted(mapped_files - offline_files):
        errors.append(f"{filename}: catalog text is missing from manual offline download")
    for filename in sorted(offline_files - mapped_files):
        errors.append(f"{filename}: offline download contains an unmapped text file")
if not sw_match:
    errors.append("sw.js: APP_FILES cache list is missing")
else:
    sw_files = set(re.findall(r'"\./(texts/[^\"]+\.md)"', sw_match.group(1)))
    for filename in sorted(mapped_files - sw_files):
        errors.append(f"{filename}: catalog text is missing from service-worker precache")
    for filename in sorted(sw_files - mapped_files):
        errors.append(f"{filename}: service-worker precache contains an unmapped text file")

guide_count = len(guides)
for book_id, filename in guides.items():
    path = root / "texts" / filename
    if not path.is_file():
        errors.append(f"{book_id}: missing study guide texts/{filename}")
    elif len(path.read_text(encoding="utf-8").strip()) < 300:
        errors.append(f"{book_id}: study guide is suspiciously short")


# The misattributed fi6 item is archive-only and must never enter a deploy artifact.
excluded_text = root / "texts" / "ahkam-tamanni-al-mawt.md"
if excluded_text.exists():
    errors.append("ahkam-tamanni-al-mawt.md: misattributed archive-only text must not be generated or deployed")
workflow_path = root / ".github" / "workflows" / "deploy.yml"
if workflow_path.is_file():
    workflow_text = workflow_path.read_text(encoding="utf-8")
    if "ahkam-tamanni-al-mawt" in workflow_text or "7489" in workflow_text:
        errors.append("deploy.yml: archive-only misattributed text must not be imported")

# fi1: enforce the generated footnote split as a regression check.
fi1_path = root / "texts" / "shurut-al-salah.md"
if fi1_path.is_file():
    fi1_text = fi1_path.read_text(encoding="utf-8")
    fi1_pages = re.findall(r"^## صفحة الشاملة (\d+)\s*$", fi1_text, re.M)
    fi1_note_sections = re.findall(r"^الحواشي والتخريجات:\s*$", fi1_text, re.M)
    if fi1_pages != [str(n) for n in range(1, 11)]:
        errors.append("fi1: expected exactly 10 ordered Shamela pages")
    if len(fi1_note_sections) != 10:
        errors.append(f"fi1: expected footnotes separated on all 10 pages, found {len(fi1_note_sections)}")
    page_sections = re.split(r"^## صفحة الشاملة \d+\s*$", fi1_text, flags=re.M)[1:]
    if len(page_sections) == 10:
        for page_no, section in enumerate(page_sections, start=1):
            if "الحواشي والتخريجات:" not in section:
                errors.append(f"fi1: page {page_no} has no separated footnote section")

# fi2: guard known transcription corrections confirmed against the scanned university edition.
fi2_path = root / "texts" / "adab-al-mashy.md"
if fi2_path.is_file():
    fi2_text = fi2_path.read_text(encoding="utf-8")
    if "باب آداب المشي إلى الصلاة" not in fi2_text[:2500]:
        errors.append("fi2: corrected opening chapter heading is missing")
    for bad_fragment in ("باب آداب المشي إلى إليها", "فما دام كذلك فهو في صلاح والملائكة", "وفوفي نورا", "البركة تتال بذكرك", "ويجلس عليها وبنصب اليمنى"):
        if bad_fragment in fi2_text:
            errors.append("fi2: known transcription error remains: " + bad_fragment)

if errors:
    print("\n".join(errors), file=sys.stderr)
    raise SystemExit(1)

print(f"Validated {len(book_ids)} catalog books, {len(mapping)} text mappings, and {guide_count} study guides.")
print("Structural validation only: this does not establish authorship, scholarly authenticity, or comparison with a printed edition.")
