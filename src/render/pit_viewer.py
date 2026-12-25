"""Point-in-time parts of the VAT Law pages (NZML-090) and the build-time signature gate (NZML-081).

Only Articles 2 and 49 ever changed, so earlier texts are written into the static
pages: crawlers and readers without JavaScript see them, and the date picker in
APP_JS only shows or hides what is already there. No bundle or storage is needed.

- load_versions(articles): versions from data/pit; stops the build if the site text
  and the current version differ.
- law_date_picker / earlier_version_html: full-law page.
- twin_versions / write_law_twins: the same versions as JSON and Markdown (NZML-089).
- article_versions_html: version list, earlier text and word diff on article pages.
- pit_build_gate(pit_dir): signature and foreign-key gate, exit code 7.

Versions that the owner has not signed are shown with a visible note. Earlier
versions have the Arabic text plus an English summary (docs/body-en-policy.md).
"""
from __future__ import annotations

import json
import re
import sys
from functools import lru_cache
from datetime import date
from difflib import SequenceMatcher
from pathlib import Path

_THIS = Path(__file__).resolve()
_REPO = _THIS.parents[2]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from src.pit.signing import (  # noqa: E402
    signature_mismatch_reason,
    verify_signature,
)

sys.path.insert(0, str(_THIS.parent))
from core import BASE_URL, SITE, _ar_body_sha256, bidi_safe, esc, t, version_md_lines, write  # noqa: E402

PIT_DIR = _REPO / "data" / "pit"
CHECKED_ON = "2026-12-24"  # last check of the amendment list, see data/pit/instruments.json
MONTHS_AR = ("يناير فبراير مارس أبريل مايو يونيو يوليو أغسطس سبتمبر أكتوبر نوفمبر ديسمبر").split()
ARTICLE_ACTS = ("sa-vat-law", "sa-excise-law", "sa-vat-ir")  # their parts are articles, not clauses and annexes
KIND = {"royal_decree": ("Royal Decree", "المرسوم الملكي رقم"), "royal_order": ("Royal Order", "الأمر الملكي رقم"),
        "board_resolution": ("Board Resolution", "قرار مجلس الإدارة رقم"),
        "governor_decision": ("Governor Decision", "قرار محافظ الهيئة رقم")}
# How the pages name the act and its parts: (the act, parts, this part) in English and Arabic.
WORDS = {"sa-vat-law": (("the Law", "articles", "this article"), ("النظام", "المواد", "هذه المادة")),
         "sa-einvoicing-res": (("the Resolution", "clauses and annexes", "this text"), ("القرار", "البنود والملاحق", "هذا النص")),
         "sa-excise-law": (("the Law", "articles", "this article"), ("النظام", "المواد", "هذه المادة")),
         "sa-vat-ir": (("the Regulations", "articles", "this article"), ("اللائحة", "المواد", "هذه المادة"))}
ROW_DIFF_FROM = 60  # texts with more lines (the annexes) list only the rows that changed
# Notes the version records do not carry. Article 2 of the VAT Law stated no rate before July 2020.
NOTES = {("sa-vat-law", "2", "2018-01-01"): (
    'Until 30 June 2020 the standard rate was 5%, the basic rate in '
    '<a href="/en/sa/vat/gcc/article-25/">Article 25 of the GCC VAT Agreement</a>. '
    'Transitional rules kept the 5% rate until 30 June 2021 at the latest for some supplies under tax invoices issued, '
    'or contracts made, before 11 May 2020: see '
    '<a href="/en/sa/vat/ir/article-79/">Article 79(10) of the Implementing Regulations</a>.',
    'لا يذكر هذا النص نسبة للضريبة. وحتى 30 يونيو 2020 كانت النسبة الأساسية 5%، وهي النسبة الواردة في '
    '<a href="/ar/sa/vat/gcc/article-25/">المادة 25 من الاتفاقية الموحدة</a>. '
    'وأجازت الأحكام الانتقالية الاستمرار في تطبيق نسبة 5% حتى 30 يونيو 2021 كحد أقصى على بعض التوريدات التي صدرت لها فواتير '
    'ضريبية أو أُبرمت عقودها قبل 11 مايو 2020: انظر '
    '<a href="/ar/sa/vat/ir/article-79/">الفقرة 10 من المادة 79 من اللائحة التنفيذية</a>.'),
    ("sa-vat-law", "49", "2018-01-01"): (
    'The words <span lang="ar" dir="rtl">«العل به»</span> are printed this way on the Bureau of Experts page. '
    'This is a misprint: the official gazette (Umm Al-Qura, issue 4681, page 11) has '
    '<span lang="ar" dir="rtl">«العلم به»</span> (learning of it).',
    'وردت عبارة «العل به» هكذا في صفحة هيئة الخبراء، وهي خطأ مطبعي، والنص المنشور في الجريدة الرسمية (أم القرى، العدد 4681، الصفحة 11) هو «العلم به».')}
