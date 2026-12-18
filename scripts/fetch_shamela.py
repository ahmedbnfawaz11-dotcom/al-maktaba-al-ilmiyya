#!/usr/bin/env python3
"""Fetch complete, page-by-page text from the public Shamela reader."""
import html
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
import urllib.error
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse

BASE = "https://shamela.ws"
UA = "Mozilla/5.0 (compatible; ArabicLibraryTextImporter/1.0; educational project)"
VOID = {"area","base","br","col","embed","hr","img","input","link","meta","param","source","track","wbr"}
BLOCK = {"p","div","section","article","h1","h2","h3","h4","h5","li","ul","ol","br","tr","blockquote"}

class NassParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.active = False
        self.depth = 0
        self.skip_depth = 0
        self.parts = []
        self.last_href = None
        self.after_goto = False
        self.following_anchors = []
        self.page_value = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "input" and a.get("id") == "fld_goto_bottom":
            self.after_goto = True
            self.following_anchors = []
            self.page_value = a.get("value")
        elif self.after_goto and tag == "a":
            href = a.get("href")
            if href:
                self.following_anchors.append(href)
                if len(self.following_anchors) == 2:
                    self.last_href = self.following_anchors[1]
                    self.after_goto = False
        elif self.after_goto and tag not in {"a"}:
            # Ignore whitespace, but stop if another real element intervenes.
            if tag not in {"span"}:
                self.after_goto = False

        classes = (a.get("class") or "").split()
        if not self.active and tag == "div" and "nass" in classes:
            self.active = True
            self.depth = 1
            self.parts.append("\n")
            return
        if not self.active:
            return
        if self.skip_depth:
            if tag not in VOID:
                self.skip_depth += 1
            return
        if tag == "a" and "btn_tag" in classes:
            self.skip_depth = 1
            return
        # Shamela places page footnotes after a horizontal rule inside .nass.
        # Preserve that boundary so the importer can keep notes outside the matn.
        if tag == "hr":
            self.parts.append("\n\n---\n\n")
            return
        if tag not in VOID:
            self.depth += 1
        if tag in BLOCK:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if self.skip_depth:
            self.skip_depth -= 1
            return
        if not self.active or tag in VOID:
            return
        if tag in BLOCK:
            self.parts.append("\n")
        self.depth -= 1
        if self.depth <= 0:
            self.active = False

    def handle_data(self, data):
        if self.active and not self.skip_depth:
            self.parts.append(data)

def request(url):
    last = None
    for attempt in range(7):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "ar,en;q=0.8"})
            with urllib.request.urlopen(req, timeout=60) as response:
                return response.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            last = exc
            if exc.code not in (429, 500, 502, 503, 504) or attempt == 6:
                raise
            time.sleep(min(45, 2 ** (attempt + 1)))
        except Exception as exc:
            last = exc
            if attempt == 6:
                raise
            time.sleep(min(30, 2 ** (attempt + 1)))
    raise last

def page_count(parser, raw, book_id):
    if parser.last_href:
        path = urlparse(urljoin(BASE, parser.last_href)).path.rstrip("/")
        tail = path.split("/")[-1]
        if tail.isdigit():
            return int(tail)
    # Fallback to the greatest numeric reader link for this exact book.
    found = re.findall(r'href=["\'](?:https?://shamela\.ws)?/book/' + str(book_id) + r'/(\d+)["\']', raw)
    return max([int(x) for x in found], default=1)

def clean_text(raw):
    parser = NassParser()
    parser.feed(raw)
    text = "".join(parser.parts)
    text = html.unescape(text).replace("\xa0", " ")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n[ \t]+", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip(), parser

