#!/usr/bin/env python3
"""Fetch a public-domain work by Muhammad ibn Abd al-Wahhab from Wikisource."""
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

TITLE = sys.argv[1] if len(sys.argv) > 1 else "كتاب التوحيد الذي هو حق الله على العبيد"

API = "https://ar.wikisource.org/w/api.php?" + urllib.parse.urlencode({
    "action": "parse", "page": TITLE, "prop": "text",
    "format": "json", "formatversion": "2",
})

class BookText(HTMLParser):
    BLOCKS = {"p", "h1", "h2", "h3", "h4", "li", "dd", "dt", "br", "blockquote"}
    SKIP = {"script", "style", "noscript"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.active = False
        self.div_depth = 0
        self.skip_tags = []
        self.parts = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = set((attrs.get("class") or "").split())
        if not self.active:
            if tag == "div" and "mw-parser-output" in classes:
                self.active = True
                self.div_depth = 1
            return
        if self.skip_tags:
            self.skip_tags.append(tag)
            return
        skip_classes = {
            "mw-editsection", "reference", "mw-references-wrap", "navbox",
            "catlinks", "printfooter", "toc", "noprint", "mw-indicators"
        }
        # Adab al-Mashy has a substantive scholarly marginal note (no. 3)
        # that qualifies the narration about "the right of those who ask".
        # Preserve both its inline anchor and the complete note at the end;
        # stripping reference markup would leave the quoted supplication
        # without its essential qualification.
        if TITLE == "آداب المشي إلى الصلاة":
            skip_classes.discard("reference")
            skip_classes.discard("mw-references-wrap")
        if tag in self.SKIP or classes.intersection(skip_classes):
            self.skip_tags.append(tag)
            return
        if tag == "div":
            self.div_depth += 1
        if tag in self.BLOCKS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if self.skip_tags:
            if tag in self.skip_tags:
                index = len(self.skip_tags) - 1 - self.skip_tags[::-1].index(tag)
                self.skip_tags = self.skip_tags[:index]
            return
        if not self.active:
            return
        if tag in self.BLOCKS:
            self.parts.append("\n")
        if tag == "div":
            self.div_depth -= 1
            if self.div_depth <= 0:
                self.active = False

    def handle_data(self, data):
        if self.active and not self.skip_tags:
            self.parts.append(data)

def main():
    request = urllib.request.Request(API, headers={
        "User-Agent": "AlMaktabaAlIlmiyya/1.0 (educational text import)"
    })
    payload = None
    for attempt in range(6):
        try:
            with urllib.request.urlopen(request, timeout=45) as response:
                payload = json.loads(response.read().decode("utf-8"))
            break
        except urllib.error.HTTPError as error:
            if error.code != 429 or attempt == 5:
                raise
            time.sleep(2 ** (attempt + 1))
    time.sleep(1)
    html = payload.get("parse", {}).get("text", "")
    if not html:
        raise RuntimeError("Wikisource API returned no parsed text")
    parser = BookText()
    parser.feed(html)
    raw = "".join(parser.parts)
    lines = [re.sub(r"\s+", " ", line).strip() for line in raw.splitlines()]
    # Remove Wikisource navigation/transcription controls, not editorial text
    # such as scholarly footnotes or citations that happen to say "انظر أيضا".
    lines = [
        line for line in lines
        if line
        and line not in {"◄", "►"}
        and not line.startswith("► ويكي مصدر:")
        and not re.fullmatch(r"\]*\s*نزل نسخة مطبوعة", line)
    ]
    if TITLE == "كتاب التوحيد الذي هو حق الله على العبيد":
        # Wikisource page chrome is not part of the printed book.
        lines = [line for line in lines if line != "انظر أيضا" and not line.startswith("تصنيف:")]
        # The page transcription repeats the Ibn Masud and Muadh opening reports
        # before and after the Quranic opening verses. Keep the later occurrence,
        # which follows the verses and matches the scanned reference edition.
        for marker in (
            "قال ابن مسعود رضي الله عنه:",
            "وعن معاذ بن جبل رضي الله عنه قال:",
        ):
            positions = [i for i, line in enumerate(lines) if line.startswith(marker)]
            if len(positions) > 1:
                del lines[positions[0]]
        for marker in (
            "قال ابن مسعود رضي الله عنه:",
            "وعن معاذ بن جبل رضي الله عنه قال:",
        ):
            if sum(line.startswith(marker) for line in lines) != 1:
                raise RuntimeError("Kitab al-Tawhid opening text is duplicated or missing")
        verse_pos = next((i for i, line in enumerate(lines) if "وما خلقت الجن والإنس إلا ليعبدون" in line), -1)
        ibn_masud_pos = next((i for i, line in enumerate(lines) if line.startswith("قال ابن مسعود رضي الله عنه:")), -1)
        if verse_pos < 0 or ibn_masud_pos < 0 or verse_pos > ibn_masud_pos:
            raise RuntimeError("Kitab al-Tawhid opening sequence does not match the scanned reference")
    text = "\n\n".join(lines)
    if TITLE == "آداب المشي إلى الصلاة":
        # Correct transcription slips confirmed against the university scanned edition,
        # part 3, printed pages 3–4, 6, and 9. Fail closed if source wording changes.
        corrections = (
            ("باب آداب المشي إلى إليها متطهرا بخشوع",
             "باب آداب المشي إلى الصلاة\n\nيسن الخروج إليها متطهرا بخشوع"),
            ("فما دام كذلك فهو في صلاح والملائكة",
             "فما دام كذلك فهو في صلاة والملائكة"),
            ("وفوفي نورا وتحتي نورا",
             "وفوقي نورا وتحتي نورا"),
            ("البركة تتال بذكرك",
             "البركة تنال بذكرك"),
            ("ويجلس عليها وبنصب اليمنى",
             "ويجلس عليها وينصب اليمنى"),
        )
        for wrong, corrected in corrections:
            if wrong not in text:
                raise RuntimeError("Adab al-Mashy transcription changed; expected source fragment missing: " + wrong)
            text = text.replace(wrong, corrected, 1)
    if TITLE == "آداب المشي إلى الصلاة":
        if "هامش" not in text or not re.search(r"\[\s*3\s*\]", text):
            raise RuntimeError("Adab al-Mashy scholarly footnote 3 or its inline marker is missing")
    minimum = 15000 if TITLE == "كتاب التوحيد الذي هو حق الله على العبيد" else 2500
    if len(text) < minimum:
        raise RuntimeError("Fetched text appears incomplete; refusing to publish partial book")
    if TITLE == "كتاب التوحيد الذي هو حق الله على العبيد" and "باب فضل التوحيد" not in text:
        raise RuntimeError("Fetched Kitab al-Tawhid is missing a required chapter")
    source_url = "https://ar.wikisource.org/wiki/" + urllib.parse.quote(TITLE.replace(" ", "_"))
    if TITLE == "مبحث الاجتهاد والخلاف":
        attribution = (
            "طبيعة المادة: مختصر من إعلام الموقعين لابن القيم؛ أصل الكلام لابن القيم، "
            "ويُنسب فعل الاختصار إلى محمد بن عبد الوهاب بحسب بيانات المصدر، "
            "ويحتاج ذلك إلى مقابلة النسخة المطبوعة.\n"
        )
    elif TITLE == "آداب المشي إلى الصلاة":
        attribution = (
            "تأليف الإمام محمد بن عبد الوهاب بحسب الطبعة المصورة ضمن مؤلفاته، الجزء الثالث؛ "
            "قام بالتصحيح والمقابلة على نسخة خطية بالمكتبة السعودية رقم 269/86 وعدة نسخ مطبوعة "
            "عبد الكريم بن محمد اللاحم وناصر بن عبد الله الطريم وسعود بن محمد البشر؛ الناشر جامعة "
            "الإمام محمد بن سعود الإسلامية، والكتاب 52 صفحة بترقيم موافق للمطبوع. "
            "مرجع النسخة المصورة وبيانات الطبعة: https://turath.io/book/7495 .\n"
        )
    elif TITLE in {"كتاب التوحيد الذي هو حق الله على العبيد", "الأصول الثلاثة", "القواعد الأربع",
                   "كشف الشبهات", "نواقض الإسلام", "فضل الإسلام", "مسائل الجاهلية", "كتاب أصول الإيمان",
                   "مفيد المستفيد في كفر تارك التوحيد", "أربع قواعد تدور الأحكام عليها"}:
        attribution = "النسبة: منسوب إلى محمد بن عبد الوهاب في المصدر الرقمي؛ لم تُحسم بالمقابلة على طبعة مصورة.\n"
    else:
        attribution = "النسبة: غير مثبتة بهذا التفريغ وحده؛ يلزم الرجوع إلى المجموع المطبوع والنسخة المصورة قبل اعتمادها.\n"
    header = (
        "# " + TITLE + "\n\n"
        + attribution
        + "مصدر التفريغ: ويكي مصدر.\n"
        "تنبيه: هذه طبعة نصية رقمية تحتاج مقابلة على النسخة المصورة قبل اعتمادها للتحقيق العلمي.\n"
        "المصدر: " + source_url + "\n\n---\n\n"
    )
    slug = (
        "mufid-al-mustafid" if "مفيد المستفيد" in TITLE else
        "adab-al-mashy" if TITLE == "آداب المشي إلى الصلاة" else
        "arba-qawaid" if TITLE == "أربع قواعد تدور الأحكام عليها" else
        "radd-al-rawafid" if TITLE == "رسالة الرد على الرافضة" else
        "mabahith-al-ijtihad" if TITLE == "مبحث الاجتهاد والخلاف" else
        "mukhtasar-sirat-al-rasul" if TITLE == "مختصر سيرة الرسول صلى الله عليه وسلم" else
        "aqidat-al-firqa-al-najiya" if TITLE == "عقيدة الفرقة الناجية أهل السنة والجماعة" else
        "kitab-al-kabair" if TITLE == "كتاب الكبائر لمحمد بن عبد الوهاب" else
        "kitab-al-tawhid" if TITLE == "كتاب التوحيد الذي هو حق الله على العبيد" else
        "kashf-al-shubuhat" if TITLE == "كشف الشبهات" else
        "fadl-al-islam" if TITLE == "فضل الإسلام" else
        "usul-al-iman" if TITLE == "كتاب أصول الإيمان" else
        "masail-al-jahiliyyah" if TITLE == "مسائل الجاهلية" else
        None
    )
    if not slug:
        raise RuntimeError("No unique output slug configured for this title")
    output = Path("texts/" + slug + ".md")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(header + text + "\n", encoding="utf-8")
    print(f"Fetched {len(text)} characters into {output}")

if __name__ == "__main__":
    main()