# Notes to current texts: ZATCA's footnote to Article 49 of the Law, a late start in the Regulations.
CURRENT_NOTES = {("sa-vat-ir", "10"): (
    "Resolution 01-06-24, clause 2: the representative of a tax group registered before the resolution had up to 180 days "
    "from its publication (18 April 2025) to bring the group into line with the present text.",
    "البند ثانيًا من القرار رقم 01-06-24: يُمنح ممثل المجموعة الضريبية المسجلة لدى الهيئة قبل صدور القرار مهلة لا تتجاوز 180 يومًا "
    "من تاريخ نشره (18 أبريل 2025) لتوفيق أوضاع المجموعة وفقًا للنص الحالي."), ("sa-vat-ir", "47"): (
    "Paragraph 3 applies from 1 January 2026. The rest of the present text has been in force since 18 April 2025.",
    "يُعمل بالفقرة 3 اعتبارًا من 1 يناير 2026، أما بقية النص الحالي فنافذة منذ 18 أبريل 2025."), ("sa-vat-law", "49"): (
    "ZATCA notes that the 1441H committee rules (Royal Order 26040 of 21/4/1441H) were replaced by the Working Rules of "
    "the Zakat, Tax and Customs Committees (Royal Order 25711 of 8/4/1445H).",
    "تشير الهيئة إلى أن قواعد عمل اللجان الزكوية والضريبية والجمركية الصادرة بالأمر الملكي رقم 25711 وتاريخ 8/4/1445هـ حلّت "
    "محل القواعد الصادرة بالأمر الملكي رقم 26040 وتاريخ 21/4/1441هـ.")}


def _day(iso: str, lang: str) -> str:
    d = date.fromisoformat(iso)
    return t(lang, f"{d.day} {d:%B %Y}", f"{d.day} {MONTHS_AR[d.month - 1]} {d.year}")


def _key(number) -> int | str:
    """Articles are keyed by number, annexes by their key ("annex1")."""
    return int(number) if str(number).isdigit() else str(number)


def _ordered(versions: dict) -> list[tuple[int | str, list[dict]]]:
    """Articles by number, "32bis" after 32, annexes last."""
    def place(key: int | str) -> tuple:
        bis = re.fullmatch(r"(\d+)(bis\d?)", str(key))
        return (0, int(bis[1]), bis[2]) if bis else (isinstance(key, str), 0, key) if isinstance(key, str) else (0, key, "")
    return sorted(versions.items(), key=lambda kv: place(kv[0]))


def _act_of(v: dict) -> str:
    return v["provision_id"].split(":")[0]


def _unit(key: int | str, lang: str, act_id: str) -> str:
    if bis := re.fullmatch(r"(\d+)bis(\d?)", str(key)):
        return t(lang, f"Article {bis[1]} bis", f"المادة {bis[1]} مكرر") + (f" ({bis[2]})" if bis[2] else "")
    if isinstance(key, str):
        return t(lang, f"Annex {key[-1]}", f"الملحق {key[-1]}")
    return t(lang, f"Article {key}", f"المادة {key}") if act_id in ARTICLE_ACTS else t(lang, f"Clause {key}", f"البند {key}")


def _articles(keys: list, lang: str, act_id: str, links: bool = False) -> str:
    """ "Articles 8, 9, 36 bis": one heading word for a long list."""
    word = t(lang, "Article ", "المادة ")
    names = [_unit(k, lang, act_id).removeprefix(word) for k in keys]
    if links:
        names = [f'<a href="#article-{k}">{name}</a>' for k, name in zip(keys, names)]
    return t(lang, "Articles ", "المواد ") + t(lang, ", ", "، ").join(names)


def _letters(text: str) -> str:
    """Letters and digits only, NFC folding left to the signing recipe."""
    return "".join(re.findall(r"[^\W_]", re.sub(r"[\u064b-\u0652\u0640]", "", text)))


def load_versions(articles: list[dict], act_id: str = "sa-vat-law", pit_dir: Path = PIT_DIR) -> dict[int | str, list[dict]]:
    """{article number: versions, newest first}, each with `instrument` and `signed`."""
    act = pit_dir / act_id
    instruments = {i["instrument_id"]: i for i in
                   json.loads((pit_dir / "instruments.json").read_text(encoding="utf-8"))["instruments"]}
    events = {e["event_id"]: e for e in
              json.loads((act / "amendment_events.json").read_text(encoding="utf-8"))["amendment_events"]}
    found: dict[str, dict] = {}
    for path in [*(act / "redactions").rglob("prov-*.json"), *(act / "staging").rglob("prov-*.json")]:
        r = json.loads(path.read_text(encoding="utf-8"))
        found.setdefault(r["redaction_id"], r)  # signed records come first
    out: dict[int | str, list[dict]] = {}
    for r in found.values():
        event = events[r["source_amendment_event_ids"][0]]
        out.setdefault(_key(r["display_number"]), []).append(
            {**r, "instrument": instruments[event["instrument_id"]], "signed": bool(r["sha256_signed"])})
    for art in articles:
        n = _key(art["article_number"])
        out[n].sort(key=lambda r: r["effective_from_gregorian"], reverse=True)
        if _letters(out[n][0]["body_ar"]) != _letters(art["body_ar"]) or \
                out[n][0]["effective_from_gregorian"] != art["effective_date"]:
            raise SystemExit(f"{act_id} Article {n}: the site text or date differs from the current version in data/pit")
    return out