def main():
    if len(sys.argv) != 5:
        raise SystemExit("usage: fetch_shamela.py BOOK_ID SLUG TITLE MIN_CHARS")
    book_id, slug, title, min_chars = int(sys.argv[1]), sys.argv[2], sys.argv[3], int(sys.argv[4])
    base = f"{BASE}/book/{book_id}"
    first_raw = request(base + "/1")
    first_text, first_parser = clean_text(first_raw)
    total = page_count(first_parser, first_raw, book_id)
    if total < 1 or total > 3000:
        raise RuntimeError(f"Unreasonable page count for {title}: {total}")
    chunks = [None] * total
    total_chars = 0
    separated_pages = 0

    def fetch_page(page):
        raw = first_raw if page == 1 else request(f"{base}/{page}")
        page_text, _ = clean_text(raw)
        if len(page_text) < 20:
            raise RuntimeError(f"Missing/short page {page}/{total} for {title}")
        return page, page_text

    def format_page(page, page_text):
        # The reader separates its footnote block with an <hr> (or a
        # standalone "***" marker in some page templates). Keep the note
        # references in the matn but place the note text in its own section.
        match = re.search(r"\n\s*(?:---|\*\s*\*\s*\*)\s*\n", page_text)
        heading = f"## صفحة الشاملة {page}\n\n"
        if match and page_text[match.end():].strip():
            matn = page_text[:match.start()].strip()
            notes = page_text[match.end():].strip()
            return heading + matn + "\n\nالحواشي والتخريجات:\n" + notes, True
        return heading + page_text.strip(), False

    # A bounded pool reduces serial round trips while preserving page order.
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(fetch_page, page) for page in range(2, total + 1)]
        first_page_text, _ = clean_text(first_raw)
        chunks[0], separated = format_page(1, first_page_text)
        separated_pages += int(separated)
        total_chars += len(first_page_text)
        for future in as_completed(futures):
            page, page_text = future.result()
            chunks[page - 1], separated = format_page(page, page_text)
            separated_pages += int(separated)
            total_chars += len(page_text)
            print(f"{title}: page {page}/{total}, {len(page_text)} chars", flush=True)
    if total_chars < min_chars:
        raise RuntimeError(f"Text too short for {title}: {total_chars} < {min_chars}")
    attribution_notes = {
        "شروط الصلاة وأركانها وواجباتها": (
            "تأليف الإمام محمد بن عبد الوهاب بحسب بيانات الطبعة المحققة المصورة التي تعرض صورة "
            "المخطوطتين وتذكر مقابلة النص على النسخة الخطية 269/86 ونسخ مطبوعة؛ تحقيق وعناية "
            "سعيد بن علي بن وهف القحطاني. رابط الطبعة المصورة: https://binwahaf.com/ar/book/706/ . "
            "هذا يثبت بيانات النسبة في الشاهد المنشور، ولا يغني عن استكمال المقابلة الحرفية والتخريج."
        ),
        "الرسائل الشخصية": (
            "طبيعة المادة: مجموعة رسائل محررة. تذكر مقدمة المحررين أن أصل الجمع من تاريخ حسين بن غنام، "
            "وأنهم قابلوه على نسخ مخطوطة ومصورة وكتاب الدرر السنية، وأضافوا رسائل من مصادر أخرى. "
            "لا تُسوّى مصادر الرسائل كلها؛ تُراجع نسبة كل رسالة ومصدرها على حدة."
        ),
        "الخطب المنبرية": (
            "طبيعة المادة: مجموعة خطب متفاوتة العزو. عنوان الخطبة الأولى في التفريغ ينسبها صراحة إلى "
            "شيخ الإسلام محمد بن عبد الوهاب، وترد بعد ذلك عناوين من قبيل (خطبة له أيضا)، لكن مقدمة "
            "الجمع تنبه إلى وجود خطب لأحفاده وتلاميذه وإلى أن العزو غير مكتمل في مواضع؛ فلا تنسب "
            "المجموعة كلها إلى الإمام، وتراجع كل خطبة على حدة."
        ),
        "بعض فوائد صلح الحديبية": (
            "النسبة: النص والطبعة المستقلة يذكران الشيخ محمد بن عبد الوهاب في العنوان، "
            "والطبعة المحققة من إعداد د. ناصر بن سعد الرشيد؛ تبقى مقابلة التفريغ على النسخة المصورة لازمة."
        ),
        "مجموعة الحديث على أبواب الفقه": (
            "طبيعة المادة: مجموعة حديثية ذات ترتيب فقهي، وتشتمل على متن الأحاديث وحواشٍ وتخريجات "
            "وتعليقات تحريرية؛ لا تُنسب الحواشي أو العناوين المضافة إلى المصنف، ولا تُعتمد أحكام "
            "الأحاديث قبل مراجعة أصول التخريج ومصادر السنة."
        ),
    }
    attribution = attribution_notes.get(
        title,
        "بيانات النسبة: لا يحسمها هذا التفريغ وحده؛ يرجع إلى الطبعة المحققة أو المخطوطة الموثقة."
    )
    header = (
        f"# {title}\n\n"
        f"- بيانات النسبة وطبيعة المادة: {attribution}\n"
        f"- المصدر الرقمي: المكتبة الشاملة، رقم الكتاب: {book_id}\n"
        f"- رابط المصدر: {base}\n"
        f"- ملاحظة تحريرية: هذا تفريغ رقمي لصفحات المصدر؛ تفصل الحواشي والتخريجات في قسم مستقل داخل الصفحة متى وضع المصدر فاصلًا واضحًا لها؛ "
        f"أرقام الصفحات أدناه هي صفحات قارئ المصدر وليست ترقيمًا ورقيًا مستقلًا.\n"
        f"- الشاملة أداة للوصول إلى الشاهد النصي وليست وحدها مرجعًا نهائيًا للنسبة أو الحكم العلمي. "
        f"يجب مقابلة المتن على طبعة أو مخطوطة موثقة، وفصل كلام المحققين عن كلام المصنف.\n\n---\n\n"
    )
    out = Path("texts") / f"{slug}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(header + "\n\n".join(chunks) + "\n", encoding="utf-8")
    print(f"COMPLETE: {title}: {total} pages, {total_chars} characters, notes separated on {separated_pages}/{total} pages -> {out}")

if __name__ == "__main__":
    main()
