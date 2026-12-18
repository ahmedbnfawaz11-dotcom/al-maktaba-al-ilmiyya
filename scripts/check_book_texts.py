#!/usr/bin/env python3
"""Validate that every catalog book points to a fetched text file before deployment."""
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

missing_mapping = sorted(set(book_ids) - set(mapping))
extra_mapping = sorted(set(mapping) - set(book_ids))
if missing_mapping:
    raise SystemExit("Books without text mappings: " + ", ".join(missing_mapping))
if extra_mapping:
    raise SystemExit("Mappings for unknown book IDs: " + ", ".join(extra_mapping))

source_ids = re.findall(r'([A-Za-z0-9_]+):\[', sources_match.group(1))
missing_sources = sorted(set(book_ids) - set(source_ids))
if missing_sources:
    raise SystemExit("Books without source references: " + ", ".join(missing_sources))

errors = []
for book_id, filename in mapping.items():
    path = root / "texts" / filename
    if not path.is_file():
        errors.append(f"{book_id}: missing {path.relative_to(root)}")
        continue
    content = path.read_text(encoding="utf-8").strip()
    if len(content) < 500:
        errors.append(f"{book_id}: suspiciously short text ({len(content)} chars)")
    if not content.startswith("# "):
        errors.append(f"{book_id}: missing Markdown title heading")

guide_match = re.search(r'const guidePath=\(\{(.*?)\}\)\[id\];', html, re.S)
if guide_match:
    guides = dict(re.findall(r'([A-Za-z0-9_]+):"texts/([^"]+\.md)"', guide_match.group(1)))
    for book_id, filename in guides.items():
        path = root / "texts" / filename
        if not path.is_file():
            errors.append(f"{book_id}: missing study guide {path.relative_to(root)}")
        elif len(path.read_text(encoding="utf-8").strip()) < 300:
            errors.append(f"{book_id}: study guide is suspiciously short")

if errors:
    print("\n".join(errors), file=sys.stderr)
    raise SystemExit(1)

print(f"Validated {len(book_ids)} catalog books and {len(guides) if guide_match else 0} study guides.")