def _period(v: dict, lang: str) -> str:
    start = _day(v["effective_from_gregorian"], lang)
    if not v["effective_to_gregorian"]:
        return t(lang, f"Since {start}", f"منذ {start}")
    end = _day(v["effective_to_gregorian"], lang)
    return t(lang, f"{start} to {end}", f"من {start} إلى {end}")


def _instrument(v: dict, lang: str) -> str:
    i = v["instrument"]
    number = i["decree_number"] if lang == "en" else i["decree_number"].replace("M/", "م/").replace("A/", "أ/")
    y, m, d = i["hijri_date"].split("/")
    return f"{KIND[i['kind']][lang == 'ar']} {number} " + t(lang, f"of {int(d)}/{int(m)}/{y}H", f"وتاريخ {int(d)}/{int(m)}/{y}هـ")


def _unsigned_note(versions: list[dict], lang: str) -> str:
    if all(v["signed"] for v in versions):
        return ""
    return '<p class="pit-note">' + t(
        lang, "We have not finished our review of the versions of this article. Check the official source before you "
              "rely on them.",
        "لم نُنهِ مراجعة نُسخ هذه المادة بعد. يُرجى الرجوع إلى المصدر الرسمي قبل الاعتماد عليها.") + "</p>"


def _earlier_body(v: dict, lang: str) -> str:
    note = NOTES.get((_act_of(v), v["display_number"], v["effective_from_gregorian"]))
    summary = ""
    if lang == "en":
        summary = (f'<p>{esc(v["en_delta_summary"] or "")}</p>'
                   '<p class="pit-note">Earlier versions are shown in Arabic with an English summary, '
                   "not a full translation.</p>")
    return (summary + (f"<p>{note[lang == 'ar']}</p>" if note else "")
            + f'<div class="body body-ar" lang="ar" dir="rtl" translate="no">{esc(bidi_safe(v["body_ar"].strip()))}</div>')


def earlier_version_html(versions: list[dict], lang: str, act_start: str = "") -> str:
    """Collapsed earlier texts under an article on the full-law page.

    An article added after the act began also gets a note that the date picker shows for earlier dates."""
    added = versions[-1]["effective_from_gregorian"] if versions else ""
    note = "" if not act_start or added <= act_start else (
        f'<p class="pit-note not-yet" data-from="{added}" hidden>'
        + t(lang, f"This article did not exist on the selected date. It was added on {_day(added, lang)}.",
            f"لم تكن هذه المادة موجودة في التاريخ المختار، وأضيفت في {_day(added, lang)}.") + "</p>")
    return note + "".join(
        f'<details class="earlier" data-from="{v["effective_from_gregorian"]}" data-to="{v["effective_to_gregorian"]}" '
        f'data-label="{t(lang, "Text in force on the selected date", "النص النافذ في التاريخ المختار")}: {_period(v, lang)}">'
        f'<summary>{t(lang, "Earlier text", "النص السابق")}: {_period(v, lang)}</summary>{_unsigned_note(versions, lang)}{_earlier_body(v, lang)}</details>'
        for v in versions[1:])


def law_date_picker(versions: dict[int | str, list[dict]], lang: str, act_id: str = "sa-vat-law") -> str:
    act, parts, _ = WORDS[act_id][lang == "ar"]
    act_title = act[0].upper() + act[1:]
    start = min(v["effective_from_gregorian"] for vs in versions.values() for v in vs)
    changed = [(n, vs[0]) for n, vs in _ordered(versions) if len(vs) > 1]
    listed = t(lang, ", ", "، ").join(
        f'<a href="#article-{n}">{_unit(n, lang, act_id)}</a> '
        f'({_day(v["effective_from_gregorian"], lang)})' for n, v in changed)
    if len(changed) > 10:  # the dates are in the list of editions below
        listed = _articles([n for n, _ in changed], lang, act_id, links=True)
    total, count = len(versions), len(changed)
    says = {
        "same": t(lang, f"On {{d}} {act} read as {'they do' if act_id == 'sa-vat-ir' else 'it does'} now.", f"كان نص {act} في {{d}} مطابقًا للنص الحالي."),
        "past": t(lang, f"Showing {act} as {'they' if act_id == 'sa-vat-ir' else 'it'} stood on {{d}}. Different from the current text: ",
                  f"يُعرض {act} كما كان في {{d}}. {parts} المختلفة عن النص الحالي: "),
        "before": t(lang, f"{act_title} took effect on {{s}}. The current text is shown.",
                    f"بدأ العمل ب{act} في {{s}}. يُعرض النص الحالي."),
        "future": t(lang, "Amendments are checked up to {c}. The current text is shown.",
                    "رُوجعت التعديلات حتى {c}. يُعرض النص الحالي."),
        "invalid": t(lang, "This is not a valid date. The current text is shown.", "التاريخ غير صالح. يُعرض النص الحالي."),
        "current": t(lang, "The current text is shown.", "يُعرض النص الحالي."),
    }
    attrs = "".join(f' data-{k}="{esc(v.replace("{s}", _day(start, lang)).replace("{c}", _day(CHECKED_ON, lang)))}"' for k, v in says.items())
    return (
        f'<section class="asof" data-start="{start}" data-checked="{CHECKED_ON}"{attrs}>'
        f'<div class="asof-row" hidden><label for="asof-date">{t(lang, f"Show {act} as of", f"عرض نص {act} بتاريخ")}</label>'
        f'<input type="date" id="asof-date" min="{start}" max="{CHECKED_ON}">'
        f'<button type="button" class="theme-btn asof-reset">{t(lang, "Current text", "النص الحالي")}</button></div>'
        '<p class="asof-status" role="status" aria-atomic="true"></p>'
        f'<p class="asof-note">' + t(
            lang, f"{count} of {total} {parts} have changed since {_day(start, lang)}: {listed}. "
                  f"List of amendments checked on {_day(CHECKED_ON, lang)}.",
            f"تغيّرت {'مادتان' if count == 2 else count} من أصل {total} {'مادة' if act_id in ARTICLE_ACTS else 'من ' + parts} منذ {_day(start, lang)}: {listed}. "
            f"رُوجعت قائمة التعديلات في {_day(CHECKED_ON, lang)}.")
        + "</p></section>")


def _word_diff(old: str, new: str) -> str:
    """Word-level diff, or "" when the article was rewritten and a diff would not help."""
    a, b = (x.strip().replace("\n", " \n ").split(" ") for x in (old, new))  # line breaks are kept
    m = SequenceMatcher(None, a, b, autojunk=False)
    if m.ratio() < 0.4:
        return ""
    parts = []
    for op, i1, i2, j1, j2 in m.get_opcodes():
        if op == "equal":
            parts.append(esc(" ".join(a[i1:i2])))
            continue
        if i2 > i1:
            parts.append(f"<del>{esc(' '.join(a[i1:i2]))}</del>")
        if j2 > j1:
            parts.append(f"<ins>{esc(' '.join(b[j1:j2]))}</ins>")
    return " ".join(parts).replace(" \n ", "\n")


def _fold(text: str) -> str:
    """Letters and digits without vowel signs and hamza variants: spelling changes are not amendments."""
    return _letters(text).translate(str.maketrans("أإآىة", "ااايه"))


def _folded_diff(old: str, new: str) -> str:
    """Word diff of one row that ignores spelling and punctuation."""
    a, b = old.split(" "), new.split(" ")
    parts = []
    for op, i1, i2, j1, j2 in SequenceMatcher(None, [_fold(w) for w in a], [_fold(w) for w in b], autojunk=False).get_opcodes():
        gone, added = " ".join(a[i1:i2]), " ".join(b[j1:j2])
        if op == "equal" or _fold(gone) == _fold(added):
            parts.append(esc(added))
            continue
        parts += [f"<del>{esc(gone)}</del>"] * bool(gone) + [f"<ins>{esc(added)}</ins>"] * bool(added)
    return " ".join(p for p in parts if p)


@lru_cache(maxsize=None)
def _row_diff(old: str, new: str) -> str:
    """Changed rows only, each under the heading of its table."""
    a, b = ([line for line in x.strip().split("\n") if line.strip()] for x in (old, new))
    heading, title = {}, ""
    for k, line in enumerate(b):  # the line above a table header introduces the table
        if k + 1 < len(b) and b[k + 1].startswith("# | "):
            title = line
        heading[k] = title
    out, shown = [], ""

    def emit(k: int, html: str) -> None:
        nonlocal shown
        title = heading.get(min(k, len(b) - 1), "")
        if title != shown:
            if b[min(k, len(b) - 1)] != title:  # a changed heading line is printed by itself
                out.append(f"\n<strong>{esc(title)}</strong>")
            shown = title
        out.append(html)

    rows = SequenceMatcher(None, [_fold(x) for x in a], [_fold(x) for x in b], autojunk=False)
    for op, i1, i2, j1, j2 in rows.get_opcodes():
        if op == "equal":
            continue
        left = list(range(i1, i2))
        for j in range(j1, j2):
            words = {_fold(w) for w in b[j].split()}
            best = max(left, default=None, key=lambda i: _overlap(a[i], words))
            if best is not None and _overlap(a[best], words) >= 0.5:
                for i in [i for i in left if i < best]:  # rows dropped before this one
                    emit(j, f"<del>{esc(a[i])}</del>")
                left = [i for i in left if i > best]
                emit(j, _folded_diff(a[best], b[j]))
            else:
                emit(j, f"<ins>{esc(b[j])}</ins>")
        for i in left:
            emit(max(j2 - 1, 0), f"<del>{esc(a[i])}</del>")
    return "\n".join(out).strip()


def _overlap(row: str, words: set[str]) -> float:
    own = {_fold(w) for w in row.split()}
    return len(own & words) / max(len(own | words), 1)


# Official lists that name the in-force dates of the three e-invoicing decisions.
MOJ_REPORTS = (
    (25, "https://sjp.moj.gov.sa/RegisterationFIles/Documents/monthlyreports/MonReportForSysCirAndRegV25.pdf"),
    (39, "https://sjp.moj.gov.sa/RegisterationFIles/Documents/monthlyreports/MonReportForSysCirAndRegV39.pdf"),
    (50, "https://www.moj.gov.sa/Documents/MonthlyReport/"
         "MonthlyReportOfUpdatesOnInformationRregulationsDecisionsAndCircularsVer50.pdf"),
)


def editions_html(versions: dict[int | str, list[dict]], lang: str, act_id: str) -> str:
    """Every edition of the act: decision, publication, and what it changed. Newest first."""
    editions: dict[str, dict] = {}
    for key, vs in _ordered(versions):
        for v in vs:
            e = editions.setdefault(v["instrument"]["instrument_id"], {"v": v, "units": []})
            e["units"].append(key)
    ordered = sorted(editions.values(), key=lambda e: e["v"]["effective_from_gregorian"], reverse=True)
    rows = []
    for k, e in enumerate(ordered):
        v, gazette = e["v"], e["v"]["instrument"]["gazette"]
        what = (t(lang, "First text", "النص الأول") if k == len(ordered) - 1 else
                t(lang, "Changed: ", "ما تغيّر: ") + (
                    _articles(e["units"], lang, act_id) if act_id in ARTICLE_ACTS and len(e["units"]) > 2 else
                    t(lang, ", ", "، ").join(_unit(u, lang, act_id) for u in e["units"])))
        since = t(lang, f"In force since {_day(v['effective_from_gregorian'], lang)}",
                  f"نافذ منذ {_day(v['effective_from_gregorian'], lang)}")
        issue, printed = gazette["uqn_issue_no"], gazette["pub_date_gregorian"]
        paper = "" if not printed else ". " + t(
            lang, f"Umm Al-Qura{f' issue {issue}' if issue else ''}, {'printed ' if issue else ''}{_day(printed, lang)}",
            f"أم القرى،{f' العدد {issue}،' if issue else ''} {'النسخة الورقية ' if issue else ''}بتاريخ {_day(printed, lang)}")
        rows.append(
            f'<li class="tl-row{" tl-current" if k == 0 else ""}"><span class="tl-marker" aria-hidden="true">{"●" if k == 0 else "○"}</span>'
            f'<div class="tl-body"><span class="tl-head">{since}. {what}</span>'
            f'<span class="tl-date"><a href="{esc(v["instrument"]["source_url"])}" rel="noopener">{_instrument(v, lang)}</a>{paper}</span></div></li>')
    moj = [f'<a href="{url}" rel="noopener">{number}</a>' for number, url in MOJ_REPORTS]
    note = t(lang, "Each decision takes effect on publication in the official gazette. The start dates follow the Ministry of "
                   f"Justice monthly reports (nos. {moj[0]}, {moj[1]} and {moj[2]}): the day of electronic publication for "
                   "2021 and the day of the printed issue for 2022 and 2023. The gazette's website carried the last two "
                   "decisions a week earlier, on 24 June 2022 and 19 May 2023.",
             "يُعمل بكل قرار من تاريخ نشره في الجريدة الرسمية. وتتبع تواريخ النفاذ هنا التقارير الشهرية لوزارة العدل (الإصدارات "
             f"{moj[0]} و{moj[1]} و{moj[2]}): تاريخ النشر الإلكتروني لقرار 2021، وتاريخ العدد الورقي لقراري 2022 و2023. وقد نُشر "
             "القراران الأخيران في موقع الجريدة قبل ذلك بأسبوع، في 24 يونيو 2022 و19 مايو 2023.")
    if act_id == "sa-excise-law":
        note = t(lang, "M/113 sets no start date for its changes to this Law, so we use the date of publication. "
                 "Article 1 gives the Authority's present name; in 2017 it was the General Authority of Zakat and Tax.",
                 "لم يحدد المرسوم م/113 تاريخًا لسريان تعديلاته على هذا النظام، ولذلك نعتمد تاريخ النشر. "
                 "وتذكر المادة 1 الاسم الحالي للهيئة، وكان اسمها في عام 2017 الهيئة العامة للزكاة والدخل.")
    if act_id == "sa-vat-ir":
        note = t(lang, "The Regulations apply with the VAT Law, from 1 January 2018. Two "
                 "resolutions printed on 12 January 2018 changed Articles 8, 53, 63 and 66; one of them, 9-3-2017, is not in ZATCA's list. ZATCA credits most changes of 1 July 2020 to Resolution 7-2-20; the "
                 "gazette printed all of them with Resolution 2-3-20, which sets that date. The start "
                 "date of 9-3-19 follows a ZATCA guide; the gazette printed it on 26 July 2019. Resolution "
                 "6-5-20 states no start date, so we use the date of publication. Resolution 05-09-22 took effect on the day it was issued, "
                 "before it was published. Article 47(3) applies from 1 January 2026.",
                 "تسري اللائحة مع نظام ضريبة القيمة المضافة منذ 1 يناير 2018. وعدّل قراران نُشرا في 12 يناير 2018 "
                 "المواد 8 و53 و63 و66، وأحدهما، رقم 9-3-2017، غير وارد في قائمة الهيئة. وتنسب الهيئة معظم تعديلات 1 يوليو 2020 إلى القرار 7-2-20، "
                 "وقد نشرتها الجريدة الرسمية كلها مع القرار 2-3-20 الذي حدد هذا التاريخ. "
                 "ويستند تاريخ نفاذ القرار 9-3-19 إلى دليل صادر عن الهيئة، وقد نُشر في النسخة الورقية بتاريخ 26 يوليو 2019. ولا يحدد القرار 6-5-20 "
                 "تاريخ نفاذ، ولذلك نعتمد تاريخ النشر. وسرى القرار 05-09-22 من تاريخ صدوره قبل نشره. ويُعمل بالفقرة 3 من المادة 47 "
                 "اعتبارًا من 1 يناير 2026.")
    return (f'<section class="pit-history" id="editions"><h3>{t(lang, "Editions", "النُّسخ")}</h3>'
            f'<ul class="pit-timeline">{"".join(rows)}</ul><p class="pit-note">{note}</p></section>')


def version_label(versions: list[dict], lang: str, act_id: str) -> str:
    """One line for an act without amendments, shown in place of the "Consolidated" date."""
    start = _day(versions[-1]["effective_from_gregorian"], lang)
    checked = _day(CHECKED_ON, lang)
    if act_id == "gcc-vat-agreement":  # the notice above the text covers the 2026 amendments
        return t(lang, f"Original text, applied in Saudi Arabia since {start}", f"النص الأصلي، مطبق في المملكة منذ {start}")
    if act_id in ("sa-einvoicing-res", "sa-excise-law", "sa-vat-ir"):
        start = _day(versions[0]["effective_from_gregorian"], lang)
        return t(lang, f"Text in force since {start}", f"النص نافذ منذ {start}")
    return t(lang, f"Text in force since {start}; no amendments found as of {checked}",
             f"النص نافذ منذ {start}، ولم نجد تعديلات عليه حتى {checked}")


def article_versions_html(versions: list[dict], lang: str, act_id: str = "sa-vat-law") -> str:
    if len(versions) < 2:
        return ""
    rows, texts = [], []
    for k, v in enumerate(versions):
        what = t(lang, "current text, shown above", "النص الحالي المعروض أعلاه") if k == 0 else t(lang, "earlier text", "نص سابق")
        by = _instrument(v, lang)
        rows.append(f'<li class="tl-row{" tl-current" if k == 0 else ""}"><span class="tl-marker" aria-hidden="true">{"●" if k == 0 else "○"}</span>'
                    f'<div class="tl-body"><span class="tl-head">{_period(v, lang)}: {what}</span>'
                    f'<span class="tl-date">{by}</span></div></li>')
        if k == 0:
            texts.append(_unsigned_note(versions, lang))
            if (act_id, v["display_number"]) in CURRENT_NOTES:
                texts.append(f'<p>{CURRENT_NOTES[act_id, v["display_number"]][lang == "ar"]}</p>')
            continue
        old, new = v["body_ar"], versions[k - 1]["body_ar"]
        by_row = new.count("\n") >= ROW_DIFF_FROM
        # The earlier texts of the Regulations are spelled less carefully, so their diff ignores spelling.
        diff = _row_diff(old, new) if by_row or act_id == "sa-vat-ir" else _word_diff(old, new)
        changes = (f'<h4>{t(lang, "What changed (Arabic text)", "ما الذي تغيّر")}</h4>'
                   + (f'<p class="pit-note">{t(lang, "Only the rows that changed are listed. Differences in spelling and punctuation are left out.", "تُعرض الصفوف التي تغيّرت فقط، دون فروق الإملاء وعلامات الترقيم.")}</p>' if by_row else
                      f'<p class="pit-note">{t(lang, "Only the paragraphs that changed are listed. Differences in spelling and punctuation are left out.", "تُعرض الفقرات التي تغيّرت فقط، دون فروق الإملاء وعلامات الترقيم.")}</p>' if act_id == "sa-vat-ir" else "")
                   + f'<div class="body body-ar vdiff" lang="ar" dir="rtl" translate="no">{diff}</div>'
                   f'<p class="pit-note">{t(lang, "Underlined: added.", "ما تحته خط: مضاف.")}{t(lang, " Struck through: removed.", " المشطوب: محذوف.") if "<del>" in diff else ""}</p>') if diff else ""
        period = _period(v, lang)[0].lower() + _period(v, lang)[1:]
        texts.append(f'<h4>{t(lang, "Text in force", "النص النافذ")} {period}</h4>')
        if by_row:  # a long annex: the changes first, the full earlier text on request
            summary, _, body = _earlier_body(v, lang).partition('<div class="body')
            texts += [summary, changes, f'<details class="earlier"><summary>{t(lang, "Full earlier text", "النص السابق كاملًا")}</summary>'
                      f'<div class="body{body}</details>']
        else:
            texts += [_earlier_body(v, lang), changes]
    return (f'<section class="pit-history" id="versions"><h3>{t(lang, "Versions of", "نُسخ")} {WORDS[act_id][lang == "ar"][2]}</h3>'
            f'<ul class="pit-timeline">{"".join(rows)}</ul>{"".join(texts)}</section>')


def twin_versions(versions: list[dict]) -> list[dict]:
    """Machine-readable version list for the article twins (NZML-089)."""
    out = []
    for v in versions:
        note = NOTES.get((_act_of(v), v["display_number"], v["effective_from_gregorian"]))
        body = v["body_ar"].strip()
        out.append({
            "in_force_from": v["effective_from_gregorian"],
            "in_force_to": v["effective_to_gregorian"],
            "is_current": v["effective_to_gregorian"] is None,
            "instrument_en": _instrument(v, "en"),
            "instrument_ar": _instrument(v, "ar"),
            "body_ar": body,
            "ar_body_sha256": _ar_body_sha256(body),
            **({"summary_en": v["en_delta_summary"]} if v["en_delta_summary"] else {}),
            **({"note_en": re.sub(r'<a href="([^"]+)">(.*?)</a>', rf"\2 ({BASE_URL}\1)", note[0])} if note else {}),
            "source_url": v["instrument"]["source_url"],
            "reviewed": v["signed"],
        })
        if "note_en" in out[-1]:
            out[-1]["note_en"] = re.sub(r"<[^>]+>", "", out[-1]["note_en"])
    return out


def write_law_twins(articles: list[dict], versions: dict[int, list[dict]]) -> None:
    """Whole VAT Law with every version of every article: /en/sa/vat/law.json and .md."""
    url = f"{BASE_URL}/en/sa/vat/law/"
    how = ("To read the Law as of a date, take for each article the version with in_force_from <= date and "
           "in_force_to >= date (null means still in force). The Law took effect on 2018-01-01.")
    items = [{"article_number": a["article_number"], "url": f"{url}article-{a['article_number']}/",
              "body_en_current": a["body_en"], "versions": twin_versions(versions[int(a["article_number"])])}
             for a in articles]
    changed = [i for i in items if len(i["versions"]) > 1]
    write(SITE / "en/sa/vat/law.json", json.dumps({
        "schema_version": "1.0", "url": url, "act_name_en": "Value Added Tax Law", "act_name_ar": "نظام ضريبة القيمة المضافة",
        "royal_decree": "M/113", "authoritative_language": "ar", "amendments_checked_on": CHECKED_ON, "how_to_use": how,
        "articles_changed": [i["article_number"] for i in changed], "license_url": f"{BASE_URL}/en/about/#license",
        "articles": items}, ensure_ascii=False, indent=2))
    lines = ["# Saudi Value Added Tax Law (Royal Decree M/113): full text with earlier versions", "",
             f"> **Page:** <{url}> · **Authoritative language:** Arabic",
             f"> **Amendments checked on:** {CHECKED_ON}",
             f"> **Changed since 2018-01-01:** {len(changed)} of {len(items)} articles: "
             + ", ".join(f"Article {i['article_number']} (from {i['versions'][0]['in_force_from']})" for i in changed),
             "> English is an unofficial translation of the current text. The Arabic original prevails.", ""]
    for i in items:
        current = i["versions"][0]
        lines += [f"## Article {i['article_number']}", "",
                  f"In force since {current['in_force_from']} ({current['instrument_en']}). <{i['url']}>", "",
                  current["body_ar"], "", i["body_en_current"], ""]
        if len(i["versions"]) > 1:
            lines += version_md_lines(i["versions"])
    write(SITE / "en/sa/vat/law.md", "\n".join(lines) + "\n")


EXIT_SIG_FAILURE = 7
"""Hard failure code reserved for build-time hash gate. Any non-zero
build step calling this module must propagate it unchanged so release.py
exits 7 and CI blocks the deploy."""


class _GateFailure(Exception):
    """Raised by iteration helpers on unreadable/unparseable inputs so
    the gate exits 7 instead of silently continuing (N7 fix)."""


def _iter_verified_redactions(pit_dir: Path):
    """Yield (path, dict) for every coverage_status=verified redaction.
    N7 fix: raise on corrupt files; the gate must fail rather than
    silently skip a tampered record."""
    flat = pit_dir / "redactions.json"
    if flat.exists():
        try:
            with flat.open() as f:
                data = json.load(f)
        except (OSError, json.JSONDecodeError) as exc:
            raise _GateFailure(f"{flat}: unreadable or malformed JSON ({exc})")
        for r in data.get("redactions") or []:
            if r.get("coverage_status") == "verified":
                yield flat, r
    for act_dir in pit_dir.iterdir():
        if not act_dir.is_dir():
            continue
        red_root = act_dir / "redactions"
        if not red_root.exists():
            continue
        for rpath in red_root.rglob("*.json"):
            try:
                with rpath.open() as f:
                    r = json.load(f)
            except (OSError, json.JSONDecodeError) as exc:
                raise _GateFailure(f"{rpath}: unreadable or malformed JSON ({exc})")
            if isinstance(r, dict) and r.get("coverage_status") == "verified":
                yield rpath, r


def _iter_amendment_events(pit_dir: Path):
    """Yield (path, dict) for every amendment_event across flat + per-act."""
    flat = pit_dir / "amendment_events.json"
    if flat.exists():
        with flat.open() as f:
            data = json.load(f)
        for ev in data.get("amendment_events") or []:
            yield flat, ev
    for act_dir in pit_dir.iterdir():
        if not act_dir.is_dir():
            continue
        per_act = act_dir / "amendment_events.json"
        if per_act.exists():
            with per_act.open() as f:
                data = json.load(f)
            for ev in data.get("amendment_events") or []:
                yield per_act, ev


def _load_signed_adjudications(pit_dir: Path) -> dict[str, dict]:
    """Return {redaction_id: latest_redaction_sign_record} from the ledger.
    N7 fix: raise on malformed ledger — a tampered revocation record
    silently skipped would let a revoked redaction ship."""
    ledger = pit_dir / "adjudications.jsonl"
    out: dict[str, dict] = {}
    if not ledger.exists():
        return out
    for i, line in enumerate(ledger.read_text().splitlines(), 1):
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError as exc:
            raise _GateFailure(f"adjudications.jsonl line {i}: malformed ({exc})")
        if rec.get("record_type") == "redaction_sign":
            out[rec["subject_id"]] = rec
        elif rec.get("record_type") == "revocation":
            out.pop(rec.get("subject_id"), None)
    return out


def pit_build_gate(pit_dir: Path) -> int:
    """Design §11.3 build-time hash gate. Returns 0 on pass, EXIT_SIG_FAILURE
    on any signature mismatch, dangling FK, or reverse-FK orphan.

    Checks performed:
      1. verify_signature() recomputation must match sha256_signed.
      2. For each source_amendment_event_id (forward FK):
         a. event exists in amendment_events stock.
         b. event.verified == True.
         c. ledger has a redaction_sign record for this redaction whose
            artifact_sha256 == redaction.sha256_signed.
      3. N7 fix: reverse FK — every un-revoked redaction_sign in the
         ledger must match a live verified redaction with the same hash.
      4. N7 fix: verified redactions must have non-empty
         source_amendment_event_ids (an enact R_0 cites its enacting event).
      5. N7 fix: unreadable/malformed JSON anywhere → fail, not skip.
    """
    pit_dir = pit_dir.resolve()
    failures: list[str] = []

    try:
        events_by_id: dict[str, dict] = {}
        for _p, ev in _iter_amendment_events(pit_dir):
            eid = ev.get("event_id")
            if eid:
                events_by_id[eid] = ev
        signed_ledger = _load_signed_adjudications(pit_dir)
        verified_redactions_by_id: dict[str, dict] = {}
        for rpath, red in _iter_verified_redactions(pit_dir):
            rid = red.get("redaction_id") or ""
            if rid:
                verified_redactions_by_id[rid] = red
    except _GateFailure as exc:
        print(f"[pit_build_gate] FAIL: {exc}", file=sys.stderr)
        return EXIT_SIG_FAILURE

    seen_any = bool(verified_redactions_by_id)
    for rid, red in verified_redactions_by_id.items():
        if not red.get("sha256_signed"):
            failures.append(f"{rid}: verified redaction missing sha256_signed")
            continue
        if not verify_signature(red):
            reason = signature_mismatch_reason(red) or "unknown"
            failures.append(f"{rid}: signature verification failed — {reason}")
            continue
        src_ids = red.get("source_amendment_event_ids") or []
        if not src_ids:
            failures.append(f"{rid}: verified redaction has empty source_amendment_event_ids")
        for eid in src_ids:
            ev = events_by_id.get(eid)
            if ev is None:
                failures.append(f"{rid}: dangling source_amendment_event_id `{eid}` (no matching event)")
                continue
            if not ev.get("verified"):
                failures.append(
                    f"{rid}: source event `{eid}` has verified=false; signed redaction cannot cite it"
                )
        if signed_ledger and rid in signed_ledger:
            if signed_ledger[rid].get("artifact_sha256") != red["sha256_signed"]:
                failures.append(
                    f"{rid}: ledger sha256 drift — ledger has "
                    f"{signed_ledger[rid].get('artifact_sha256', '<none>')[:16]}…, "
                    f"redaction has {red['sha256_signed'][:16]}…"
                )
        elif (pit_dir / "adjudications.jsonl").exists() and rid not in signed_ledger:
            failures.append(
                f"{rid}: no un-revoked redaction_sign record in ledger (either never signed or later revoked)"
            )

    # N7 reverse-FK check: every ledger redaction_sign must have a live
    # matching verified redaction. An un-revoked sign with no on-disk
    # redaction means a signed record got deleted after signing.
    for rid, rec in signed_ledger.items():
        if rid not in verified_redactions_by_id:
            failures.append(
                f"{rid}: ledger carries un-revoked redaction_sign but no verified redaction exists on disk"
            )

    if not seen_any and not signed_ledger:
        print("[pit_build_gate] no verified redactions found — nothing to check")
        return 0

    for f in failures:
        print(f"[pit_build_gate] FAIL: {f}", file=sys.stderr)
    if failures:
        print(f"[pit_build_gate] {len(failures)} failure(s); aborting build with exit code {EXIT_SIG_FAILURE}", file=sys.stderr)
        return EXIT_SIG_FAILURE
    print("[pit_build_gate] GATE CLEAR")
    return 0


def main() -> int:
    """CLI entry — scan a pit_dir and exit with the gate result."""
    import argparse
    ap = argparse.ArgumentParser(description="PIT build-time signature + FK gate (NZML-081 §11.3)")
    ap.add_argument("--pit-dir", default=str(_REPO / "data" / "pit"))
    args = ap.parse_args()
    return pit_build_gate(Path(args.pit_dir))


if __name__ == "__main__":
    sys.exit(main())
