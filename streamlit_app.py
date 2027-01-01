import base64
import copy
import hashlib
import hmac
import io
import json
import math
import mimetypes
import re
import secrets
import tempfile
import time
import xml.etree.ElementTree as ET
import zipfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo

import streamlit as st
import streamlit.components.v1 as components

import sheets as db


# ---------- Dil dəstəyi: AZ (defolt) · EN · RU ----------
# Yalnız interfeys mətnləri tərcümə olunur. Fənn, tələbə və tyutor adları, Sheets-də saxlanılan
# məlumat dəyərləri (Gəlmədi, Payız, Kəsildi və s.), Word/Excel sənədləri və fayl adları dəyişmir.
# Tərcümə ekrana çıxanda aparılır: st.* çağırışları _UIProxy-dən keçir. Defolt AZ-də heç nə dəyişmir.

UI_LANG_KEY = "lang"
UI_LANG_CHOICES = (("az", "AZ"), ("en", "EN"), ("ru", "RU"))
_PH_RE = re.compile(r"\{[^{}]+\}")
_I18N_INDEX = {}
_DIALOG_CACHE = {}
_SIGNATURE_PADS = {}

_UI_TEXT_FIRST = frozenset({
    "markdown", "caption", "info", "warning", "error", "success", "header", "subheader", "title",
    "text", "button", "download_button", "link_button", "form_submit_button", "expander", "popover",
    "toast", "spinner", "metric", "checkbox", "toggle", "text_input", "text_area", "number_input",
    "date_input", "selectbox", "radio", "multiselect", "file_uploader", "slider", "select_slider",
})
_UI_FORMAT_FUNC = frozenset({"selectbox", "radio", "multiselect"})
_UI_BOX_FUNCS = frozenset({"columns", "tabs", "expander", "popover", "container", "form"})
_UI_WRAPPED = _UI_TEXT_FIRST | _UI_BOX_FUNCS | frozenset({"write"})
_UI_TEXT_KW = ("label", "help", "placeholder", "caption", "body", "text", "title")


def ui_lang():
    """Aktiv interfeys dili (az, en, ru). Tanınmayan və ya qeyri-müəyyən dəyər AZ sayılır."""
    try:
        code = st.session_state.get(UI_LANG_KEY, "az")
    except Exception:
        return "az"
    return code if code in ("en", "ru") else "az"


def _build_i18n_index(lang):
    static, templates = {}, []
    for az, text in I18N_TABLES[lang].items():
        if not _PH_RE.search(az):
            static[az] = text
            continue
        parts = _PH_RE.split(az)
        pattern = re.compile("(.*?)".join(re.escape(p) for p in parts), re.S)
        templates.append((len(az), pattern, _PH_RE.findall(az), text))
    templates.sort(key=lambda t: -t[0])
    alts = []
    for key in sorted(static, key=len, reverse=True):
        head = r"(?<!\w)" if re.match(r"\w", key[0]) else ""
        tail = r"(?!\w)" if re.match(r"\w", key[-1]) else ""
        alts.append(head + re.escape(key) + tail)
    word_re = re.compile("|".join(alts)) if alts else None
    return {"static": static, "templates": [t[1:] for t in templates], "word_re": word_re}


def _i18n_index(lang):
    index = _I18N_INDEX.get(lang)
    if index is None:
        index = _I18N_INDEX[lang] = _build_i18n_index(lang)
    return index


def _capture_text(index, value, depth):
    """Şablonun yer tutucusuna düşən dəyər (məs. 'Gəlmədi', 'giriş balı'): yalnız tam uyğunluq və şablon yoxlanır."""
    core = value.strip()
    if not core:
        return value
    if core in index["static"]:
        return value.replace(core, index["static"][core], 1)
    if depth == 0:
        translated = _match_template(index, value, depth + 1)
        if translated is not None:
            return translated
    return value


def _match_template(index, text, depth=0):
    if len(text) > 4000:  # uzun mətnlərdə şablon axtarılmır (performans)
        return None
    for pattern, names, template in index["templates"]:
        found = pattern.fullmatch(text)
        if found is None:
            continue
        values = {}
        for name, value in zip(names, found.groups()):
            values.setdefault(name, _capture_text(index, value, depth))
        return _PH_RE.sub(lambda m: values.get(m.group(0), m.group(0)), template)
    return None


def _tr_core(index, text, allow_sub):
    translated = index["static"].get(text)
    if translated is not None:
        return translated
    translated = _match_template(index, text)
    if translated is not None:
        return translated
    if allow_sub and index["word_re"] is not None:
        return index["word_re"].sub(lambda m: index["static"][m.group(0)], text)
    return text


def _tr_with(text, allow_sub):
    if not isinstance(text, str) or not text.strip():
        return text
    lang = ui_lang()
    if lang == "az" or "data-noi18n" in text:
        return text
    index = _i18n_index(lang)
    whole = index["static"].get(text)  # boşluqlu şablonlar üçün əvvəl xam mətn yoxlanır
    if whole is None:
        whole = _match_template(index, text)
    if whole is not None:
        return whole
    core = text.strip()
    lead = text[: len(text) - len(text.lstrip())]
    trail = text[len(text.rstrip()):]
    return lead + _tr_core(index, core, allow_sub) + trail


def tr(text, deep=False):
    """Mətni aktiv dilə çevirir. Uzun HTML/JS mətnlərində daxili ifadələr yalnız deep=True ilə dəyişir."""
    allow_sub = deep or not isinstance(text, str) or len(text) <= 3000
    return _tr_with(text, allow_sub)


def tr_exact(text):
    """Yalnız tam uyğunluq (seçim etiketləri üçün): məlumat dəyərləri heç vaxt dəyişmir."""
    return _tr_with(text, False)


def _ui_translate(name, args, kwargs):
    args = list(args)
    if name == "write":
        args = [tr(a) for a in args]
    elif name == "tabs":
        if args and isinstance(args[0], (list, tuple)):
            args[0] = [tr(x) for x in args[0]]
    elif name in _UI_TEXT_FIRST and args and isinstance(args[0], str):
        args[0] = tr(args[0])
    for key in _UI_TEXT_KW:
        if isinstance(kwargs.get(key), str):
            kwargs[key] = tr(kwargs[key])
    if name in _UI_FORMAT_FUNC:
        fmt = kwargs.get("format_func") or str
        kwargs["format_func"] = lambda value, _fmt=fmt: tr_exact(_fmt(value))
    return tuple(args), kwargs


class _UIBox:
    """Konteyner (sütun, tab, expander, form, popover): içindəki st çağırışları da tərcümə olunur."""

    def __init__(self, box):
        object.__setattr__(self, "_box", box)

    def __enter__(self):
        self._box.__enter__()
        return self

    def __exit__(self, *exc):
        return self._box.__exit__(*exc)

    def __getattr__(self, name):
        attr = getattr(self._box, name)
        if name in _UI_WRAPPED and callable(attr):
            return _UIFunc(attr, name)
        return attr


def _ui_box(obj):
    if isinstance(obj, list):
        return [_UIBox(x) for x in obj]
    if isinstance(obj, tuple):
        return tuple(_UIBox(x) for x in obj)
    return _UIBox(obj)


class _UIFunc:
    """st.* funksiyasının sarğısı: mətn arqumentlərini aktiv dilə çevirir, konteynerləri sarır."""

    def __init__(self, fn, name):
        object.__setattr__(self, "_fn", fn)
        object.__setattr__(self, "_name", name)

    def __call__(self, *args, **kwargs):
        if ui_lang() == "az":
            return self._fn(*args, **kwargs)
        args, kwargs = _ui_translate(self._name, args, kwargs)
        result = self._fn(*args, **kwargs)
        return _ui_box(result) if self._name in _UI_BOX_FUNCS else result

    def __getattr__(self, name):
        return getattr(self._fn, name)

    def __setattr__(self, name, value):
        setattr(self._fn, name, value)


class _UIProxy:
    """streamlit modulunun sarğısı: mətn çağırışları tərcümə olunur, qalan hər şey olduğu kimi qalır."""

    def __init__(self, real):
        object.__setattr__(self, "_real", real)

    def __getattr__(self, name):
        attr = getattr(self._real, name)
        if name in _UI_WRAPPED and callable(attr):
            return _UIFunc(attr, name)
        return attr

    def __setattr__(self, name, value):
        setattr(self._real, name, value)


st = _UIProxy(st)


def _build_dialog(title, body, width):
    if width:
        try:
            return st.dialog(title, width=width)(body)
        except TypeError:  # bu Streamlit versiyasında "width" parametri yoxdur
            pass
    return st.dialog(title)(body)


def _make_dialog(title, body, width="large"):
    """Dialoq: başlıq və quruluş aktiv dilə görə çağırış anında qurulur (dil dəyişəndə yenilənir)."""
    def _open(*args, **kwargs):
        text = tr(title)
        key = (ui_lang(), text, width)
        dialog = _DIALOG_CACHE.get(key)
        if dialog is None:
            dialog = _DIALOG_CACHE[key] = _build_dialog(text, body, width)
        return dialog(*args, **kwargs)
    return _open


def _lang_css():
    """Dil düymələri və yuxarı sətir: telefonda da tək sətirdə qalır (sütunlar alt-alta düşmür)."""
    cur = ui_lang()
    return (
        ".st-key-lang_az button, .st-key-lang_en button, .st-key-lang_ru button {"
        " min-height: 34px !important; min-width: 46px !important; width: auto !important;"
        " padding: 2px 6px !important; border-radius: 10px !important; font-weight: 800 !important;"
        " background: #D1FAE5 !important; color: #064E3B !important; border: 1px solid #A7F3D0 !important; }"
        f" .st-key-lang_{cur} button {{ background: #064E3B !important; color: #FFFFFF !important;"
        " border-color: #064E3B !important; }"
        ' div[data-testid="stHorizontalBlock"]:has(.st-key-lang_az) {'
        " flex-wrap: nowrap !important; align-items: center !important; gap: 6px !important; }"
        ' div[data-testid="stHorizontalBlock"]:has(.st-key-lang_az) > div {'
        " width: auto !important; min-width: 0 !important; flex: 0 0 auto !important; }"
        ' div[data-testid="stHorizontalBlock"]:has(.st-key-lang_az) > div:not(:has(button)) {'
        " flex: 1 1 0 !important; }"
    )


# Streamlit-in yuxarı alətlər çubuğu (Share, ulduz, qələm, GitHub) tələbəyə və tyutora görünmür
CHROME_CSS = """<style>
[data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stToolbarActions"],
[data-testid="stDecoration"], [data-testid="stStatusWidget"], [data-testid="stAppDeployButton"],
.stAppDeployButton, #MainMenu, footer { display: none !important; }
</style>"""


def _set_ui_lang(code):
    st.session_state[UI_LANG_KEY] = code


def lang_switch(cols):
    """Dil seçicisi (AZ · EN · RU). Seçilmiş dil tünd yaşıl düymə kimi göstərilir."""
    for (code, label), col in zip(UI_LANG_CHOICES, cols):
        with col:
            st.button(label, key=f"lang_{code}", on_click=_set_ui_lang, args=(code,), use_container_width=True)


def apply_lang_from_query():
    """?lang=en və ya ?lang=ru ilə açılış dili. Sessiyada dil artıq varsa URL onu dəyişmir."""
    try:
        if UI_LANG_KEY in st.session_state:
            return
        value = str(st.query_params.get("lang", "")).lower()
    except Exception:
        return
    if value in ("en", "ru"):
        st.session_state[UI_LANG_KEY] = value

try:  # Excel yükləmə üçün. requirements.txt-də "openpyxl" olmalıdır.
    import openpyxl
except ImportError:
    openpyxl = None

st.set_page_config(page_title="25% imtahanına qeydiyyat", page_icon="🎓", layout="wide")

BAKU = ZoneInfo("Asia/Baku")
MAX_RECEIPT_MB = 10
MAX_SUBJECTS = 2                 # yalnız "25%" növ müraciətlərinə tətbiq olunur
LIVE_REFRESH_SECONDS = 5
UNGROUPED = "Qrupsuz"
REGISTER_URL = "https://arayishmuracietmerhelesi.streamlit.app/"
PW_HASH_PREFIX = "pbkdf2_sha256$"

# Müraciətin növü (sheet-də "25% or Gəlmədi" sütunu, record açarı: "kind")
KIND_25 = "25%"
KIND_ABSENT = "Gəlmədi"
KIND_OPTIONS = [KIND_25, KIND_ABSENT]
KIND_CLASS = {KIND_25: "pill-kind25", KIND_ABSENT: "pill-kindabs"}

STATUS_RECEIVED = "Müraciətiniz qəbul edildi"
STATUS_REVIEW = "Müraciətinizə baxılır"
STATUS_APPROVED = "Müraciətiniz təsdiq edildi"
STATUS_CANCELLED = "Müraciətiniz ləğv edildi"
STATUSES = [STATUS_RECEIVED, STATUS_REVIEW, STATUS_APPROVED, STATUS_CANCELLED]
# Tyutor üçün ekranda görünən yazılar (sheet-dəki dəyər dəyişmir)
TUTOR_STATUS_LABEL = {
    STATUS_RECEIVED: "Müraciət qəbul edildi",
    STATUS_REVIEW: "Müraciətə baxılır",
    STATUS_APPROVED: "Müraciət təsdiq edildi",
    STATUS_CANCELLED: "Müraciət ləğv edildi",
}

# Tyutor tərəfi: yalnız irəli keçid. Cari status və ondan sonrakılar göstərilir.
# Təsdiqlənmiş müraciət dəyişmir, ləğv edilmiş müraciət də dəyişmir.
STATUS_FLOW = {
    STATUS_RECEIVED: [STATUS_RECEIVED, STATUS_REVIEW, STATUS_APPROVED, STATUS_CANCELLED],
    STATUS_REVIEW: [STATUS_REVIEW, STATUS_APPROVED, STATUS_CANCELLED],
    STATUS_APPROVED: [STATUS_APPROVED],
    STATUS_CANCELLED: [STATUS_CANCELLED],
}

# Tələbə tərəfi
STUDENT_STATUS_CLASS = {
    STATUS_RECEIVED: "pill-received",
    STATUS_REVIEW: "pill-review",
    STATUS_APPROVED: "pill-approved",
    STATUS_CANCELLED: "pill-cancelled",
}
PROGRESS_STEPS = [STATUS_RECEIVED, STATUS_REVIEW, STATUS_APPROVED]
PROGRESS_LABELS = ["Qəbul", "Baxılır", "Təsdiq"]

# Tyutor tərəfi: rəng nişanı (status_kind üzrə)
KIND_EMOJI = {"ok": "🟢", "wait": "🟡", "bad": "🔴"}

SEASONS = ["Payız", "Yaz"]
SEASON_NONE = "Seçilməyib"

STUDENT_INTRO = (
    "Məlumatları səhv qeyd etmisiniz və ya qeydiyyatdan keçməmisiniz. "
    "<b>Arayış portalından</b> qeydiyyatdan keçmisinizsə, orada təyin etdiyiniz <b>şifrəni</b> daxil edin. "
    "Qeydiyyatdan keçməmisinizsə, <a href=\"" + REGISTER_URL + "\" target=\"_blank\">arayış saytında</a> "
    "şifrə təyin edin və sonra bu səhifəyə qayıdıb yenidən daxil olun."
)

# ---------- Dizayn: referans portalın (BDU) yaşıl xalça fonu, banner və "sənəd" girişi ----------

def _tile_uri(kind, color, opacity):
    """Xalça (carpet) və kilim (kilim) naxışının SVG data-URI-si."""
    if kind == "carpet":
        svg = (f"<svg xmlns='http://www.w3.org/2000/svg' width='48' height='48' viewBox='0 0 48 48'>"
               f"<g opacity='{opacity}'><g fill='none' stroke='{color}' stroke-width='1.1'>"
               "<path d='M24 2 L46 24 L24 46 L2 24 Z'/><path d='M24 9 L39 24 L24 39 L9 24 Z'/>"
               "<path d='M0 0h5v5H0zM43 0h5v5h-5zM0 43h5v5H0zM43 43h5v5h-5z'/>"
               "<path d='M24 15 C31 17 32 26 24 32 C18 27 19 20 24 15 Z'/></g>"
               f"<g fill='{color}'><circle cx='24' cy='24' r='1.8'/><circle cx='24' cy='2' r='1.3'/><circle cx='24' cy='46' r='1.3'/>"
               "<circle cx='2' cy='24' r='1.3'/><circle cx='46' cy='24' r='1.3'/></g></g></svg>")
    else:
        svg = (f"<svg xmlns='http://www.w3.org/2000/svg' width='32' height='14' viewBox='0 0 32 14'>"
               f"<g opacity='{opacity}'><g fill='none' stroke='{color}' stroke-width='1.2'>"
               "<path d='M0 7 L8 1 L16 7 L24 1 L32 7'/><path d='M0 7 L8 13 L16 7 L24 13 L32 7'/></g>"
               f"<g fill='{color}'><path d='M8 5 L10 7 L8 9 L6 7Z'/><path d='M24 5 L26 7 L24 9 L22 7Z'/></g></g></svg>")
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode("ascii")


def _skyline_uri(color, opacity):
    """Bakı siluetinin (Qız Qalası, Heydər Əliyev Mərkəzi, Alov Qüllələri) tək rəngli SVG-si."""
    def rect(x, w, h):
        return f"M{x} 114 V{114 - h} H{x + w} V114 Z"
    left = "".join(rect(x, w, h) for x, w, h in [(8, 12, 8), (24, 14, 14), (42, 12, 10), (58, 16, 22), (78, 12, 16), (94, 18, 26), (116, 12, 18), (130, 16, 30)])
    right = "".join(rect(x, w, h) for x, w, h in [(754, 16, 30), (774, 12, 18), (790, 18, 26), (812, 12, 16), (830, 16, 22), (850, 12, 10), (866, 14, 14), (884, 12, 8)])
    center = (
        "M6 94 V80 H22 V94 Z M26 94 V70 H40 V94 Z M44 94 V84 H62 V94 Z M66 94 V74 H80 V94 Z M84 94 V86 H104 V94 Z M108 94 V78 H122 V94 Z M126 94 V88 H142 V94 Z "
        "M158 94 L161 46 H191 L194 94 Z M157 46 V41 H195 V46 Z M163 41 V31 H189 V41 Z M165 31 L176 21 L187 31 Z M194 94 V58 L203 64 V94 Z "
        "M222 94 C230 76 248 72 264 68 C288 62 304 52 322 42 C336 34 348 40 352 54 C356 68 364 84 372 94 Z "
        "M398 94 L400 44 C401 28 410 16 416 4 C423 18 428 32 428 48 L430 94 Z "
        "M434 94 L435 56 C436 42 442 32 448 20 C454 32 458 44 458 58 L460 94 Z "
        "M464 94 L465 66 C466 54 471 46 476 36 C481 46 484 56 484 68 L486 94 Z "
        "M494 94 V80 H508 V94 Z M512 94 V68 H524 V94 Z M533 94 V52 H536 V94 Z M531 52 L534.5 42 L538 52 Z "
        "M546 94 V82 H576 V94 Z M548 82 C550 70 574 70 576 82 Z M584 94 V84 H600 V94 Z"
    )
    svg = (f"<svg xmlns='http://www.w3.org/2000/svg' width='900' height='120' viewBox='0 0 900 120'>"
           f"<g fill='{color}' opacity='{opacity}'><path d='M0 114 H900 V120 H0 Z'/><path d='{left}'/><path d='{right}'/>"
           f"<g transform='translate(150 20)'><path d='{center}'/></g></g></svg>")
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode("ascii")


def _layer_css(sel, color, o_bg, o_edge, sky=None):
    """Elementin arxasına xalça naxışı və (ixtiyari) Bakı siluetini qoyur. Mətn üstündə qalır."""
    a = _tile_uri("carpet", color, o_bg)
    b = _tile_uri("kilim", color, o_edge)
    bg = f"url('{b}') repeat-x left top / 32px 14px, url('{b}') repeat-x left bottom / 32px 14px"
    pad = ""
    if sky:
        sky_hex, sky_op, sky_rgba, pad_d, pad_m = sky
        c = _skyline_uri(sky_hex, sky_op)
        bg = (f"url('{c}') no-repeat center bottom 12px / min(100%, 560px) auto, "
              f"linear-gradient({sky_rgba}, {sky_rgba}) no-repeat left bottom 12px / 100% 5px, " + bg)
        pad = (f"{sel} {{ padding-bottom: {pad_d}px !important; }}\n"
               f"@media (max-width: 560px) {{ {sel} {{ padding-bottom: {pad_m}px !important; }} }}\n")
    return (f"{sel} {{ position: relative; overflow: hidden; isolation: isolate; }}\n"
            f"{sel}::before {{ content: ''; position: absolute; inset: 0; z-index: -1; pointer-events: none; background-image: url('{a}'); background-size: 48px 48px; }}\n"
            f"{sel}::after {{ content: ''; position: absolute; inset: 0; z-index: -1; pointer-events: none; background: {bg}; }}\n"
            + pad)


def _page_bg_css():
    """Səhifənin fonu: yaşıl qradient, xalça və kilim naxışı, mərkəzdə yarı-şəffaf "vərəq"."""
    carpet = _tile_uri("carpet", "#047857", 0.55)
    kilim = _tile_uri("kilim", "#047857", 0.80)
    css = """
.stApp { isolation: isolate; background: radial-gradient(ellipse 95% 75% at 50% 28%, #ECFDF3 0%, #BFF3D2 55%, #7DDCA0 100%) !important;
  --text-color: #1F2937 !important; --background-color: #FFFFFF !important; --secondary-background-color: #FFFFFF !important; }
[data-testid="stAppViewContainer"], [data-testid="stMain"], section.main { background: transparent !important; }
[data-testid="stHeader"] { background: url('__K__') repeat-x left bottom / 32px 14px, #ECFDF3 !important; border-bottom: 1px solid rgba(16,185,129,.25); }
.stApp::before { content: ''; position: fixed; inset: 0; z-index: -1; pointer-events: none; background: url('__C__') 0 0 / 48px 48px;
  -webkit-mask-image: radial-gradient(ellipse 70% 60% at 50% 35%, rgba(0,0,0,.30) 0%, rgba(0,0,0,.48) 45%, #000 100%); mask-image: radial-gradient(ellipse 70% 60% at 50% 35%, rgba(0,0,0,.30) 0%, rgba(0,0,0,.48) 45%, #000 100%); }
.stApp::after { content: ''; position: fixed; inset: 0; z-index: -1; pointer-events: none; background: url('__K__') repeat-x left bottom / 32px 14px; }
@media (max-width: 700px) { .stApp::before { -webkit-mask-image: none; mask-image: none; opacity: .5; } }
.block-container, [data-testid="stMainBlockContainer"] { position: relative; padding-bottom: 5rem !important; }
.block-container::before, [data-testid="stMainBlockContainer"]::before { content: ''; position: absolute; inset: 0 0 1.5rem 0; z-index: -1; pointer-events: none; background: rgba(244,254,248,.88); border-radius: 0 0 28px 28px; box-shadow: 0 0 0 1px rgba(16,185,129,.28), 0 12px 44px rgba(6,78,59,.20); }
@media (min-width: 768px) { .block-container::before, [data-testid="stMainBlockContainer"]::before { left: -14px; right: -14px; } }
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] * { color: #134E4A !important; opacity: 1 !important; }
.stTabs [data-baseweb="tab"][aria-selected="false"] p { color: #134E4A !important; font-weight: 700; }
.stTabs [data-baseweb="tab"][aria-selected="true"] p { color: #047857 !important; font-weight: 800; }
[data-testid="stWidgetLabel"], [data-testid="stWidgetLabel"] * { color: #1F2937 !important; }
[data-testid="stCheckbox"] label, [data-testid="stCheckbox"] label *, [data-testid="stRadio"] label, [data-testid="stRadio"] label * { color: #1F2937 !important; }
.stDownloadButton > button, [data-testid="stDownloadButton"] button { background-color: #10B981 !important; color: #FFFFFF !important; border: none !important; border-radius: 10px !important; font-weight: 600 !important; font-size: 16px !important; min-height: 49px; }
.stDownloadButton > button *, [data-testid="stDownloadButton"] button * { color: #FFFFFF !important; }
.stDownloadButton > button:hover, [data-testid="stDownloadButton"] button:hover { background-color: #059669 !important; }
button[kind="primary"], [data-testid="stBaseButton-primary"] { background-color: #059669 !important; border-color: #059669 !important; }
button[kind="primary"]:hover, [data-testid="stBaseButton-primary"]:hover { background-color: #047857 !important; border-color: #047857 !important; }
""".replace("__C__", carpet).replace("__K__", kilim)
    return css


APP_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800;900&display=swap');
@import url('https://fonts.googleapis.com/css2?family=Noto+Serif:ital,wght@0,400;0,700;0,800;0,900;1,400;1,700&display=swap');

/* Dəyişənlər: hər səhifə öz rəng dəsti ilə (tələbə = yaşıl, tyutor = bənövşəyi) */
:root {
  --ink: #1F2937;
  --muted: #134E4A;
  --label: #047857;
  --accent: #047857;
  --num: #134E4A;
  --card-bg: #FFFFFF;
  --line: rgba(16,185,129,.28);
  --chip-bg: #ECFDF5;
}
html, body, .stApp { font-family: 'Manrope', 'Segoe UI', Roboto, sans-serif; }
#MainMenu, footer { visibility: hidden; }
.block-container { padding-top: 1.5rem; padding-bottom: 3rem; max-width: 1180px; }

/* Yazıların hamısı açıq fonda oxunaqlı olsun (qaranlıq mövzuda ağ rəng avtomatik gəlir) */
[data-testid="stWidgetLabel"], [data-testid="stWidgetLabel"] * { color: var(--ink) !important; opacity: 1 !important; }
[data-testid="stCheckbox"] label, [data-testid="stCheckbox"] label * { color: var(--ink) !important; }
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] * { color: var(--muted) !important; opacity: 1 !important; }
[data-testid="stVerticalBlockBorderWrapper"] { background: var(--card-bg) !important; border-radius: 18px !important; }
[data-testid="stForm"] { background: var(--card-bg) !important; border-radius: 18px !important; }
input, textarea { color: #1F2937 !important; }
[data-baseweb="input"], [data-baseweb="base-input"], [data-baseweb="textarea"], [data-baseweb="select"] > div { background-color: #FFFFFF !important; }
[data-baseweb="select"] span, [data-baseweb="select"] div { color: #1F2937 !important; }
[data-baseweb="menu"] *, [data-baseweb="popover"] li { color: #1F2937 !important; }
[data-testid="stFileUploaderDropzone"] { background-color: #FFFFFF !important; }
[data-testid="stFileUploaderDropzone"] * { color: #1F2937 !important; }
div[data-testid="stExpander"] { background: var(--card-bg) !important; border-radius: 16px !important; border: 1px solid var(--line) !important; margin-bottom: .6rem; overflow: hidden; }
div[data-testid="stExpander"] summary p { color: var(--ink) !important; font-weight: 700; font-size: .97rem; }
.stTabs [data-baseweb="tab"] p { color: var(--muted) !important; font-weight: 700 !important; }
.stTabs [data-baseweb="tab"][aria-selected="true"] p { color: var(--accent) !important; font-weight: 800 !important; }

/* Açıq fon: Streamlit qaranlıq mövzuda olsa belə, bütün widget-lər açıq və mətnləri oxunaqlı qalır */
:root, .stApp { color-scheme: light; }
.stApp { color: var(--ink); }
[data-testid="stMarkdownContainer"] p { color: var(--ink); }
[data-testid="stHeader"] { background: transparent !important; }
[data-testid="stHeader"] svg, [data-testid="stToolbar"] svg { fill: var(--ink) !important; color: var(--ink) !important; }
[data-testid="stDecoration"] { display: none !important; }
div[data-testid="stExpander"] details, div[data-testid="stExpander"] summary, div[data-testid="stExpander"] details > div { background-color: var(--card-bg) !important; color: var(--ink) !important; }
div[data-testid="stExpander"] summary svg { fill: var(--ink) !important; }
/* Yazılma sahələri: Streamlit-in daxili qutuları da daxil olmaqla hamısı açıq fonda, mətn tünd rəngdədir */
[data-testid="stTextInput"] div, [data-testid="stTextArea"] div, [data-testid="stNumberInput"] div, [data-testid="stTextInputRootElement"] { background-color: #FFFFFF !important; }
[data-testid="stTextInput"] input, [data-testid="stTextArea"] textarea, [data-testid="stNumberInput"] input { background-color: transparent !important; color: var(--ink) !important; -webkit-text-fill-color: var(--ink) !important; caret-color: var(--ink) !important; }
[data-testid="stTextInput"] input::selection, [data-testid="stTextArea"] textarea::selection { background-color: #DDD6FE; }
input::placeholder, textarea::placeholder { color: #6B7280 !important; opacity: 1 !important; -webkit-text-fill-color: #6B7280 !important; }
[data-testid="InputInstructions"] { color: #6B7280 !important; }
[data-baseweb="select"], [data-baseweb="select"] > div { background-color: #FFFFFF !important; border-color: var(--line) !important; }
[data-baseweb="select"] > div:has(input:disabled) { background-color: #F3F4F6 !important; }
[data-baseweb="select"] div, [data-baseweb="select"] span, [data-baseweb="select"] input { color: var(--ink) !important; -webkit-text-fill-color: var(--ink) !important; opacity: 1 !important; }
[data-baseweb="select"] input::placeholder { color: #6B7280 !important; -webkit-text-fill-color: #6B7280 !important; }
[data-baseweb="select"] svg { fill: var(--ink) !important; }
[data-baseweb="tag"] { background-color: var(--accent) !important; }
[data-baseweb="tag"] span, [data-baseweb="tag"] div { color: #FFFFFF !important; -webkit-text-fill-color: #FFFFFF !important; }
[data-baseweb="popover"] ul, [data-baseweb="menu"] ul, [data-baseweb="popover"] [data-baseweb="menu"] { background-color: #FFFFFF !important; }
[data-baseweb="popover"] li, [data-baseweb="menu"] li, [role="option"] { background-color: #FFFFFF !important; color: var(--ink) !important; }
[data-baseweb="popover"] li:hover, [role="option"]:hover, [role="option"][aria-selected="true"] { background-color: #F5F3FF !important; }
[data-testid="stPopoverBody"] { background-color: #FFFFFF !important; color: var(--ink) !important; }
[data-testid="stFileUploaderDropzone"] button { background-color: #FFFFFF !important; color: var(--ink) !important; border: 1px solid var(--line) !important; }
[data-testid="stFileUploaderDropzone"] button p { color: var(--ink) !important; }
[data-testid="stSlider"] [data-testid="stTickBarMin"], [data-testid="stSlider"] [data-testid="stTickBarMax"], [data-testid="stSlider"] [data-testid="stThumbValue"] { color: var(--ink) !important; }
[data-testid="stCheckbox"] label, [data-testid="stCheckbox"] label * { color: var(--ink) !important; }

/* Seçim qutuları (selectbox / multiselect): içindəki bütün hissələr açıq fonda, mətn tünd rəngdədir */
[data-testid="stSelectbox"] *, [data-testid="stMultiSelect"] * { background-color: #FFFFFF !important; color: var(--ink) !important; -webkit-text-fill-color: var(--ink) !important; }
[data-testid="stSelectbox"] input::placeholder, [data-testid="stMultiSelect"] input::placeholder { color: #6B7280 !important; -webkit-text-fill-color: #6B7280 !important; }
[data-testid="stSelectbox"] svg, [data-testid="stMultiSelect"] svg { fill: var(--ink) !important; }
[data-testid="stMultiSelect"] [data-baseweb="tag"] { background-color: var(--accent) !important; }
[data-testid="stMultiSelect"] [data-baseweb="tag"] * { background-color: transparent !important; color: #FFFFFF !important; -webkit-text-fill-color: #FFFFFF !important; }
[data-testid="stMultiSelect"] [data-baseweb="tag"] svg { fill: #FFFFFF !important; }

/* Bildirişlər (info / success / warning / error): açıq fon, tünd mətn */
/* Bildirişlər: hər şey ağ fonda, mətn tünd; yalnız rəng zolağı fərqlənir */
[data-testid="stAlert"], [data-testid="stAlertContainer"] { background-color: #FFFFFF !important; border: 1px solid var(--line) !important; border-radius: 14px !important; }
[data-testid="stAlert"] * { background-color: transparent !important; color: var(--ink) !important; -webkit-text-fill-color: var(--ink) !important; }
[data-testid="stAlertContentInfo"] { background-color: #EFF6FF !important; }
[data-testid="stAlertContentSuccess"] { background-color: #ECFDF5 !important; }
[data-testid="stAlertContentWarning"] { background-color: #FFFBEB !important; }
[data-testid="stAlertContentError"] { background-color: #FEF2F2 !important; }
/* Kömək (?) pəncərəsi: ağ fon, tünd mətn */
[data-baseweb="tooltip"], [data-baseweb="tooltip"] *, [data-testid="stTooltipContent"], [data-testid="stTooltipContent"] *, [role="tooltip"], [role="tooltip"] * { background-color: #FFFFFF !important; color: var(--ink) !important; -webkit-text-fill-color: var(--ink) !important; }
[data-testid="stAlert"] p, [data-testid="stAlert"] span, [data-testid="stAlert"] div, [data-testid="stAlert"] li { color: var(--ink) !important; }

/* Düymələr */
[data-testid="stBaseButton-secondary"], button[kind="secondary"] { background: var(--card-bg) !important; border: 1px solid var(--line) !important; border-radius: 12px !important; }
[data-testid="stBaseButton-secondary"] p, button[kind="secondary"] p { color: var(--ink) !important; font-weight: 700 !important; }
[data-testid="stBaseButton-primary"] p, button[kind="primary"] p { color: #FFFFFF !important; font-weight: 800 !important; }
.stButton > button, div[data-testid="stFormSubmitButton"] button { border-radius: 12px; font-weight: 700; }

/* Giriş banneri (yaşıl) */
.reg-banner { background: linear-gradient(135deg, #064E3B 0%, #16A34A 100%); padding: 16px 20px 30px 20px; border-radius: 18px; text-align: center; box-shadow: 0 10px 22px rgba(22,163,74,.22); margin-bottom: 12px; }
.reg-banner > * { position: relative; z-index: 1; }
.reg-banner-icon { font-size: 34px; margin-bottom: 2px; }
.reg-banner-title { color: #FFFFFF !important; font-size: 22px; font-weight: 900; letter-spacing: .6px; line-height: 1.2; margin: 0 0 4px 0; font-family: 'Manrope', 'Segoe UI', Roboto, sans-serif; text-wrap: balance; }
.reg-banner-line { border-top: 2px solid rgba(255,255,255,0.25); width: 80px; margin: 6px auto 8px auto; }
.reg-banner-sub { color: #FBBF24 !important; font-size: 15px; font-weight: 800; margin: 0; letter-spacing: 1px; text-shadow: 0px 2px 4px rgba(0,0,0,0.2); }
@media (max-width: 640px) { .reg-banner { padding: 12px 12px 24px 12px; } .reg-banner-icon { font-size: 28px; } .reg-banner-title { font-size: 18px; } }

/* Tyutor girişi: rəsmi sənəd görünüşü */
.ex-paper { position: relative; background: #FFFFFF; color: #1E1B4B; border: 1px solid #C4B5FD; outline: 3px double #6D28D9; outline-offset: -9px; border-radius: 6px; padding: 30px 26px 20px 26px; margin-bottom: 18px; text-align: center; box-shadow: 0 12px 28px rgba(76,29,149,.20); font-family: 'Noto Serif', 'Playfair Display', 'DejaVu Serif', Georgia, serif; }
.ex-paper-org { font-size: 13.5px; letter-spacing: 2.2px; font-weight: 800; color: #4C1D95 !important; }
.ex-paper-fac { font-size: 11.5px; letter-spacing: 1px; font-weight: 600; color: #6D28D9 !important; margin-top: 3px; }
.ex-paper-seal { width: 60px; height: 60px; border-radius: 50%; border: 2px solid #6D28D9; background: #F5F3FF; box-shadow: inset 0 0 0 4px #EDE9FE; display: flex; align-items: center; justify-content: center; font-size: 28px; margin: 14px auto 8px auto; }
.ex-paper-title { font-size: 26px; font-weight: 800; letter-spacing: 3px; color: #3B0764 !important; margin: 4px 0 0 0; }
.ex-paper-kind { font-size: 12px; letter-spacing: 3px; font-weight: 700; color: #7C3AED !important; margin-top: 2px; }
.ex-paper-rule { width: 72%; height: 4px; border-top: 2px solid #6D28D9; border-bottom: 1px solid #6D28D9; margin: 14px auto 12px auto; }
.ex-paper-greet { font-size: 19px; font-weight: 700; color: #4C1D95 !important; }
.ex-paper-sub { font-size: 14px; font-style: italic; color: #6B21A8 !important; margin-top: 4px; }
.ex-paper-meta { display: flex; justify-content: space-between; gap: 8px; flex-wrap: wrap; font-family: 'Courier New', monospace; font-size: 11.5px; color: #6B7280 !important; border-top: 1px dashed #C4B5FD; margin-top: 16px; padding-top: 10px; }

.info-note { background-color: #FFFFFF; border-left: 5px solid #059669; padding: 14px 18px; border-radius: 0 10px 10px 0; margin-bottom: 14px; font-size: 14.5px; line-height: 1.55; color: var(--muted); }
.custom-divider { height: 2px; background: linear-gradient(to right, transparent, rgba(4,120,87,.35), transparent); margin: 22px 0; border-radius: 5px; }

.reg-info { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-bottom: 8px; }
.reg-info > div { border-radius: 14px; padding: 8px 12px; background: var(--card-bg); border: 1px solid var(--line); box-shadow: 0 8px 20px -14px rgba(6,78,59,.4); }
.reg-cd-title { font-weight: 800; color: var(--accent); margin: 4px 0 2px 0; }
@media (max-width: 560px) { .reg-info { grid-template-columns: 1fr; } }

/* Tələbə paneli başlığı (yaşıl) */
.topbar { border-radius: 20px; padding: 24px 28px; margin-bottom: 1.25rem; background: radial-gradient(circle at 92% 0%, rgba(255,255,255,.22), transparent 42%), linear-gradient(120deg, #064E3B 0%, #047857 58%, #16A34A 100%); box-shadow: 0 16px 36px -18px rgba(6,78,59,.8); }
.topbar, .topbar * { color: #FFFFFF !important; }
.topbar .eyebrow { font-size: .72rem; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; opacity: .85; }
.topbar h1 { font-size: 1.6rem; font-weight: 800; margin: .25rem 0 0; letter-spacing: -.01em; }
.topbar p { margin: .3rem 0 0; opacity: .92; font-size: .93rem; }

/* Kartlar */
.card { border-radius: 16px; padding: 16px 18px; margin-bottom: 12px; border: 1px solid var(--line); background: var(--card-bg); color: var(--ink); box-shadow: 0 6px 16px rgba(15,23,42,.05); }
.card.k-ok { border-left: 5px solid #16a34a; }
.card.k-wait { border-left: 5px solid #eab308; }
.card.k-bad { border-left: 5px solid #dc2626; }
.card-title { font-weight: 800; font-size: 1.02rem; color: var(--ink); }
.card-meta { font-size: .88rem; color: var(--muted); margin-top: 3px; }
.gtitle { font-size: 1.25rem; font-weight: 800; color: var(--ink); }
.gsub { font-size: .88rem; color: var(--muted); margin: 4px 0 10px; }
.lbl { font-size: .72rem; text-transform: uppercase; letter-spacing: .08em; font-weight: 800; color: var(--label); }
.val { font-size: 1.15rem; font-weight: 800; margin: 2px 0 8px; color: var(--ink); }
.head { display: flex; justify-content: space-between; gap: 12px; align-items: flex-start; flex-wrap: wrap; }
.pills { display: flex; gap: 6px; flex-wrap: wrap; justify-content: flex-end; }
.pills.left { justify-content: flex-start; margin-top: 8px; }
.section { font-size: .8rem; text-transform: uppercase; letter-spacing: .1em; font-weight: 800; color: var(--label); margin: 1rem 0 .6rem; }

/* Statistika */
.stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; margin-bottom: 1rem; }
.stat { border-radius: 16px; padding: 14px 16px; border: 1px solid var(--line); background: var(--card-bg); box-shadow: 0 4px 12px rgba(15,23,42,.05); text-align: center; }
.stat .v { font-size: 1.6rem; font-weight: 900; line-height: 1.1; color: var(--num); }
.stat .l { font-size: .82rem; font-weight: 700; color: var(--muted); margin-top: 4px; }

/* Statuslar */
.pill { display: inline-flex; align-items: center; gap: 6px; padding: 4px 11px; border-radius: 999px; font-size: .78rem; font-weight: 700; white-space: nowrap; }
.pill-wait { background: #fef08a; color: #713f12; }
.pill-ok { background: #bbf7d0; color: #14532d; }
.pill-bad { background: #fecaca; color: #7f1d1d; }
.pill-neutral { background: #F1F5F9; color: #1F2937; }
.pill-receipt { background: #ede9fe; color: #5b21b6; }
.pill-received { background: #e0e7ff; color: #3730a3; }
.pill-review { background: #fef3c7; color: #92400e; }
.pill-approved { background: #dcfce7; color: #166534; }
.pill-cancelled { background: #fee2e2; color: #991b1b; }
.pill-kind25 { background: #FDE68A; color: #78350F; }
.pill-kindabs { background: #E9D5FF; color: #6B21A8; }

.steps { display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; margin-top: 14px; }
.step { height: 6px; border-radius: 999px; background: #E5E7EB; }
.step.on { background: linear-gradient(90deg, #059669, #10B981); }
.step-labels { display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; font-size: .76rem; color: var(--muted); margin-top: 6px; }

.notice { border-radius: 14px; padding: 10px 14px; margin-bottom: 8px; border: 1px solid var(--line); }
.notice-open { background: var(--card-bg); color: var(--ink); }
.notice-closed { background: #fee2e2; border-color: #fecaca; color: #7f1d1d; }
.notice-empty { background: #fef9c3; border-color: #fde68a; color: #713f12; }
.cancel-reason { margin-top: 12px; padding: 10px 14px; border-radius: 12px; background: #FEF2F2; border: 1px solid #FECACA; border-left: 5px solid #DC2626; color: #7F1D1D; font-size: .92rem; line-height: 1.5; overflow-wrap: anywhere; }
.cancel-reason b { color: #991B1B; }
.cancel-reason-empty { background: #F9FAFB; border-color: #E5E7EB; border-left-color: #9CA3AF; color: #4B5563; }

/* Tyutor səhifəsi: tələbə və qrup kartları (referans ex-card üslubu) */
.ex-card { background: var(--card-bg); border: 1px solid var(--line); border-radius: 20px; padding: 16px 18px 12px 18px; margin-bottom: 10px; color: var(--ink); box-shadow: 0 8px 20px rgba(124,58,237,.08); }
.ex-card-top { display: flex; align-items: center; gap: 12px; margin-bottom: 10px; flex-wrap: wrap; }
.ex-avatar { width: 52px; height: 52px; flex-shrink: 0; border-radius: 50%; background: linear-gradient(135deg, #FBCFE8, #DDD6FE); display: flex; align-items: center; justify-content: center; font-size: 26px; }
.ex-name { font-size: 18px; font-weight: 800; color: var(--ink); line-height: 1.25; }
.ex-fin { font-size: 12.5px; font-weight: 700; color: var(--label); letter-spacing: 1px; }
.ex-chips { display: flex; flex-wrap: wrap; gap: 7px; margin-bottom: 8px; }
.ex-chip { background: var(--chip-bg); border: 1px solid var(--line); color: var(--ink); padding: 5px 11px; border-radius: 14px; font-size: 12.5px; font-weight: 600; }
.ex-group-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 12px 16px; border-radius: 16px; margin: 4px 0 10px 0; font-weight: 800; font-size: 16px; box-shadow: 0 6px 16px rgba(0,0,0,.12); }
.ex-group-head, .ex-group-head * { color: #FFFFFF !important; }
.ex-group-count { background: rgba(255,255,255,.28); padding: 3px 12px; border-radius: 20px; font-size: 13px; }

@media (max-width: 640px) {
  .block-container { padding: .75rem .75rem 2rem; }
  .topbar { padding: 18px; border-radius: 16px; }
  .topbar h1 { font-size: 1.3rem; }
  .ex-chip { font-size: 12px; }
  .stats { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
  .stat .v { font-size: 1.35rem; }
  .card, .ex-card, .info-note { padding: 14px; }
  .ex-avatar { width: 44px; height: 44px; font-size: 22px; }
  .ex-paper { padding: 22px 16px 16px 16px; }
  .ex-paper-title { font-size: 20px; letter-spacing: 2px; }
  .reg-banner-title { font-size: 18px; letter-spacing: .4px; }
  input, textarea { font-size: 16px !important; }
  .stButton > button, .stDownloadButton > button, div[data-testid="stFormSubmitButton"] button { min-height: 46px; font-size: 16px; }
  div[data-testid="stFormSubmitButton"] button { width: 100%; }
  .stTabs [data-baseweb="tab-list"] { overflow-x: auto; }
  .stTabs [data-baseweb="tab"] p { font-size: 14px; white-space: nowrap; }
  .ex-group-head { font-size: 15px; }
}
/* Ərizə önizləməsi (Word kağızı): telefonda kağız öz enində qalır, yanlara sürüşdürülür */
.doc-scroll { width: 100%; box-sizing: border-box; padding: 2px 2px 8px; overflow-x: auto; -webkit-overflow-scrolling: touch; }
@media (max-width: 640px) {
  .doc-page { min-width: 680px !important; padding-left: 36px !important; padding-right: 36px !important; }
}
</style>
"""

TUTOR_THEME_CSS = """
<style>
/* Tyutor səhifəsi: bənövşəyi-çəhrayı palitra, açıq fon */
:root {
  --ink: #3B0764;
  --muted: #6B21A8;
  --label: #A21CAF;
  --accent: #7C3AED;
  --num: #4C1D95;
  --card-bg: #FFFFFF;
  --line: rgba(168,85,247,.28);
  --chip-bg: #FDF2F8;
}
.stApp { background: radial-gradient(circle at 6% 0%, #FCE7F3 0%, transparent 36%), radial-gradient(circle at 98% 100%, #DDD6FE 0%, transparent 40%), linear-gradient(180deg, #FDF8FF 0%, #F5EEFF 100%) !important; }
[data-testid="stAppViewContainer"], [data-testid="stMain"], section.main { background: transparent !important; }
[data-testid="stHeader"] { background: transparent !important; }
button[kind="primary"], [data-testid="stBaseButton-primary"] { background: linear-gradient(135deg, #EC4899 0%, #A855F7 100%) !important; border: none !important; box-shadow: 0 6px 16px rgba(168,85,247,.25); }
button[kind="primary"]:hover, [data-testid="stBaseButton-primary"]:hover { background: linear-gradient(135deg, #DB2777 0%, #9333EA 100%) !important; }
.stDownloadButton > button, [data-testid="stDownloadButton"] button { background: linear-gradient(135deg, #EC4899 0%, #A855F7 100%) !important; border: none !important; border-radius: 10px !important; }
.stDownloadButton > button p, [data-testid="stDownloadButton"] button p { color: #FFFFFF !important; font-weight: 700 !important; }

/* Xoş gəlmisiniz hero-su */
@keyframes tyu-float { 0%, 100% { transform: translateY(0) rotate(-7deg); } 50% { transform: translateY(-10px) rotate(7deg); } }
@keyframes tyu-pop { 0% { transform: scale(.96); opacity: 0; } 100% { transform: scale(1); opacity: 1; } }
.tyu-hero { position: relative; overflow: hidden; border-radius: 26px; padding: 30px 22px 24px 22px; margin-bottom: 18px; text-align: center; background: radial-gradient(circle at 10% 16%, rgba(244,114,182,.30), transparent 42%), radial-gradient(circle at 90% 86%, rgba(167,139,250,.42), transparent 46%), linear-gradient(135deg, #FAF5FF 0%, #F3E8FF 45%, #FCE7F3 100%); border: 1px solid rgba(196,181,253,.85); box-shadow: 0 18px 42px rgba(124,58,237,.18); animation: tyu-pop .5s ease both; }
.tyu-fl { position: absolute; font-size: 26px; line-height: 1; pointer-events: none; animation: tyu-float 5.2s ease-in-out infinite; filter: drop-shadow(0 4px 6px rgba(124,58,237,.25)); }
.tyu-avatar { position: relative; z-index: 2; width: 84px; height: 84px; margin: 0 auto 10px auto; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 42px; background: linear-gradient(135deg, #FFFFFF, #F3E8FF); box-shadow: 0 0 0 4px rgba(255,255,255,.95), 0 0 0 8px rgba(167,139,250,.5), 0 12px 26px rgba(124,58,237,.25); }
.tyu-hi { position: relative; z-index: 2; font-size: 12px; letter-spacing: 3px; font-weight: 800; color: #A855F7 !important; }
.tyu-name { position: relative; z-index: 2; font-size: clamp(22px, 5.5vw, 32px); font-weight: 900; line-height: 1.2; margin: 4px 0 6px 0; color: #4C1D95 !important; }
.tyu-sub { position: relative; z-index: 2; color: #6B21A8 !important; font-size: 14.5px; font-weight: 600; }
.tyu-pill { position: relative; z-index: 2; display: inline-block; margin-top: 12px; padding: 6px 18px; border-radius: 22px; background: rgba(255,255,255,.9); border: 1px solid #DDD6FE; color: #6D28D9 !important; font-weight: 800; font-size: 13px; }
@media (max-width: 560px) { .tyu-fl { display: none; } }
</style>
"""


def inject_theme():
    st.markdown(CHROME_CSS, unsafe_allow_html=True)
    st.markdown("<style>" + _lang_css() + "</style>", unsafe_allow_html=True)
    st.markdown(APP_CSS, unsafe_allow_html=True)
    if st.session_state.get("role") == "tutor":
        st.markdown(TUTOR_THEME_CSS, unsafe_allow_html=True)
    else:
        st.markdown(
            "<style>\n" + _page_bg_css()
            + _layer_css(".reg-banner", "#FFFFFF", 0.13, 0.38, ("#022C22", 0.55, "rgba(2,44,34,.55)", 104, 74))
            + _layer_css(".ex-paper", "#6D28D9", 0.10, 0.30, ("#4C1D95", 0.22, "rgba(76,29,149,.22)", 100, 74))
            + "\n</style>",
            unsafe_allow_html=True,
        )


GROUP_GRADIENTS = [
    "linear-gradient(135deg, #EC4899 0%, #A855F7 100%)",
    "linear-gradient(135deg, #8B5CF6 0%, #6366F1 100%)",
    "linear-gradient(135deg, #F472B6 0%, #DB2777 100%)",
    "linear-gradient(135deg, #A78BFA 0%, #7C3AED 100%)",
]


def _set_state(key, value):
    st.session_state[key] = value


def choice_buttons(options, state_key):
    """Seçim düymələri (radio əvəzinə). Seçilmiş variant bənövşəyi rənglə görünür."""
    current = st.session_state.get(state_key)
    if current not in options:
        current = options[0]
    cols = st.columns(len(options))
    for i, (col, opt) in enumerate(zip(cols, options)):
        col.button(
            opt,
            key=f"{state_key}_btn_{i}",
            on_click=_set_state,
            args=(state_key, opt),
            type="primary" if opt == current else "secondary",
            use_container_width=True,
        )
    return current


def tyutor_hero(name):
    flowers = "".join(
        f'<span class="tyu-fl" style="{pos}">{em}</span>'
        for em, pos in [("🌸", "top:10px; left:14px;"), ("🌷", "top:16px; right:16px;"),
                        ("🌼", "bottom:12px; left:18px;"), ("🌺", "bottom:10px; right:16px;")]
    )
    st.markdown(
        '<div class="tyu-hero">' + flowers
        + '<div class="tyu-avatar">🌷</div>'
        + '<div class="tyu-hi">✿ XOŞ GƏLMİSİNİZ ✿</div>'
        + f'<div class="tyu-name">{esc(name)}</div>'
        + '<div class="tyu-sub">Qruplar üzrə tələbələr, müraciətlər və ödəniş qəbzləri</div>'
        + '<div class="tyu-pill">🌿 Tyutor paneli</div>'
        + '</div>',
        unsafe_allow_html=True,
    )

# ---------- Köməkçilər ----------

def esc(value):
    return "" if value is None else escape(str(value))


def fmt_dt(dt):
    return dt.strftime("%d.%m.%Y %H:%M") if dt else ""


def natural_key(text):
    """'128' kodu '1000'-dən əvvəl gəlsin deyə rəqəmləri ədəd kimi sıralayır."""
    return [int(p) if p.isdigit() else p.lower() for p in re.split(r"(\d+)", str(text))]


def status_kind(status):
    if status == STATUS_APPROVED:
        return "ok"
    if status == STATUS_CANCELLED:
        return "bad"
    return "wait"


def allowed_statuses(current):
    """Cari statusdan sonra seçilə bilən statuslar. Əvvəlki statuslar daxil deyil."""
    return STATUS_FLOW.get(current, STATUS_FLOW[STATUS_RECEIVED])


def app_kind(a):
    """Müraciətin növü. 'kind' xanası boşdursa (köhnə sətirlər) 25% sayılır."""
    v = str(a.get("kind") or "").strip().lower()
    return KIND_ABSENT if v.startswith("gəlm") else KIND_25


def kind_pill(kind):
    return f'<span class="pill {KIND_CLASS.get(kind, "pill-neutral")}">{esc(kind)}</span>'


def status_pill(status):
    """Tələbə tərəfi."""
    cls = STUDENT_STATUS_CLASS.get(status, "pill-received")
    return f'<span class="pill {cls}">{esc(status)}</span>'


def status_badge(status):
    """Tyutor tərəfi: yaşıl (təsdiq), sarı (gözləyir), qırmızı (ləğv)."""
    label = TUTOR_STATUS_LABEL.get(status, status) or "Status yoxdur"
    return f'<span class="pill pill-{status_kind(status)}">{esc(label)}</span>'


def counts_html(apps):
    """Sadə sayğac: '1 təsdiq', '1 gözləmə', '1 ləğv'."""
    counts = {"wait": 0, "ok": 0, "bad": 0}
    for a in apps:
        counts[status_kind(a["status"])] += 1
    parts = []
    if counts["ok"]:
        parts.append(f'<span class="pill pill-ok">{counts["ok"]} təsdiq</span>')
    if counts["wait"]:
        parts.append(f'<span class="pill pill-wait">{counts["wait"]} gözləmə</span>')
    if counts["bad"]:
        parts.append(f'<span class="pill pill-bad">{counts["bad"]} ləğv</span>')
    if not parts:
        return '<span class="pill pill-neutral">Müraciət yoxdur</span>'
    return "".join(parts)


def progress_html(status):
    if status == STATUS_CANCELLED:
        reached = 0
    elif status in PROGRESS_STEPS:
        reached = PROGRESS_STEPS.index(status) + 1
    else:
        reached = 1
    bars = "".join(
        f'<div class="step{" on" if i < reached else ""}"></div>' for i in range(3)
    )
    labels = "".join(f"<div>{t}</div>" for t in PROGRESS_LABELS)
    return f'<div class="steps">{bars}</div><div class="step-labels">{labels}</div>'


def topbar(eyebrow, title, subtitle=""):
    sub = f"<p>{esc(subtitle)}</p>" if subtitle else ""
    st.markdown(
        f'<div class="topbar"><div class="eyebrow">{esc(eyebrow)}</div>'
        f'<h1>{esc(title)}</h1>{sub}</div>',
        unsafe_allow_html=True,
    )


def stat_tiles(items):
    cells = "".join(
        f'<div class="stat"><div class="v">{esc(v)}</div><div class="l">{esc(label)}</div></div>'
        for v, label in items
    )
    st.markdown(f'<div class="stats">{cells}</div>', unsafe_allow_html=True)


def notice_html(title, text, kind="open"):
    return (
        f'<div class="notice notice-{kind}"><div class="card-title">{esc(title)}</div>'
        f'<div class="card-meta">{esc(text)}</div></div>'
    )


def to_number(text):
    """Mətni rəqəmə çevirir (vergül və nöqtə qəbul olunur). Yanlış, mənfi və ya sonsuz dəyər üçün None."""
    value_text = str(text or "").strip().replace(",", ".")
    if not value_text:
        return None
    try:
        value = float(value_text)
    except ValueError:
        return None
    if not math.isfinite(value) or value < 0:
        return None
    return value


def fmt_number(value):
    """Rəqəmi Azərbaycan yazılışında saxlayır: tam ədəd kimi, ya da vergüllə (72,5)."""
    if value is None:
        return ""
    if float(value).is_integer():
        return str(int(value))
    return str(round(float(value), 6)).replace(".", ",")


# ---------- İmtahan qeydi və Nəticə qaydaları ----------
# İmtahan balı xanasında (Sheet-də və Excel-də) ya rəqəm olur, ya da kod:
# "Gəlmədi", "i/q pozub" və ya hər ikisi ("Gəlmədi, i/q pozub").
# İmtahan qeydi və Nəticə həmin xanadan avtomatik hesablanır.
# Nəticə formatı: "cəm/hərf" (məsələn 51/E). Gəlmədi və ya i/q pozub, ya da 17-dən aşağı imtahan balı: "F".

NOTE_ABSENT = "Gəlmədi"              # imtahana gəlməyib
NOTE_VIOLATION = "i/q pozub"         # intizam (i/q) pozuntusu
NOTE_CUT = "Kəsildi"                 # imtahan balı 17-dən aşağıdır
NOTE_PARDON = "1 bal bağışlanma"     # giriş + imtahan = 50 və imtahan ≥ 17 (yalnız qeyd; nəticə dəyişmir)
NOTE_PASS = "Keçdi"                  # cəm 51 və yuxarı (E–A) və kəsilmə/kod yoxdur
NOTE_SEP = " · "
PASS_MIN_EXAM = 17
MAX_SCORE = 50                       # giriş və imtahan balı: 0–50 daxil olmaqla
GRADE_BANDS = [(91, "A"), (81, "B"), (71, "C"), (61, "D"), (51, "E")]
CODE_OPTIONS = [NOTE_ABSENT, NOTE_VIOLATION]
CODE_CHOICES = [""] + CODE_OPTIONS   # boş = heç biri; eyni anda yalnız biri seçilir


def exam_facts(cell):
    """İmtahan balı xanasından: (kodlar, rəqəm). Xanada kod varsa rəqəm sayılmır."""
    low = str(cell or "").strip().lower()
    flags = []
    if NOTE_ABSENT.lower() in low:
        flags.append(NOTE_ABSENT)
    if NOTE_VIOLATION.lower() in low:
        flags.append(NOTE_VIOLATION)
    if flags:
        return flags, None
    return [], to_number(cell)


def codes_from_cell(cell):
    """İmtahan xanasındakı kodlar (seçim qutusu üçün)."""
    return exam_facts(cell)[0]


def build_exam_cell(codes, exam_text):
    """Seçilən kodlardan və ya bal mətnindən İmtahan balı xanasına yazılacaq mətn. Qaytarır: (mətn, xəta)."""
    chosen = [c for c in CODE_OPTIONS if c in (codes or [])]
    if chosen:
        return ", ".join(chosen), None
    raw = str(exam_text or "").strip()
    if not raw:
        return "", None
    if exam_facts(raw)[0]:
        return "", "Gəlmədi və ya i/q pozub üçün yuxarıdakı seçimdən istifadə edin."
    number = to_number(raw)
    if number is None:
        return "", "İmtahan balını rəqəm kimi yazın (məsələn 72 və ya 72,5)."
    return fmt_number(number), None


def grade_for(total):
    for low, letter in GRADE_BANDS:
        if total >= low:
            return letter
    return "F"


def evaluate_exam(entry, exam, flags):
    """Nəticə və İmtahan qeydi. entry, exam: rəqəm və ya None. flags: exam_facts-dən kodlar.
    Gəlmədi və ya i/q pozub: giriş balı varsa 'giriş/F', yoxdursa 'F'. Kəsildi: 'F'.
    Cəm bonusla dəyişmir: cəm 50 olduqda nəticə 50/F qalır, bağışlanma yalnız qeydə yazılır.
    Keçdi yalnız cəm 51 və yuxarı olduqda (E–A), kod və kəsilmə yoxdursa."""
    cut = exam is not None and exam < PASS_MIN_EXAM
    total = round(entry + exam, 6) if (entry is not None and exam is not None) else None
    pardon = (not flags and not cut and total == 50)
    passed = (not flags and not cut and total is not None and total >= 51)
    auto = ([NOTE_CUT] if cut else []) + ([NOTE_PARDON] if pardon else []) + ([NOTE_PASS] if passed else [])
    note = NOTE_SEP.join(list(flags) + auto)

    if flags:
        result = (fmt_number(entry) + "/F") if entry is not None else "F"
    elif cut:
        result = "F"
    elif total is not None:
        result = f"{fmt_number(total)}/{grade_for(total)}"
    else:
        result = ""
    return result, note


def safe_filename(text):
    return re.sub(r'[\\/:*?"<>|]+', "", text).strip()


def season_key(text):
    """'payız-1', 'Payiz', 'yaz-2' kimi yazılışları eyni qrupa salır."""
    t = (text or "").strip().lower()
    if t.startswith("pay"):
        return "payiz"
    if t.startswith("yaz"):
        return "yaz"
    return ""


def season_label(value):
    key = season_key(value)
    for s in SEASONS:
        if key and season_key(s) == key:
            return s
    return SEASON_NONE


def norm_group(value):
    return str(value or "").strip().lower()


def find_tutor(name):
    for t in db.list_tutors():
        if t["name"] == name:
            return t
    return None


def check_tutor_login(password):
    password = (password or "").strip()
    if not password:
        return None
    for tutor in db.list_tutors():
        if hmac.compare_digest(password.encode(), tutor["password"].encode()):
            return tutor["name"]
    return None


# ---------- Şifrə yoxlanışı (yalnız yoxlama; təyin etmə referans portalda olur) ----------

def verify_password(password, stored):
    """PBKDF2-SHA256 hash yoxlanışı. Hər iki yazılış qəbul olunur:
    - hex:    pbkdf2_sha256$iter$salt_hex$digest_hex
    - base64: pbkdf2_sha256$iter$salt_b64$digest_b64  (BDU arayış portalının yazılışı)"""
    try:
        algo, iterations, salt_part, digest_part = str(stored).strip().split("$")
        if algo != "pbkdf2_sha256":
            return False
        try:
            salt, expected = bytes.fromhex(salt_part), bytes.fromhex(digest_part)
        except ValueError:
            salt, expected = base64.b64decode(salt_part), base64.b64decode(digest_part)
        digest = hashlib.pbkdf2_hmac("sha256", str(password).encode("utf-8"), salt, int(iterations))
        return hmac.compare_digest(digest, expected)
    except (ValueError, TypeError):
        return False


def password_state(stored):
    """'empty' — şifrə təyin olunmayıb (qeydiyyat lazımdır), 'hash' — PBKDF2 hash, 'plain' — düz mətn."""
    s = str(stored or "").strip()
    if not s:
        return "empty"
    return "hash" if s.startswith(PW_HASH_PREFIX) else "plain"


def check_student_password(stored, password):
    pw = str(password or "").strip()
    state = password_state(stored)
    if state == "hash":
        return verify_password(pw, stored)
    if state == "plain":   # ümumi bazada düz mətn yazılıbsa, referans portalla eyni davranış
        return hmac.compare_digest(pw.encode("utf-8"), str(stored).strip().encode("utf-8"))
    return False


def payment_key(a):
    """Eyni ödənişə aid sətirləri tapır.
    Əsas açar qəbz linkidir. Qəbz yoxdursa, eyni tarix-saniyəyə düşən sətirlər birləşdirilir."""
    if a["receipt"]:
        return ("link", a["receipt"])
    if a["date"]:
        # Eyni saniyədə yaradılsa belə, 25% və Gəlmədi ayrı ödəniş kartında qalır
        return ("date", a["date"], app_kind(a))
    return ("row", a["row"])


def group_payments(apps):
    """Müraciətləri ödənişlər üzrə qruplaşdırır. Ən yeni ödəniş əvvəldə olur."""
    buckets = {}
    for a in apps:
        buckets.setdefault(payment_key(a), []).append(a)

    groups = []
    for items in buckets.values():
        items.sort(key=lambda x: x["row"])
        groups.append(items)
    groups.sort(key=lambda g: max(x["row"] for x in g), reverse=True)
    return groups


# ---------- Giriş ekranı ----------

COUNTDOWN_TEMPLATE = """
<style>
body { margin: 0; font-family: 'Manrope', 'Segoe UI', Roboto, sans-serif; background: transparent; }
.cd-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; }
.cd { border-radius: 14px; padding: 12px 6px; text-align: center; border: 1px solid rgba(4,120,87,.22); background: #FFFFFF; color: #064E3B; box-shadow: 0 8px 20px -14px rgba(6,78,59,.5); }
.cd-v { font-size: 1.8rem; font-weight: 800; line-height: 1; font-variant-numeric: tabular-nums; }
.cd-l { font-size: .76rem; opacity: .75; margin-top: 6px; }
.done { text-align: center; font-weight: 700; color: #064E3B; padding: 14px; }
</style>
<div id="cd" class="cd-grid"></div>
<script>
(function () {
  var target = new Date("__TARGET__").getTime();
  var box = document.getElementById("cd");
  function pad(n) { return (n < 10 ? "0" : "") + n; }
  function tick() {
    var diff = target - Date.now();
    if (diff <= 0) {
      box.innerHTML = '<div class="done">Müraciət qəbulu dayandırılmışdır</div>';
      try { window.parent.location.reload(); } catch (e) {}
      return false;
    }
    var s = Math.floor(diff / 1000);
    var d = Math.floor(s / 86400); s %= 86400;
    var h = Math.floor(s / 3600); s %= 3600;
    var m = Math.floor(s / 60); s %= 60;
    var parts = [[d, "gün"], [h, "saat"], [m, "dəqiqə"], [s, "saniyə"]];
    box.innerHTML = parts.map(function (p) {
      return '<div class="cd"><div class="cd-v">' + pad(p[0]) + '</div><div class="cd-l">' + p[1] + '</div></div>';
    }).join("");
    return true;
  }
  if (tick()) {
    var timer = setInterval(function () { if (!tick()) clearInterval(timer); }, 1000);
  }
})();
</script>
"""


def portal_status(tutors):
    """Bütün tutorlara görə müraciət pəncərəsi: ən gec bitmə tarixi və açıq semestrlər."""
    now = datetime.now(BAKU)
    deadlines = [t["deadline"] for t in tutors if t.get("deadline")]
    until = max(deadlines) if deadlines else None
    seasons = []
    for t in tutors:
        label = season_label(t.get("season"))
        if label != SEASON_NONE and label not in seasons:
            seasons.append(label)
    return {"until": until, "is_open": bool(until and now < until), "seasons": seasons}


def portal_info_html(status):
    semester = " · ".join(status["seasons"]) or SEASON_NONE
    until = fmt_dt(status["until"]) or "—"
    return (
        '<div class="reg-info">'
        f'<div><div class="lbl">Açıq semestr</div><div class="val">{esc(semester)}</div></div>'
        f'<div><div class="lbl">Son tarix</div><div class="val">{esc(until)}</div></div>'
        '</div>'
    )


def banner_html():
    return (
        '<div class="reg-banner">'
        '<div class="reg-banner-icon">🎓</div>'
        '<div class="reg-banner-title">25% İMTAHANINA QEYDİYYAT</div>'
        '<div class="reg-banner-line"></div>'
        '<div class="reg-banner-sub">Müraciət portalı</div>'
        '</div>'
    )


def ex_paper_header(greet, sub, role_label):
    """Tyutor girişinin rəsmi sənəd başlığı (referans portalın üslubu). Mətn yalnız başlıq və salamlamadır."""
    now = datetime.now(BAKU)
    doc_no = f"QR-{now:%Y%m%d}"
    st.markdown(
        '<div class="ex-paper">'
        '<div class="ex-paper-org">25% İMTAHANINA QEYDİYYAT</div>'
        '<div class="ex-paper-fac">MÜRACİƏT PORTALI</div>'
        '<div class="ex-paper-seal">🎓</div>'
        '<div class="ex-paper-title">SİSTEMƏ GİRİŞ</div>'
        '<div class="ex-paper-kind">TYUTOR</div>'
        '<div class="ex-paper-rule"></div>'
        f'<div class="ex-paper-greet">{esc(greet)}</div>'
        f'<div class="ex-paper-sub">{esc(sub)}</div>'
        '<div class="ex-paper-meta">'
        f'<span>Sənəd № {doc_no}</span><span>{esc(role_label)}</span><span>Tarix: {now:%d.%m.%Y}</span>'
        '</div></div>',
        unsafe_allow_html=True,
    )


PW_SHOW_TXT = "👁️ Şifrəni göstər"
_PW_INPUT_KEYS = ("login_pw_in", "tutor_pw_in")
_PW_LABELS = ("Şifrə", "Tyutor kodu")


def _pw_selector():
    parts = [f".st-key-{k} input" for k in _PW_INPUT_KEYS] + [f'input[aria-label="{l}"]' for l in _PW_LABELS]
    return ", ".join(parts)


def render_pw_reveal(chk_key):
    """Parol sahəsinin üstündə 'Şifrəni göstər' seçimi. Mobil klaviaturanın ilk hərfi böyütməsi söndürülür."""
    show = st.checkbox(PW_SHOW_TXT, value=True, key=chk_key)
    sel = _pw_selector()
    css = "<style>" + sel + " { text-transform: none !important; letter-spacing: .3px; }"
    if not show:
        css += " " + sel + " { -webkit-text-security: disc; text-security: disc; }"
    css += "</style>"
    st.markdown(css, unsafe_allow_html=True)
    js = """<script>
    (function() {
        try {
            const doc = window.parent.document;
            const SEL = %s;
            function fix() {
                doc.querySelectorAll(SEL).forEach(function(el) {
                    el.setAttribute("autocapitalize", "none");
                    el.setAttribute("autocorrect", "off");
                    el.setAttribute("autocomplete", "off");
                    el.setAttribute("spellcheck", "false");
                });
            }
            fix();
            new MutationObserver(fix).observe(doc.body, { childList: true, subtree: true });
        } catch (e) {}
    })();
    </script>""" % json.dumps(_pw_selector())
    components.html(js, height=0, width=0)
    return show


def handle_student_login(fin_raw, pw_raw):
    fin = str(fin_raw or "").strip().upper()
    pw = str(pw_raw or "").strip()
    st.session_state["login_msg"] = None

    if not fin:
        st.session_state["login_msg"] = ("empty", "")
        return
    student = db.get_student(fin)
    if student is None:
        st.session_state["login_msg"] = ("wrong", "")
        return

    stored = db.get_password_hash(fin)
    if password_state(stored) == "empty":
        # Şifrə hələ təyin olunmayıb: bu tətbiq şifrə təyin etmir, qeydiyyat keçidinə yönləndirir
        st.session_state["login_msg"] = ("register", fin)
        return

    if check_student_password(stored, pw):
        st.session_state.update(role="student", fin=fin, login_msg=None)
        st.rerun()
    st.session_state["login_msg"] = ("wrong", "")


def register_card():
    st.markdown(
        '<div class="notice notice-open">'
        '<div class="card-title">🔐 Siz ilk öncə qeydiyyatdan keçməlisiniz</div>'
        '<div class="card-meta">Bu FİN kodu üçün şifrə hələ təyin olunmayıb. Aşağıdakı keçid vasitəsilə '
        'qeydiyyat səhifəsinə keçin və şifrənizi təyin edin.</div></div>',
        unsafe_allow_html=True,
    )
    st.link_button("🔗 Qeydiyyat səhifəsinə keç", REGISTER_URL, use_container_width=True)
    st.caption("Şifrənizi təyin etdikdən sonra bu səhifəyə qayıdın və yeni şifrənizlə daxil olun.")


def show_login_message():
    msg = st.session_state.get("login_msg")
    if not msg:
        return
    kind, _ = msg
    if kind == "empty":
        st.warning("⚠️ Zəhmət olmasa, FİN kodunuzu daxil edin.")
    elif kind == "wrong":
        st.error("❌ FİN kod və ya şifrə yanlışdır.")
        st.markdown(f'<div class="info-note">{STUDENT_INTRO}</div>', unsafe_allow_html=True)
    elif kind == "register":
        register_card()


def countdown_source(until):
    return tr(COUNTDOWN_TEMPLATE.replace("__TARGET__", until.replace(microsecond=0).isoformat()), deep=True)


def student_login_panel():
    status = portal_status(db.list_tutors())
    st.markdown(portal_info_html(status), unsafe_allow_html=True)

    if status["is_open"]:
        st.markdown('<div class="reg-cd-title">Müraciət bitməsinə qalan vaxt</div>', unsafe_allow_html=True)
        components.html(countdown_source(status["until"]), height=112)
    else:
        # Müraciət tarixi bitibsə tələbə yenə daxil ola bilər (statusa və sənədlərə baxmaq üçün); yalnız yeni müraciət bağlıdır
        if status["until"] is None:
            title, text = "Müraciət tarixi təyin edilməyib", "Tyutorunuz hələ müraciət bitmə tarixi qoymayıb."
        else:
            title, text = "Müraciət qəbulu dayandırılmışdır", f"Bitmə tarixi: {fmt_dt(status['until'])}"
        st.markdown(notice_html(title, text, "closed"), unsafe_allow_html=True)

    render_pw_reveal("student_pw_show")
    with st.form("student_login_form"):
        fin_in = st.text_input("FİN kodu", key="login_fin_in", placeholder="FİN kodunuzu yazın")
        pw_in = st.text_input("Şifrə", key="login_pw_in", placeholder="Şifrənizi yazın")
        go = st.form_submit_button("🔓 Daxil ol", type="primary", use_container_width=True)
    if go:
        handle_student_login(fin_in, pw_in)
    show_login_message()


def tutor_login_panel():
    ex_paper_header("Tyutor girişi", "Tyutor kodunuzu daxil edin", "Giriş səhifəsi")
    render_pw_reveal("tutor_pw_show")
    with st.form("tutor_login_form"):
        code = st.text_input("Tyutor kodu", key="tutor_pw_in", placeholder="Tyutor kodunuzu daxil edin")
        ok = st.form_submit_button("🔐 Daxil ol", type="primary", use_container_width=True)
    if ok:
        name = check_tutor_login(code)
        if name:
            st.session_state.update(role="tutor", tutor_name=name)
            st.rerun()
        st.error("❌ Tyutor kodu yanlışdır!")


def login_page():
    # Tyutor girişi sol yuxarıda açılan pəncərədədir: defolt olaraq bağlıdır, klik edəndə açılır
    left, _, lang_a, lang_b, lang_c = st.columns([2.2, 2.6, 0.7, 0.7, 0.7])
    with left:
        with st.popover("🔐 Tyutor girişi", use_container_width=True):
            tutor_login_panel()
    lang_switch((lang_a, lang_b, lang_c))

    st.markdown(banner_html(), unsafe_allow_html=True)
    _, mid, _ = st.columns([1, 1.6, 1])
    with mid:
        student_login_panel()


# ---------- Tələbə ----------

def application_closed_reason(tutor):
    """Tələbənin tyutoruna görə müraciət bağlıdırsa səbəb mətni, açıqdırsa boş mətn."""
    deadline = tutor["deadline"] if tutor else None
    season = tutor["season"] if tutor else ""
    if deadline is None:
        return "Tyutor hələ müraciət tarixi təyin etməyib. Müraciət hazırda mümkün deyil."
    if datetime.now(BAKU) >= deadline:
        return "Müraciət tarixi bitmişdir."
    if season_key(season) == "":
        return "Tyutorunuz hələ açıq semestr seçməyib. Müraciət hazırda mümkün deyil."
    return ""


def student_closed_notice(tutor):
    """Daxil olmuş tələbə üçün müraciət bağlıdırsa yuxarıda göstəriləcək bildiriş (açıqdırsa boş mətn)."""
    reason = application_closed_reason(tutor)
    if not reason:
        return ""
    deadline = tutor["deadline"] if tutor else None
    if deadline is not None and datetime.now(BAKU) >= deadline:
        return "Müraciət qəbulu bitib, yeni müraciət etmək mümkün deyil. Əvvəlki müraciətlərinizin statusuna və sənədlərinə baxa bilərsiniz."
    return reason


def apply_form(student, tutor):
    closed = application_closed_reason(tutor)
    if closed:
        # Müraciət bağlıdırsa yeni müraciət yoxdur; imzalanmamış qaralama da qəbul olunmur
        st.session_state.pop("draft", None)
        st.info(closed)
        return
    if st.session_state.get("draft"):
        draft_panel(student)
        return

    application_form(student, tutor["season"], "apply_form", tutor["deadline"], True, False)


def student_app_card(a):
    return (
        '<div class="card"><div class="head"><div>'
        f'<div class="card-title">{esc(a["subject"])}</div>'
        f'<div class="card-meta">{esc(a["semester"])} · {esc(a["credits"])} kredit · {esc(a["date"])}</div>'
        f'</div><div class="pills">{kind_pill(app_kind(a))}{status_pill(a["status"])}</div></div>'
        f'{progress_html(a["status"])}{cancel_reason_html(a)}</div>'
    )


@st.fragment(run_every=LIVE_REFRESH_SECONDS)
def my_applications(fin):
    """Tyutor statusu dəyişəndə bu hissə avtomatik yenilənir — səhifəni refresh etmək lazım deyil."""
    apps = db.list_applications(fin=fin)
    active = [a for a in apps if a["status"] != STATUS_CANCELLED]
    active_25 = [a for a in active if app_kind(a) == KIND_25]
    stat_tiles([
        (len(active), "Aktiv müraciət"),
        (max(MAX_SUBJECTS - len(active_25), 0), "Qalan müraciət hüququ"),
        (sum(1 for a in apps if a["status"] == STATUS_APPROVED), "Təsdiqlənmiş"),
    ])
    if not apps:
        st.info("Hələ müraciətiniz yoxdur.")
        return
    for a in reversed(apps):
        st.markdown(student_app_card(a), unsafe_allow_html=True)


STUDENT_NAV_NEW = "Yeni müraciət"
STUDENT_NAV_MINE = "Müraciətlərim"
CELEBRATION_HTML = """
<div id="w" style="position:relative;height:220px;font-family:Arial,Helvetica,sans-serif;background:transparent">
<canvas id="c" style="position:absolute;left:0;top:0;width:100%;height:100%"></canvas>
<div style="position:absolute;left:0;right:0;top:40%;text-align:center;pointer-events:none">
<span style="display:inline-block;font-size:24px;font-weight:700;color:#166534;background:#ffffff;padding:10px 22px;border-radius:12px;box-shadow:0 2px 8px rgba(0,0,0,.15)">🎉 Müraciətiniz qəbul edildi!</span>
</div>
</div>
<script>
const c = document.getElementById("c"), x = c.getContext("2d"), P = [];
const colors = ["#f59e0b", "#10b981", "#3b82f6", "#ef4444", "#8b5cf6", "#ec4899"];
function fit() { c.width = c.clientWidth; c.height = c.clientHeight; }
fit(); window.addEventListener("resize", fit);
function burst() {
  const cx = Math.random() * c.width, cy = Math.random() * c.height * 0.6 + 20;
  const col = colors[Math.floor(Math.random() * colors.length)];
  for (let i = 0; i < 40; i++) {
    const a = Math.random() * Math.PI * 2, s = Math.random() * 3 + 1;
    P.push({x: cx, y: cy, vx: Math.cos(a) * s, vy: Math.sin(a) * s, life: 60, col: col});
  }
}
let n = 0; const timer = setInterval(() => { if (n++ < 8) burst(); else clearInterval(timer); }, 300);
(function loop() {
  x.clearRect(0, 0, c.width, c.height);
  for (let i = P.length - 1; i >= 0; i--) {
    const p = P[i]; p.x += p.vx; p.y += p.vy; p.vy += 0.04; p.life--;
    x.globalAlpha = Math.max(p.life / 60, 0); x.fillStyle = p.col;
    x.beginPath(); x.arc(p.x, p.y, 2.5, 0, Math.PI * 2); x.fill();
    if (p.life <= 0) P.splice(i, 1);
  }
  x.globalAlpha = 1; requestAnimationFrame(loop);
})();
</script>
"""


def student_page(fin):
    student = db.get_student(fin)
    if student is None:
        st.error("Tələbə məlumatı tapılmadı.")
        return

    tutor = find_tutor(student["tutor"])

    topbar(
        "Tələbə paneli",
        f"Salam, {student['name']}",
        f"{student['specialty']} · Kurs: {student['course']} · Qrup: {student['group']}",
    )

    if st.session_state.pop("celebrate", False):
        # Göndərişdən sonra qısa təbrik (3 saniyə), sonra avtomatik "Müraciətlərim" açılır
        components.html(tr(CELEBRATION_HTML, deep=True), height=230)
        time.sleep(3)
        st.session_state["student_nav"] = STUDENT_NAV_MINE
        st.rerun()

    flash = st.session_state.pop("flash", None)
    if flash:
        st.success(flash)

    closed_notice = student_closed_notice(tutor)
    if closed_notice:
        st.info(closed_notice)
    if "student_nav" not in st.session_state and closed_notice:
        st.session_state["student_nav"] = STUDENT_NAV_MINE   # müraciət bağlıdırsa tələbə birbaşa "Müraciətlərim"-ə düşür
    nav = st.radio(
        "Bölmə", [STUDENT_NAV_NEW, STUDENT_NAV_MINE], horizontal=True,
        key="student_nav", label_visibility="collapsed",
    )
    if nav == STUDENT_NAV_NEW:
        apply_form(student, tutor)
    else:
        my_applications(fin)
        student_documents(fin)


# ---------- Müraciət formu (tələbə və tutor üçün ortaq) ----------

def course_number(value):
    """Kurs: '2', '2-ci', '2-ci kurs' → 2. Rəqəm yoxdursa None."""
    found = re.search(r"\d+", str(value or ""))
    return int(found.group()) if found else None


def semester_number(value):
    """Semestr: 'Payız-3', 'payiz 3' → 3. Rəqəm yoxdursa None."""
    found = re.search(r"\d+", str(value or ""))
    return int(found.group()) if found else None


def semester_limit(season, course):
    """Tələbənin kursuna görə ən yüksək semestr nömrəsi (cari kursa qədər hamısı).
    Kurs k: Payız → 2k-1 (Payız-1, Payız-3, …), Yaz → 2k (Yaz-2, Yaz-4, …).
    Məsələn 2-ci kurs Payız seçəndə Payız-1 və Payız-3; Yaz seçəndə Yaz-2 və Yaz-4 görünür."""
    k = course_number(course)
    key = season_key(season)
    if k is None or not key:
        return None
    return 2 * k - 1 if key == "payiz" else 2 * k


def subject_options(student, season, active):
    """Açıq semestrin, tələbənin kursuna uyğun semestrlərin və hələ götürülməmiş fənlərin siyahısı."""
    taken = {(a["subject"], a["semester"]) for a in active}
    limit = semester_limit(season, student.get("course"))
    by_key = {}
    for s in db.list_subjects(student["specialty_code"]):
        if season_key(s["semester"]) != season_key(season):
            continue
        number = semester_number(s["semester"])
        # Kurs və ya semestr nömrəsi oxunmursa fənn göstərilmir: səhv xana tələbəyə yanlış fənn vermir
        if limit is None or number is None or number > limit:
            continue
        if (s["subject"], s["semester"]) in taken:
            continue
        by_key[f"{s['subject']}||{s['semester']}"] = s
    return by_key


def application_form(student, season, form_key, deadline, enforce_deadline, by_tutor):
    apps = db.list_applications(fin=student["fin"])
    active = [a for a in apps if a["status"] != STATUS_CANCELLED]
    remaining_25 = MAX_SUBJECTS - sum(1 for a in active if app_kind(a) == KIND_25)

    # Tyutor tələbə adından həm 25%, həm də Gəlmədi növ müraciət yarada bilər. Tələbə yalnız 25% edir.
    if by_tutor:
        kind = choice_buttons(KIND_OPTIONS, f"{form_key}_kind")
        st.caption("Gəlmədi — fənn sayına limit yoxdur. Fənlər açıq semestrə aiddir.")
    else:
        kind = KIND_25
    limited = kind == KIND_25

    if limited and remaining_25 <= 0:
        st.info(
            f"Aktiv 25% müraciətlərinin limiti ({MAX_SUBJECTS} fən) dolub. "
            "Yeni müraciət üçün mövcud müraciətlərdən biri ləğv edilməlidir."
        )
        return

    by_key = subject_options(student, season, active)
    if not by_key:
        st.info(f"Bu ixtisas üçün {season_label(season)} semestrində müraciət edilə biləcək fənn yoxdur.")
        return

    keys = list(by_key)

    def label(k):
        s = by_key[k]
        return f"{s['subject']} · {s['semester']} · {s['credits']} kredit"

    if by_tutor:
        tail = '<span class="pill pill-neutral">Tyutor tərəfindən · tarix məhdudiyyəti yoxdur</span>'
        upload_label = "Ödənişin qəbzi (mütləq)"
        upload_help = "Tyutor 25% müraciətinə ödənişin qəbzini mütləq əlavə edir."
    else:
        tail = '<span class="pill pill-ok">Müraciət açıqdır</span>'   # tələbəyə vaxt göstərilmir
        upload_label = "Ödənişin qəbzi (PDF, JPG və ya PNG)"
        upload_help = "Seçdiyiniz bütün fənnlər üçün bir qəbz yükləyin."

    if by_tutor and kind == KIND_ABSENT:
        upload_label = "Müvafiq sənəd (mütləq)"
        upload_help = "Gəlmədi müraciətinə müvafiq sənədi (ərizə, arayış və s.) mütləq əlavə edin."

    quota = (f'<span class="pill pill-received">Qalan hüquq: {remaining_25} fən</span>' if limited
             else '<span class="pill pill-kindabs">Limit yoxdur</span>')
    st.markdown(
        f'<span class="pill pill-receipt">Açıq semestr: {esc(season_label(season))}</span> '
        f'{quota} {tail}',
        unsafe_allow_html=True,
    )
    if limited:
        st.info(
            f"**25% müraciəti:** kreditin cəmindən asılı olmayaraq ən çox **{MAX_SUBJECTS} fən** seçilə bilər. "
            f"Qalan hüquq: **{remaining_25} fən**. Ən azı 1 fənn seçilməlidir; ikinci fənn istəyə bağlıdır."
        )
    else:
        st.caption("Gəlmədi növündə fənnlərin sayına limit yoxdur. Neçə fənn olduğunu seçin; hər fənn ayrı siyahıdan seçilir.")
        count = int(st.number_input(
            "Neçə fənn üçün Gəlmədi?",
            min_value=1, max_value=len(keys), value=min(2, len(keys)), step=1,
            key=f"{form_key}_count",
        ))

    st.caption("Artıq müraciət etdiyiniz fənlər siyahıda göstərilmir. Eyni fənn həm 25%, həm də Gəlmədi üçün seçilə bilməz.")

    with st.form(form_key):
        if limited:
            first = st.selectbox(
                "1-ci fənn (məcburi)",
                options=keys,
                index=None,
                format_func=label,
                placeholder="Fənn seçin",
                key=f"{form_key}_first",
            )
            second = None
            if remaining_25 >= 2:
                second = st.selectbox(
                    "2-ci fənn (istəyə bağlı)",
                    options=keys,
                    index=None,
                    format_func=label,
                    placeholder="Yalnız bir fənn istəyirsinizsə boş buraxın",
                    key=f"{form_key}_second",
                )
            chosen_keys = [k for k in (first, second) if k is not None]
        else:
            picks = [
                st.selectbox(
                    f"{i + 1}-ci fənn ({'məcburi' if i == 0 else 'istəyə bağlı'})",
                    options=keys,
                    index=None,
                    format_func=label,
                    placeholder="Fənn seçin" if i == 0 else "Bu fənni seçmək istəmirsinizsə boş buraxın",
                    key=f"{form_key}_pick_{i}",
                )
                for i in range(count)
            ]
            chosen_keys = [k for k in picks if k is not None]
        receipt = st.file_uploader(
            upload_label,
            type=["pdf", "jpg", "jpeg", "png"],
            help=upload_help,
            key=f"{form_key}_receipt",
        )
        submitted = st.form_submit_button("Müraciət et", type="primary")

    if not submitted:
        return

    now = datetime.now(BAKU)

    problems = []
    if enforce_deadline and deadline and now >= deadline:
        problems.append("Müraciət tarixi bitmişdir.")
    if not chosen_keys:
        problems.append("1-ci fənni seçin." if limited else "Ən azı bir fənn seçin.")
    if len(chosen_keys) != len(set(chosen_keys)):
        problems.append("Eyni fənni iki dəfə seçmək olmaz.")
    fresh = [x for x in db.list_applications(fin=student["fin"]) if x["status"] != STATUS_CANCELLED]
    fresh_taken = {(x["subject"], x["semester"]) for x in fresh}
    fresh_remaining_25 = max(MAX_SUBJECTS - sum(1 for x in fresh if app_kind(x) == KIND_25), 0)
    if any((by_key[k]["subject"], by_key[k]["semester"]) in fresh_taken for k in chosen_keys):
        problems.append("Seçdiyiniz fənlərdən biri üçün artıq müraciət var (25% və ya Gəlmədi). Eyni fənn yenidən seçilə bilməz.")
    if limited and fresh_remaining_25 <= 0:
        problems.append("Aktiv 25% müraciətlərinin limiti dolub. Yeni müraciət üçün mövcud müraciətlərdən biri ləğv edilməlidir.")
    elif limited and len(chosen_keys) > fresh_remaining_25:
        problems.append(f"25% müraciətində ən çox {fresh_remaining_25} fənn seçə bilərsiniz (kreditin cəmindən asılı deyil).")
    if receipt is None:
        # Tyutor əlavə edəndə fayl mütləqdir: Gəlmədi üçün müvafiq sənəd, 25% üçün ödənişin qəbzi
        if by_tutor:
            problems.append("Müvafiq sənədi yükləyin." if kind == KIND_ABSENT else "Ödənişin qəbzini yükləyin.")
        else:
            problems.append("Qəbzi yükləyin.")
    if receipt is not None and receipt.size > MAX_RECEIPT_MB * 1024 * 1024:
        problems.append(f"Fayl {MAX_RECEIPT_MB} MB-dan böyük ola bilməz.")

    if problems:
        for p in problems:
            st.error(p)
        return

    chosen = [by_key[k] for k in chosen_keys]

    file_name = None
    if receipt is not None:
        ext = Path(receipt.name).suffix.lower()
        file_name = f"{safe_filename(student['name'])}_{now:%Y-%m-%d_%H-%M-%S}{ext}"
    date_text = now.strftime("%d.%m.%Y %H:%M:%S")

    # Hər seçilmiş fənn üçün ayrı sətir, eyni tələbə məlumatı və eyni qəbz linki
    records = [
        {
            "date": date_text,
            "fin": student["fin"],
            "name": student["name"],
            "specialty": student["specialty"],
            "course": student["course"],
            "group": student["group"],
            "division": student["language"],
            "payment_form": student["payment_form"],
            "kind": kind,
            "subject": s["subject"],
            "semester": s["semester"],
            "credits": s["credits"],
            "exam_date": "",
            "entry_score": "",
            "exam_score": "",
            "result": "",
            "status": STATUS_APPROVED if kind == KIND_ABSENT else STATUS_RECEIVED,
            "added_by": ADDED_BY_TUTOR if by_tutor else ADDED_BY_STUDENT,
        }
        for s in chosen
    ]

    if not by_tutor:
        # Tələbə müraciəti imzalanana qədər qəbul olunmur: əvvəl ilkin qaralama göstərilir
        try:
            draft_doc = build_application_docx(records, pending=True)
        except Exception as e:
            st.error("Ərizə qaralaması yaradılmadı. Səbəb:")
            st.code(f"{type(e).__name__}: {str(e)[:800]}")
            return
        st.session_state["draft"] = {
            "id": now.strftime("%H%M%S%f"),
            "records": records,
            "doc": draft_doc,
            "receipt": receipt.getvalue() if receipt is not None else None,
            "receipt_name": file_name,
            "signing": False,
            "done": "",
        }
        st.rerun()
        return

    try:
        doc_bytes = build_application_docx(records)
    except Exception as e:
        st.error("Elektron ərizə yaradılmadı, müraciət saxlanılmadı. Səbəb:")
        st.code(f"{type(e).__name__}: {str(e)[:800]}")
        return

    # Ərizə və qəbz eyni anda yüklənir (bir-birinin ardınca yox) — göndərmə vaxtı qısalır
    doc_name = application_file_name(records)
    receipt_bytes = receipt.getvalue() if receipt is not None else None
    receipt_link = ""
    with st.spinner("Müraciət göndərilir, bir az gözləyin..."):
        with ThreadPoolExecutor(max_workers=2) as pool:
            doc_job = pool.submit(db.upload_application_doc, doc_bytes, doc_name)
            receipt_job = pool.submit(db.upload_receipt, receipt_bytes, file_name) if receipt_bytes else None
            try:
                link = doc_job.result()
            except Exception as e:
                st.error("Elektron ərizə Drive-a yüklənmədi, müraciət saxlanılmadı. Səbəb:")
                st.code(f"{type(e).__name__}: {str(e)[:800]}")
                return
            if receipt_job is not None:
                try:
                    receipt_link = receipt_job.result()
                except Exception as e:
                    st.error("Qəbz Drive-a yüklənmədi, müraciət saxlanılmadı. Səbəb:")
                    st.code(f"{type(e).__name__}: {str(e)[:800]}")
                    return
    for record in records:
        record["application_link"] = link

    try:
        db.create_applications(records, receipt_link=receipt_link)
    except Exception as e:
        st.error("Müraciət saxlanılmadı. Səbəb:")
        st.code(f"{type(e).__name__}: {str(e)[:800]}")
        return

    if by_tutor:
        msg = f"{student['name']} üçün {len(chosen)} fən üzrə ({kind}) müraciət yaradıldı."
        if receipt is None:
            msg += " Qəbz tutor tərəfindən yüklənmədi."
        st.session_state["flash"] = msg
    st.rerun()


# ---------- Tyutor: naviqasiya ----------

def open_group(group):
    st.session_state["t_group"] = group
    st.session_state.pop("t_fin", None)


def open_student(group, fin):
    st.session_state["t_group"] = group
    st.session_state["t_fin"] = fin


def go_groups():
    st.session_state.pop("t_group", None)
    st.session_state.pop("t_fin", None)


def go_group():
    st.session_state.pop("t_fin", None)


def build_roster(tutor_name):
    """{qrup: [{"student": ..., "apps": [...]}, ...]} — yalnız bu tutorun tələbələri."""
    apps_by_fin = defaultdict(list)
    for a in db.list_applications():
        apps_by_fin[a["fin"].upper()].append(a)

    roster = defaultdict(list)
    for s in db.list_students():
        if s["tutor"] != tutor_name:
            continue
        roster[s["group"] or UNGROUPED].append({
            "student": s,
            "apps": apps_by_fin.get(s["fin"].upper(), []),
        })
    return dict(roster)


def tutor_info_cards(tutor):
    now = datetime.now(BAKU)
    deadline = tutor["deadline"]
    season = season_label(tutor["season"])

    if deadline is None and tutor["deadline_text"]:
        dl_pill = '<span class="pill pill-bad">Format tanınmadı</span>'
    elif deadline is None:
        dl_pill = '<span class="pill pill-neutral">Təyin edilməyib</span>'
    elif now < deadline:
        dl_pill = '<span class="pill pill-ok">Açıqdır</span>'
    else:
        dl_pill = '<span class="pill pill-bad">Bitib</span>'

    season_pill = (
        '<span class="pill pill-neutral">Təyin edilməyib</span>'
        if season == SEASON_NONE
        else '<span class="pill pill-ok">Aktivdir</span>'
    )
    deadline_value = fmt_dt(deadline) or tutor["deadline_text"] or "—"

    c1, c2 = st.columns(2)
    c1.markdown(
        '<div class="card"><div class="lbl">Açıq semestr</div>'
        f'<div class="val">{esc(season)}</div>{season_pill}</div>',
        unsafe_allow_html=True,
    )
    c2.markdown(
        '<div class="card"><div class="lbl">Müraciət bitmə tarixi</div>'
        f'<div class="val">{esc(deadline_value)}</div>{dl_pill}</div>',
        unsafe_allow_html=True,
    )
    st.caption(
        "Semestr və bitmə tarixi Google Sheet-in 'Tutorlar' cədvəlindən oxunur. "
        "Dəyişiklik üçün həmin cədvəli redaktə edin."
    )


# ---------- Tyutor: müraciət yaratma və parol ----------

def tutor_apply_form(student, tutor):
    """Tyutor tələbə adından müraciət yaradır. Tarix məhdudiyyəti yoxdur, fayl (25% üçün qəbz, Gəlmədi üçün müvafiq sənəd) mütləqdir."""
    season = tutor["season"]
    if season_key(season) == "":
        st.info("Açıq semestr təyin edilməyib. Tutorlar cədvəlində 'Semestr' xanasını doldurun.")
        return
    st.caption(
        f"{student['name']} üçün müraciət yaradırsınız. "
        "Fənlər açıq semestrə və tələbənin ixtisasına görə göstərilir. 25% növündə maksimum 2 fən, Gəlmədi növündə limit yoxdur."
    )
    application_form(
        student,
        season,
        f"tutor_apply_{student['fin']}",
        tutor["deadline"],
        False,
        True,
    )


def password_block(student):
    fin = student["fin"]
    has_pw = student["has_password"]

    pill = (
        '<span class="pill pill-ok">Parol təyin edilib</span>'
        if has_pw
        else '<span class="pill pill-neutral">Parol hələ təyin edilməyib</span>'
    )
    st.markdown(
        '<div class="card"><div class="head"><div>'
        '<div class="card-title">Parol idarəsi</div>'
        '<div class="card-meta">Parolu sıfırladıqda tələbə növbəti girişdə qeydiyyat keçidinə yönləndiriləcək və orada yeni şifrə təyin edəcək.</div>'
        '<div class="card-meta">Yeni şifrəni siz görmürsünüz.</div>'
        f'</div>{pill}</div></div>',
        unsafe_allow_html=True,
    )

    if not has_pw:
        st.caption("Parol artıq sıfırlanıb və ya hələ təyin edilməyib. Sıfırlamağa ehtiyac yoxdur.")
        return

    with st.popover("Parolu sıfırla"):
        st.warning(f"{student['name']} üçün mövcud parol silinəcək. Əminsinizmi?")
        if st.button("Bəli, parolu sıfırla", type="primary", key=f"reset_ok_{fin}"):
            try:
                db.set_password_hash(fin, "")
            except Exception as e:
                st.error("Parol sıfırlanmadı. Səbəb:")
                st.code(f"{type(e).__name__}: {str(e)[:500]}")
                return
            st.session_state["flash"] = (
                f"{student['name']} üçün parol sıfırlandı. "
                "Tələbə qeydiyyat səhifəsindən yeni şifrə təyin etməlidir."
            )
            st.rerun()


# ---------- Tyutor: ödəniş kartları və müraciət pəncərələri ----------

def is_relevant_docs(items):
    """Tyutorun əlavə etdiyi Gəlmədi müraciətlərində yüklənən fayl ödəniş qəbzi deyil, müvafiq sənəddir."""
    return bool(items) and all(
        app_kind(x) == KIND_ABSENT and x.get("added_by") == ADDED_BY_TUTOR for x in items
    )


def payment_header_html(n, items, date_text, receipt, docs=False):
    if docs:
        tag = (
            f'<span class="pill pill-receipt">📎 Sənəd {n}</span>'
            if receipt
            else '<span class="pill pill-neutral">Sənəd yoxdur</span>'
        )
    else:
        tag = (
            f'<span class="pill pill-receipt">🧾 Qəbz {n}</span>'
            if receipt
            else '<span class="pill pill-neutral">Qəbz yoxdur</span>'
        )
    return (
        '<div class="head"><div>'
        f'<div class="card-title">Ödəniş {n} · {len(items)} fən</div>'
        f'<div class="card-meta">Müraciət tarixi: {esc(date_text)}</div>'
        f'</div><div class="pills">{kind_pill(app_kind(items[0]))}{tag}</div></div>'
        f'<div class="pills left">{counts_html(items)}</div>'
    )


MAX_CANCEL_REASON = 500


def clean_cancel_reason(text):
    """Ləğv səbəbi: bir sətir, artıq boşluqsuz, ən çox 500 simvol. Sheet-də düstur kimi açılmasın deyə təhlükəli əvvəlliyi neytrallaşdırır."""
    reason = " ".join(str(text or "").split())[:MAX_CANCEL_REASON]
    if reason[:1] in ("=", "+", "-", "@"):
        reason = "Səbəb: " + reason
    return reason


def cancel_reason_html(app):
    """Ləğv edilmiş müraciətin səbəbi (tələbə və tyutor üçün). Ləğv olunmayıbsa boş mətn."""
    if app.get("status") != STATUS_CANCELLED:
        return ""
    reason = str(app.get("cancel_reason") or "").strip()
    if reason:
        return f'<div class="cancel-reason"><b>Ləğv səbəbi:</b> {esc(reason)}</div>'
    return '<div class="cancel-reason cancel-reason-empty">Ləğv səbəbi qeyd edilməyib.</div>'


def status_summary_html(app):
    kind = status_kind(app["status"])
    return (
        f'<div class="card k-{kind}"><div class="head"><div>'
        '<div class="card-title">Hazırkı vəziyyət</div>'
        f'<div class="card-meta">Nəticə: <b>{esc(app["result"]) or "—"}</b></div>'
        f'<div class="card-meta">Qeydiyyat: {esc(app["date"])}</div>'
        f'<div class="card-meta">İmtahan qeydi: <b>{esc(app.get("exam_note")) or "—"}</b></div>'
        f'</div>{status_badge(app["status"])}</div></div>'
    )


def _wk(name, row):
    """Widget açarı. Xəta olanda versiya artır ki, widgetlər məlumatdan yenidən qurulsun."""
    return f"{name}_{row}_{st.session_state.get(f'ver_{row}', 0)}"


def code_selection(row, exam_text, exam_cell_text):
    """Seçilmiş xüsusi hal: ən çox bir kod. İmtahan balı yazılıbsa seçim boşdur (bir-birini bloklayır)."""
    if str(exam_text or "").strip():
        return []
    default = (codes_from_cell(exam_cell_text) or [""])[0]
    value = st.session_state.get(_wk("code", row), default)
    return [value] if value in CODE_OPTIONS else []


def score_range_error(field, typed):
    """Bal 50-dən yuxarıdırsa: qaydanı, yazılan rəqəmi və nəticənin saxlanılmadığını bildirən mətn."""
    tutor = st.session_state.get("tutor_name") or ""
    greet = f"Hörmətli {tutor}, " if tutor else ""
    return (f"{greet}universitetin müəyyən edilmiş qaydalarına əsasən, {field} maksimum {MAX_SCORE} ola bilər. "
            f"{MAX_SCORE} baldan yuxarı nəticənin daxil edilməsinə icazə verilmir. "
            f"Tərəfinizdən {typed} bal qeyd edildiyi üçün həmin nəticə sistemdə saxlanılmamışdır. "
            "Xahiş edirik, balı müvafiq qaydalara uyğun olaraq yenidən daxil edəsiniz.")


def _score_notice_body(message):
    st.markdown(message)


score_notice_dialog = _make_dialog("⚠️ Xəbərdarlıq", _score_notice_body, width=None)


NOTICE_CSS = """<style>
div[role="dialog"], [data-testid="stDialog"] [role="dialog"] {
  background: #FFFFFF !important; border-radius: 18px !important; border-top: 6px solid #DC2626 !important;
}
div[role="dialog"] *, [data-testid="stDialog"] * { color: #111827 !important; -webkit-text-fill-color: #111827 !important; }
div[role="dialog"] h1, div[role="dialog"] h2, div[role="dialog"] h3,
[data-testid="stDialog"] h1, [data-testid="stDialog"] h2, [data-testid="stDialog"] h3 {
  color: #B91C1C !important; -webkit-text-fill-color: #B91C1C !important; font-weight: 800 !important; font-size: 22px !important;
}
div[role="dialog"] p, [data-testid="stDialog"] p { font-size: 17px !important; line-height: 1.7 !important; font-weight: 500 !important; }
</style>"""

RAIN_JS = """<script>
(function () {
  var doc;
  try { doc = window.parent.document; } catch (e) { return; }
  var old = doc.getElementById('imt-rain');
  if (old) { old.remove(); }
  var box = doc.createElement('div');
  box.id = 'imt-rain';
  box.style.cssText = 'position:fixed;inset:0;pointer-events:none;overflow:hidden;z-index:1000049;';
  var css = doc.createElement('style');
  css.textContent = '@keyframes imtFall{0%{transform:translateY(-12vh) rotate(0deg);opacity:1}'
    + '100%{transform:translateY(112vh) rotate(300deg);opacity:.85}}'
    + '.imt-drop{position:absolute;top:0;font-size:28px;line-height:1;animation:imtFall linear 1 forwards;}';
  box.appendChild(css);
  for (var i = 0; i < 46; i++) {
    var d = doc.createElement('span');
    d.className = 'imt-drop';
    d.textContent = (i % 3 === 0) ? '❗' : '🚨';
    d.style.left = (Math.random() * 100) + 'vw';
    d.style.animationDuration = (2.2 + Math.random() * 2.2) + 's';
    d.style.animationDelay = (Math.random() * 1.8) + 's';
    box.appendChild(d);
  }
  doc.body.appendChild(box);
  var t = doc.createElement('script');
  t.textContent = "setTimeout(function(){var b=document.getElementById('imt-rain');if(b){b.remove();}},6500);";
  doc.body.appendChild(t);
  t.remove();
})();
</script>"""


def show_score_notice():
    """Bildiriş yalnız bir dəfə açılır: ağ kart, qırmızı yağış və X ilə bağlanma. Səhifə yenidən yüklənmir."""
    message = st.session_state.pop("score_notice", None)
    if message:
        st.markdown(NOTICE_CSS, unsafe_allow_html=True)
        score_notice_dialog(message)
        components.html(RAIN_JS, height=0)


def save_application(app):
    """Hər dəyişiklikdə işə düşür. Yazma arxa planda gedir, ekran dərhal yenilənir.
    Bal yalnız təsdiqlənmiş müraciətdə yazılır."""
    row = app["row"]
    app = db.with_pending(app)
    errors = []
    notices = []
    desired = {}

    if app["status"] == STATUS_APPROVED:
        entry_text = str(st.session_state.get(_wk("entry", row), "") or "").strip()
        entry = to_number(entry_text)
        if entry_text and entry is None:
            errors.append("Giriş balını rəqəm kimi yazın (məsələn 72 və ya 72,5).")
        if entry is not None and not (0 <= entry <= MAX_SCORE):
            notices.append(score_range_error("giriş balı", entry_text))
        exam_text = str(st.session_state.get(_wk("exam", row), "") or "")
        codes = code_selection(row, exam_text, app.get("exam_score"))
        exam_cell, exam_error = build_exam_cell(codes, exam_text)
        if exam_error:
            errors.append(exam_error)
        if not codes and not exam_error:
            exam_number = to_number(exam_text)
            if exam_number is not None and not (0 <= exam_number <= MAX_SCORE):
                notices.append(score_range_error("imtahan balı", exam_text.strip()))
        if not errors and not notices:
            flags, exam = exam_facts(exam_cell)
            result, note = evaluate_exam(entry, exam, flags)
            desired = {"entry_score": fmt_number(entry), "exam_score": exam_cell,
                       "result": result, "exam_note": note}

    new_status = st.session_state.get(_wk("status", row), app["status"])
    if new_status == STATUS_CANCELLED and app["status"] != STATUS_CANCELLED:
        new_status = app["status"]   # ləğv yalnız səbəblə və "Ləğvi təsdiqlə" düyməsi ilə olur (confirm_cancel)
    if new_status not in allowed_statuses(app["status"]):
        errors.append("Bu statusa keçid mümkün deyil.")
    if (new_status == STATUS_APPROVED and app["status"] != STATUS_APPROVED and not errors and not notices
            and not app.get("application_link")):
        try:
            desired["application_link"] = ensure_application_link(app)
        except Exception as e:
            errors.append(
                "Elektron ərizə Drive-a yüklənmədi, müraciət təsdiqlənmədi. "
                f"Səbəb: {type(e).__name__}: {str(e)[:300]}"
            )
    if notices:
        st.session_state["score_notice"] = " ".join(notices)
    if errors or notices:
        if errors:
            st.session_state[f"err_{row}"] = " ".join(errors)
        st.session_state[f"ver_{row}"] = st.session_state.get(f"ver_{row}", 0) + 1   # xanalar saxlanmış dəyərə qayıtsın
        return

    desired["status"] = new_status
    updates = {k: v for k, v in desired.items() if str(v) != str(app.get(k, "") or "")}
    if updates:
        db.queue_application_update(row, updates, label=f"{app['name']} · {app['subject']}")


def confirm_cancel(app):
    """'Ləğvi təsdiqlə' düyməsi: səbəb yazılıbsa statusu və səbəbi birlikdə saxlayır."""
    row = app["row"]
    app = db.with_pending(app)
    if app["status"] == STATUS_CANCELLED:
        return
    if STATUS_CANCELLED not in allowed_statuses(app["status"]):
        st.session_state[f"err_{row}"] = "Bu statusa keçid mümkün deyil."
        return
    reason = clean_cancel_reason(st.session_state.get(f"cancel_reason_{row}", ""))
    if not reason:
        st.session_state[f"err_{row}"] = "Ləğv səbəbini yazın: tələbə bu səbəbi müraciətlərində görəcək."
        return
    db.queue_application_update(
        row, {"status": STATUS_CANCELLED, "cancel_reason": reason},
        label=f"{app['name']} · {app['subject']}",
    )
    st.session_state.pop(f"cancel_reason_{row}", None)
    st.session_state[f"ver_{row}"] = st.session_state.get(f"ver_{row}", 0) + 1   # xanalar saxlanmış dəyərdən yenidən qurulsun


def application_editor(app):
    """Giriş və imtahan balı, xüsusi hal və status. Dəyişiklik dərhal qəbul olunur."""
    row = app["row"]
    approved = app["status"] == STATUS_APPROVED
    current = app["status"] if app["status"] in STATUSES else STATUS_RECEIVED
    options = allowed_statuses(current)

    err = st.session_state.pop(f"err_{row}", None)
    if err:
        st.error(err)

    st.markdown(status_summary_html(app), unsafe_allow_html=True)
    reason_card = cancel_reason_html(app)
    if reason_card:
        st.markdown(reason_card, unsafe_allow_html=True)

    _, exam_default = exam_facts(app.get("exam_score"))
    exam_now_text = str(st.session_state.get(_wk("exam", row), fmt_number(exam_default)) or "").strip()
    codes_now = code_selection(row, exam_now_text, app.get("exam_score"))
    cell_code = "" if exam_now_text else (codes_from_cell(app.get("exam_score")) or [""])[0]
    code_index = CODE_CHOICES.index(cell_code) if cell_code in CODE_CHOICES else 0

    c1, c2 = st.columns(2)
    c1.text_input(
        "Giriş balı",
        value=app["entry_score"],
        key=_wk("entry", row),
        disabled=not approved,
        on_change=save_application,
        args=(app,),
        help=f"0–{MAX_SCORE} arası rəqəm yazın. Yazıb Enter basın və ya başqa xanaya keçin.",
    )
    c2.text_input(
        "İmtahanda topladığı bal",
        value=fmt_number(exam_default),
        key=_wk("exam", row),
        disabled=(not approved) or bool(codes_now),
        on_change=save_application,
        args=(app,),
        help=f"0–{MAX_SCORE} arası rəqəm yazın. Aşağıdan Gəlmədi və ya i/q pozub seçilibsə bu xana boş qalır.",
    )
    st.selectbox(
        "Xüsusi hal (imtahan)",
        CODE_CHOICES,
        index=code_index,
        key=_wk("code", row),
        format_func=lambda v: v or "Seçilməyib",
        disabled=(not approved) or bool(exam_now_text),
        on_change=save_application,
        args=(app,),
        help="Yalnız biri seçilə bilər. İmtahan balı yazılıbsa bu seçim bağlanır.",
    )

    if not approved:
        st.caption("Giriş və imtahan balı yalnız təsdiqlənmiş müraciətdə yazılır.")
    else:
        st.caption("Gəlmədi və ya i/q pozub yalnız biri seçilə bilər. Seçilibsə imtahan balı bağlanır; imtahan balı yazılıbsa bu seçim bağlanır.")
        entry_now = to_number(st.session_state.get(_wk("entry", row), app["entry_score"]))
        exam_text_now = st.session_state.get(_wk("exam", row), fmt_number(exam_default))
        cell_now, _ = build_exam_cell(codes_now, exam_text_now)
        flags_now, exam_now = exam_facts(cell_now)
        res_now, note_now = evaluate_exam(entry_now, exam_now, flags_now)
        st.caption(f"Nəticə (avtomatik): {res_now or '—'}   ·   İmtahan qeydi: {note_now or '—'}")

    chosen_status = st.selectbox(
        "Müraciətin statusu",
        options,
        index=options.index(current),
        key=_wk("status", row),
        format_func=lambda s: TUTOR_STATUS_LABEL.get(s, s),
        on_change=save_application,
        args=(app,),
        disabled=len(options) == 1,
        help="Status yalnız irəli dəyişir. Dəyişiklik dərhal qəbul olunur. Ləğv etmək üçün səbəb yazmaq lazımdır.",
    )
    if chosen_status == STATUS_CANCELLED and current != STATUS_CANCELLED:
        # Ləğv geri qaytarılmır: səbəb yazılmadan və təsdiqlənmədən saxlanmır
        st.text_area(
            "Ləğv səbəbi",
            key=f"cancel_reason_{row}",
            max_chars=MAX_CANCEL_REASON,
            height=90,
            placeholder="Müraciətin niyə ləğv edildiyini qısaca yazın",
            help="Bu səbəb tələbənin müraciətlərində görünəcək və Google Sheet-də 'Ləğv səbəbi' sütununa yazılacaq.",
        )
        st.button(
            "Ləğvi təsdiqlə",
            key=f"cancel_ok_{row}",
            type="primary",
            on_click=confirm_cancel,
            args=(app,),
        )
        st.caption("Ləğv etmək üçün səbəbi yazıb 'Ləğvi təsdiqlə' düyməsini basın. Ləğv edilmiş müraciət geri qaytarılmır. Fikrinizi dəyişsəniz, statusu başqa seçimə qaytarın.")
    elif len(options) == 1:
        st.caption("Bu müraciətin statusu artıq son vəziyyətdədir və dəyişdirilə bilməz.")
    else:
        st.caption("Dəyişikliklər avtomatik yadda saxlanılır. Statusu geri qaytarmaq mümkün deyil.")


RECEIPT_VIEWER_HTML = r"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Qəbz</title>
<style>
html, body { margin: 0; padding: 0; background: transparent; font-family: Arial, Helvetica, sans-serif; }
.bar { display: flex; align-items: center; gap: 8px; margin-bottom: 8px; flex-wrap: wrap; }
button { padding: 6px 12px; border-radius: 8px; border: 1px solid #d1d5db; background: #ffffff; color: #111827; font-size: 15px; cursor: pointer; min-width: 38px; }
button:hover { background: #f3f4f6; }
#pct { font-size: 14px; color: #374151; min-width: 52px; text-align: center; }
#hint { font-size: 12px; color: #6b7280; margin-left: auto; }
#view { position: relative; height: __HEIGHT__px; overflow: hidden; background: #f3f4f6; border-radius: 14px; touch-action: none; cursor: grab; user-select: none; -webkit-user-select: none; }
#view.dragging { cursor: grabbing; }
#img { position: absolute; left: 0; top: 0; transform-origin: 0 0; max-width: none; max-height: none; pointer-events: none; }
#msg { font-size: 14px; color: #b91c1c; padding: 12px; }
</style></head>
<body>
<div class="bar">
  <button id="zout" type="button" title="Uzaqlaşdır">−</button>
  <span id="pct">100%</span>
  <button id="zin" type="button" title="Yaxınlaşdır">+</button>
  <button id="fit" type="button">Sığdır</button>
  <button id="one" type="button">100%</button>
  <span id="hint">Təkər və ya barmaqla böyüdün</span>
</div>
<div id="view"><img id="img" alt="Qəbz" src="__SRC__"></div>
<div id="msg"></div>
<script>
(function () {
  var view = document.getElementById("view");
  var img = document.getElementById("img");
  var pct = document.getElementById("pct");
  var msg = document.getElementById("msg");
  var MIN = 0.1, MAX = 8;
  var scale = 1, tx = 0, ty = 0, ready = false;
  var pointers = {}, last = null, lastDist = 0;

  function apply() {
    img.style.transform = "translate(" + tx + "px," + ty + "px) scale(" + scale + ")";
    pct.textContent = Math.round(scale * 100) + "%";
  }
  function fitScale() {
    return Math.min(1, view.clientWidth / img.naturalWidth, view.clientHeight / img.naturalHeight);
  }
  function centerAt(s) {
    scale = s;
    tx = (view.clientWidth - img.naturalWidth * s) / 2;
    ty = (view.clientHeight - img.naturalHeight * s) / 2;
    apply();
  }
  function fit() { if (ready) { centerAt(fitScale()); } }
  function actual() { if (ready) { centerAt(1); } }
  function zoomAt(x, y, factor) {
    if (!ready) { return; }
    var next = Math.min(MAX, Math.max(MIN, scale * factor));
    var k = next / scale;
    tx = x - (x - tx) * k;
    ty = y - (y - ty) * k;
    scale = next;
    apply();
  }
  function localPoint(e) {
    var r = view.getBoundingClientRect();
    return { x: e.clientX - r.left, y: e.clientY - r.top };
  }
  function ids() { return Object.keys(pointers); }
  function mid() {
    var a = pointers[ids()[0]], b = pointers[ids()[1]];
    return { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 };
  }
  function dist() {
    var a = pointers[ids()[0]], b = pointers[ids()[1]];
    return Math.hypot(a.x - b.x, a.y - b.y);
  }
  function resetGesture() {
    if (ids().length >= 2) { last = mid(); lastDist = dist(); }
  }

  document.getElementById("zin").addEventListener("click", function () {
    zoomAt(view.clientWidth / 2, view.clientHeight / 2, 1.25);
  });
  document.getElementById("zout").addEventListener("click", function () {
    zoomAt(view.clientWidth / 2, view.clientHeight / 2, 1 / 1.25);
  });
  document.getElementById("fit").addEventListener("click", fit);
  document.getElementById("one").addEventListener("click", actual);

  view.addEventListener("wheel", function (e) {
    if (!ready) { return; }
    e.preventDefault();
    var p = localPoint(e);
    zoomAt(p.x, p.y, e.deltaY < 0 ? 1.15 : 1 / 1.15);
  }, { passive: false });

  view.addEventListener("dblclick", function (e) {
    if (!ready) { return; }
    var p = localPoint(e);
    if (scale > fitScale() * 1.01) { fit(); } else { zoomAt(p.x, p.y, 2.5); }
  });

  view.addEventListener("pointerdown", function (e) {
    pointers[e.pointerId] = localPoint(e);
    try { view.setPointerCapture(e.pointerId); } catch (err) { }
    view.classList.add("dragging");
    resetGesture();
  });
  view.addEventListener("pointermove", function (e) {
    if (!pointers[e.pointerId]) { return; }
    e.preventDefault();
    var prev = pointers[e.pointerId];
    var cur = localPoint(e);
    pointers[e.pointerId] = cur;
    if (ids().length >= 2) {
      var m = mid(), d = dist();
      if (lastDist > 0 && d > 0) { zoomAt(m.x, m.y, d / lastDist); }
      tx += m.x - last.x;
      ty += m.y - last.y;
      apply();
      last = m;
      lastDist = d;
    } else {
      tx += cur.x - prev.x;
      ty += cur.y - prev.y;
      apply();
    }
  });
  function release(e) {
    if (!pointers[e.pointerId]) { return; }
    delete pointers[e.pointerId];
    if (ids().length === 0) { view.classList.remove("dragging"); }
    resetGesture();
  }
  view.addEventListener("pointerup", release);
  view.addEventListener("pointercancel", release);

  img.addEventListener("load", function () { ready = true; fit(); });
  img.addEventListener("error", function () {
    view.style.display = "none";
    msg.textContent = "Bu şəkil brauzerdə önizlənmir. Aşağıdakı düymə ilə yükləyib baxa bilərsiniz.";
  });
  if (img.complete && img.naturalWidth > 0) { ready = true; fit(); }
  window.addEventListener("resize", fit);
})();
</script>
</body></html>
"""


def receipt_viewer_html(data, mime):
    """Şəkil qəbzi üçün baxış: +/− düymələri, təkərlə və barmaqla yaxınlaşdırma, sürüşdürmə, sığdırma."""
    src = f"data:{escape(mime, quote=True)};base64,{base64.b64encode(data).decode('ascii')}"
    return tr(RECEIPT_VIEWER_HTML, deep=True).replace("__SRC__", src).replace("__HEIGHT__", "520")


def receipt_panel(link, key, docs=False):
    """Ödəniş qəbzi (və ya tyutorun Gəlmədi üçün yüklədiyi müvafiq sənəd): önizləmə, yaxınlıq və yükləmə."""
    title = "Müvafiq sənəd" if docs else "Ödəniş qəbzi"
    st.markdown(
        f'<div class="lbl" style="margin-bottom:8px">{title}</div>',
        unsafe_allow_html=True,
    )

    try:
        data, mime = db.get_receipt(link)
    except Exception:
        st.error(("Sənəd" if docs else "Qəbz") + " açılmadı. Drive icazələrini yoxlayın.")
        return

    if mime == "application/pdf":
        # PDF brauzerin öz baxıcısında açılır: səhifə eni ilə başlayır, yaxınlaşdırma və barmaqla böyütmə onda var
        b64 = base64.b64encode(data).decode()
        components.html(
            f'<iframe src="data:application/pdf;base64,{b64}#view=FitH" '
            f'style="width:100%;height:640px;border:none;border-radius:14px;"></iframe>',
            height=660,
        )
    elif mime.startswith("image/"):
        components.html(receipt_viewer_html(data, mime), height=600)
    else:
        st.info("Bu fayl brauzerdə önizlənmir. Aşağıdakı düymə ilə yükləyib baxa bilərsiniz.")

    ext = mimetypes.guess_extension(mime) or ""
    st.download_button(
        "Sənədi yüklə" if docs else "Qəbzi yüklə",
        data,
        file_name=f"{'sened' if docs else 'qebz'}_{key}{ext}",
        mime=mime,
        key=f"dl_{key}",
    )


# ---------- Elektron ərizə (Word şablonu) ----------

COURSE_ORDINAL = {1: "1-ci", 2: "2-ci", 3: "3-cü", 4: "4-cü", 5: "5-ci",
                  6: "6-cı", 7: "7-ci", 8: "8-ci", 9: "9-cu", 10: "10-cu"}
NO_ENTRY_TEXT = "Məlumat tapılmadı"
APPLICATION_DATE = re.compile(r"\d{2}\.\d{2}\.\d{4}(?: \d{2}:\d{2}:\d{2})?")


def application_file_name(rows):
    first = rows[0]
    stamp = str(first.get("date", "")).replace(":", "-")
    return safe_filename(f"{first['name']} {first['fin']} ərizə {stamp}") + ".docx"


def _course_ordinal(value):
    """Kurs sənəddə sıra kimi yazılır: 4 → 4-cü."""
    text = str(value or "").strip()
    return COURSE_ORDINAL.get(int(text), text) if text.isdigit() else text


ADDED_BY_TUTOR = "Tyutor"
TUTOR_ADDED_NOTE = "Tyutor tərəfindən manual olaraq əlavə edilib."
ADDED_BY_STUDENT = "Tələbə"
STUDENT_ADDED_NOTE = "Tələbə özü müraciət edibdir."
WNS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
RNS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"
DOCX_DOCUMENT_PART = "word/document.xml"
DOCX_STYLES_PART = "word/styles.xml"
DOCX_RELS_PART = "word/_rels/document.xml.rels"
DOCX_TYPES_PART = "[Content_Types].xml"
DOCX_FOOTER_PART = "word/footer1.xml"
DOCX_FOOTER_RID = "rIdArizeFooter"
SIGNATURE_PART = "word/media/signature.png"
SIGNATURE_RID = "rIdSignature"
SIGNATURE_DOC_ID = 9001
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
PIC_NS = "http://schemas.openxmlformats.org/drawingml/2006/picture"
APPLICATION_FONT = "Arial"
FONT_ATTRS = ("ascii", "hAnsi", "cs", "eastAsia")
THEME_FONT_ATTRS = ("asciiTheme", "hAnsiTheme", "cstheme", "eastAsiaTheme")


def _docx_part(data, name=DOCX_DOCUMENT_PART):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        return archive.read(name)


def _parse_docx_xml(xml_bytes):
    """XML-i oxuyur. Ad fəzalarının prefiksləri (w, mc, w14 …) qorunur ki, Word faylı açsın."""
    for _, (prefix, uri) in ET.iterparse(io.BytesIO(xml_bytes), events=("start-ns",)):
        if prefix:
            ET.register_namespace(prefix, uri)
    return ET.fromstring(xml_bytes)


def _serialize_docx_xml(root, original, tag):
    """Kök elementinin orijinal başlığını (ad fəzası elanları, mc:Ignorable) saxlayır, məzmunu yenidən yazır."""
    head = re.search(rb"<w:" + tag.encode() + rb"\b[^>]*>", original)
    generated = ET.tostring(root, encoding="unicode")
    body = generated[generated.index(">") + 1:]
    return original[: head.start()] + head.group(0) + body.encode("utf-8")


def _write_docx(template, replacements, additions):
    """Şablonun hissələri olduğu kimi qalır; dəyişənlər yenilənir, lazım olanda yeni hissə əlavə olunur."""
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(template)) as source, \
            zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as target:
        for item in source.infolist():
            content = replacements.get(item.filename)
            target.writestr(item.filename, content if content is not None else source.read(item.filename))
        for name, content in additions.items():
            target.writestr(name, content)
    return out.getvalue()


def _text_of(element):
    """Elementdəki görünən mətn (tab daxil)."""
    parts = []
    for node in element.iter():
        if node.tag == WNS + "t":
            parts.append(node.text or "")
        elif node.tag == WNS + "tab":
            parts.append("\t")
    return "".join(parts)


def _cell_text(cell):
    return "".join(_text_of(p) for p in cell.findall(WNS + "p")).strip()


def _set_t(node, text):
    node.text = text
    node.set(XML_SPACE, "preserve")


def _set_run_text(run, text):
    texts = run.findall(WNS + "t")
    if not texts:
        texts = [ET.SubElement(run, WNS + "t")]
    _set_t(texts[0], text)
    for extra in texts[1:]:
        _set_t(extra, "")


def _is_highlighted(run):
    props = run.find(WNS + "rPr")
    return props is not None and props.find(WNS + "highlight") is not None


def _remove_highlight(run):
    props = run.find(WNS + "rPr")
    highlight = props.find(WNS + "highlight") if props is not None else None
    if highlight is not None:
        props.remove(highlight)


def _is_bold(run):
    props = run.find(WNS + "rPr")
    bold = props.find(WNS + "b") if props is not None else None
    return bold is not None and bold.get(WNS + "val") not in ("0", "false")


def _replace_in_texts(nodes, pattern, replacement):
    """Mətn bir neçə w:t elementinə bölünsə də (məsələn tarix) yalnız tapılan hissə əvəz olunur."""
    full = "".join(node.text or "" for node in nodes)
    match = pattern.search(full)
    if not match:
        return
    start, end = match.span()
    pos, placed = 0, False
    for node in nodes:
        text = node.text or ""
        node_start, node_end = pos, pos + len(text)
        pos = node_end
        if node_end <= start or node_start >= end:
            continue
        tail = text[max(0, end - node_start):] if end < node_end else ""
        if placed:
            _set_t(node, tail)
        else:
            head = text[: max(0, start - node_start)]
            _set_t(node, head + replacement + tail)
            placed = True


def _set_cell_text(cell, text):
    paragraph = cell.findall(WNS + "p")[0]
    runs = paragraph.findall(WNS + "r")
    if not runs:
        runs = [ET.SubElement(paragraph, WNS + "r")]
    for run in runs[1:]:
        for t in run.findall(WNS + "t"):
            _set_t(t, "")
    _set_run_text(runs[0], text)


def _set_spaced_title(paragraph):
    nodes = list(paragraph.iter(WNS + "t"))
    if nodes:
        _set_t(nodes[0], "Ə R İ Z Ə")
        for node in nodes[1:]:
            _set_t(node, "")


def _set_fonts(fonts):
    for attr in FONT_ATTRS:
        fonts.set(WNS + attr, APPLICATION_FONT)
    for attr in THEME_FONT_ATTRS:
        if WNS + attr in fonts.attrib:
            del fonts.attrib[WNS + attr]


def _force_arial(root):
    """Bütün mətn Arial olur: hər run-da və stillərdə şrift açıq yazılır, tema şriftləri silinir."""
    for run in list(root.iter(WNS + "r")):
        if run.find(WNS + "rPr") is None:
            run.insert(0, ET.Element(WNS + "rPr"))
    for rpr in list(root.iter(WNS + "rPr")):
        fonts = rpr.find(WNS + "rFonts")
        if fonts is None:
            fonts = ET.Element(WNS + "rFonts")
            style = rpr.find(WNS + "rStyle")
            rpr.insert(1 if style is not None else 0, fonts)
        _set_fonts(fonts)
    for fonts in list(root.iter(WNS + "rFonts")):
        _set_fonts(fonts)


def _footer_xml(text):
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<w:ftr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<w:p><w:pPr><w:jc w:val="center"/></w:pPr>'
        '<w:r><w:rPr><w:rFonts w:ascii="Arial" w:hAnsi="Arial" w:eastAsia="Arial" w:cs="Arial"/>'
        '<w:i/><w:sz w:val="20"/><w:szCs w:val="20"/></w:rPr>'
        f'<w:t xml:space="preserve">{esc(text)}</w:t></w:r></w:p></w:ftr>'
    ).encode("utf-8")


def _with_footer_rel(rels_bytes):
    rel = (f'<Relationship Id="{DOCX_FOOTER_RID}" '
           'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" '
           'Target="footer1.xml"/>')
    return rels_bytes.decode("utf-8").replace("</Relationships>", rel + "</Relationships>").encode("utf-8")


def _with_footer_type(types_bytes):
    override = ('<Override PartName="/word/footer1.xml" '
                'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>')
    return types_bytes.decode("utf-8").replace("</Types>", override + "</Types>").encode("utf-8")


def _with_picture_ns(xml_bytes):
    """Kök elementə şəkil üçün ad fəzalarını (a, pic) əlavə edir ki, imza şəkli düzgün yazılsın."""
    if b"xmlns:pic=" in xml_bytes:
        return xml_bytes
    decl = (f'xmlns:a="{A_NS}" xmlns:pic="{PIC_NS}" ').encode("utf-8")
    return xml_bytes.replace(b"<w:document ", b"<w:document " + decl, 1)


def _png_size(png):
    """PNG-in en və hündürlüyü (IHDR başlığından)."""
    if png[:8] != b"\x89PNG\r\n\x1a\n":
        raise RuntimeError("İmza PNG formatında deyil")
    return int.from_bytes(png[16:20], "big"), int.from_bytes(png[20:24], "big")


def _signature_run_xml(cx, cy):
    return (
        f'<w:r xmlns:w="{WNS[1:-1]}" xmlns:r="{RNS[1:-1]}" '
        'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
        f'xmlns:a="{A_NS}" xmlns:pic="{PIC_NS}">'
        '<w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0">'
        f'<wp:extent cx="{cx}" cy="{cy}"/><wp:effectExtent l="0" t="0" r="0" b="0"/>'
        f'<wp:docPr id="{SIGNATURE_DOC_ID}" name="Tələbənin imzası"/>'
        '<wp:cNvGraphicFramePr><a:graphicFrameLocks noChangeAspect="1"/></wp:cNvGraphicFramePr>'
        f'<a:graphic><a:graphicData uri="{PIC_NS}">'
        f'<pic:pic><pic:nvPicPr><pic:cNvPr id="{SIGNATURE_DOC_ID}" name="imza.png"/><pic:cNvPicPr/></pic:nvPicPr>'
        f'<pic:blipFill><a:blip r:embed="{SIGNATURE_RID}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
        f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>'
        '</pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>'
    )


SIGNATURE_MAX_CX = 1260000  # 3,5 sm (EMU)
SIGNATURE_MAX_CY = 540000   # 1,5 sm (EMU)


def _insert_signature(paragraphs, slot_run, png):
    """İmza şəklini "Tələbənin imzası:" yazısının üstündə qoyur; hamısı sənədin sağ sütununda, mərkəzdə qalır.
    İmza həmişə 3,5 × 1,5 sm çərçivəyə sığdırılır: böyük çəkilmiş imza sənədi uzatmır."""
    width, height = _png_size(png)
    cx = SIGNATURE_MAX_CX
    cy = round(cx * height / width)
    if cy > SIGNATURE_MAX_CY:
        cy = SIGNATURE_MAX_CY
        cx = round(cy * width / height)
    image_run = ET.fromstring(_signature_run_xml(cx, cy))
    break_run = ET.fromstring(f'<w:r xmlns:w="{WNS[1:-1]}"><w:br/></w:r>')
    for paragraph in paragraphs:
        children = list(paragraph)
        if not any(child is slot_run for child in children):
            continue
        before = [c for c in children[:children.index(slot_run)] if c.tag == WNS + "r"]
        label_run = next(r for r in before if _text_of(r).strip())
        # Şablondakı boşluqları silirik: imza yuxarıda, "Tələbənin imzası:" altında, "FIN kod" onun altında, hamısı mərkəzdə
        _set_run_text(label_run, _text_of(label_run).strip())
        for run in before:
            if run is not label_run:
                _set_run_text(run, "")
        label_index = list(paragraph).index(label_run)
        paragraph.insert(label_index, image_run)
        paragraph.insert(label_index + 1, ET.fromstring(f'<w:r xmlns:w="{WNS[1:-1]}"><w:br/></w:r>'))
        paragraph.insert(list(paragraph).index(slot_run), break_run)
        _right_column(paragraph)  # imza, etiket və "FIN kod" sağ sütunda, mərkəzdə
        return
    raise RuntimeError("İmza yerini tapmaq mümkün olmadı")


def _tighten_before_signature(body, slot_run, count):
    """İmza şəkli sənədi uzadır: imzadan əvvəlki boş abzaslardan bir neçəsini çıxarır ki, sənəd bir səhifədə qalsın."""
    children = list(body)
    sign_paragraph = next(el for el in children if el.tag == WNS + "p" and any(r is slot_run for r in el))
    index = next(i for i, el in enumerate(children) if el is sign_paragraph)
    removed = 0
    for el in reversed(children[:index]):
        if removed == count or el.tag != WNS + "p" or _text_of(el).strip():
            break
        body.remove(el)
        removed += 1


SIGNATURE_COLUMN_LEFT = 4956  # başlıqla eyni girinti (twips): sənədin sağ sütunu


def _right_column(paragraph):
    """Abzanı sənədin sağ sütununa qoyur və mərkəzə düzür (imza bloku üçün)."""
    ppr = paragraph.find(WNS + "pPr")
    if ppr is None:
        ppr = ET.Element(WNS + "pPr")
        paragraph.insert(0, ppr)
    ind = ppr.find(WNS + "ind")
    if ind is None:
        ind = ET.Element(WNS + "ind")
        anchor = ppr.find(WNS + "jc")
        if anchor is None:
            anchor = ppr.find(WNS + "rPr")
        if anchor is not None:
            ppr.insert(list(ppr).index(anchor), ind)
        else:
            ppr.append(ind)
    ind.set(WNS + "left", str(SIGNATURE_COLUMN_LEFT))
    ind.set(WNS + "right", "0")
    jc = ppr.find(WNS + "jc")
    if jc is None:
        jc = ET.Element(WNS + "jc")
        anchor = ppr.find(WNS + "rPr")
        if anchor is not None:
            ppr.insert(list(ppr).index(anchor), jc)
        else:
            ppr.append(jc)
    jc.set(WNS + "val", "center")


def _center_line(paragraph):
    """Abzası sağ sütunda mərkəzə düzür və kənar boşluqları silir (imzalı sənəddə müraciət tarixi üçün)."""
    runs = paragraph.findall(WNS + "r")
    if runs:
        _set_run_text(runs[0], _text_of(paragraph).strip())
        for run in runs[1:]:
            _set_run_text(run, "")
    _right_column(paragraph)


def _with_image_rel(rels_bytes):
    rel = (f'<Relationship Id="{SIGNATURE_RID}" '
           'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" '
           'Target="media/signature.png"/>')
    return rels_bytes.decode("utf-8").replace("</Relationships>", rel + "</Relationships>").encode("utf-8")


def _with_png_type(types_bytes):
    text = types_bytes.decode("utf-8")
    if 'Extension="png"' in text:
        return types_bytes
    text = re.sub(r"(<Types\b[^>]*>)", r'\1<Default Extension="png" ContentType="image/png"/>', text, count=1)
    return text.encode("utf-8")


def _add_footer_reference(root):
    sect = root.find(WNS + "body").find(WNS + "sectPr")
    sect.insert(0, ET.Element(WNS + "footerReference",
                              {WNS + "type": "default", RNS + "id": DOCX_FOOTER_RID}))


def _footer_texts(data):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        names = [n for n in archive.namelist() if n.startswith("word/footer") and n.endswith(".xml")]
        texts = []
        for name in names:
            root = _parse_docx_xml(archive.read(name))
            texts += [_text_of(p).strip() for p in root.iter(WNS + "p") if _text_of(p).strip()]
    return texts


def _footer_note(active):
    """A4-ün aşağısındakı qeyd: tyutor əlavə edibsə tyutor qeydi, tələbə özü göndəribsə tələbə qeydi."""
    added = {r.get("added_by") for r in active}
    if ADDED_BY_TUTOR in added:
        return TUTOR_ADDED_NOTE
    if ADDED_BY_STUDENT in added:
        return STUDENT_ADDED_NOTE
    return ""


def build_application_docx(rows, signature=None, pending=False):
    """Şablonu tələbənin məlumatları ilə doldurur (python-docx tələb olunmur).
    rows — eyni FİN və tarixə aid fənn sətirləri."""
    active = [r for r in rows if r.get("status") != STATUS_CANCELLED] or list(rows)
    head = active[0]
    exam_name = "Gəlmədi" if app_kind(head) == KIND_ABSENT else "25 Faiz"
    template = base64.b64decode(APPLICATION_TEMPLATE_B64)
    original = _with_picture_ns(_docx_part(template))
    root = _parse_docx_xml(original)
    body = root.find(WNS + "body")
    paragraphs = body.findall(WNS + "p")

    # Sarı ilə işarələnmiş yerlər sənəddəki sırayla: ixtisas, bölmə, kurs, qrup, ödəniş forması, ad soyad, FIN
    slots = [run for p in paragraphs for run in p.findall(WNS + "r") if _is_highlighted(run)]
    values = [
        f"{head.get('specialty', '')} ixtisası",
        head.get("division", ""),
        _course_ordinal(head.get("course")),
        f"{head.get('group', '')}-ci qrup",
        f"{head.get('payment_form', '')} əsaslarla",
        head.get("name", ""),
        (f"FIN kod: {head.get('fin', '')}" if signature
         else f"{'İmza gözlənilir' if pending else 'Elektron imzalanıb'}, FIN kod: {head.get('fin', '')}"),
    ]
    if len(slots) != len(values):
        raise RuntimeError("Ərizə şablonu gözlənilən formada deyil")
    for run, value in zip(slots, values):
        _set_run_text(run, value)
        _remove_highlight(run)
    if signature:
        _insert_signature(paragraphs, slots[-1], signature)
        _tighten_before_signature(body, slots[-1], count=3)

    for paragraph in paragraphs:
        if _text_of(paragraph).strip().startswith("Tarix:"):
            _replace_in_texts(list(paragraph.iter(WNS + "t")), APPLICATION_DATE, head.get("date", ""))
            if signature:
                _center_line(paragraph)  # imzalı sənəddə müraciət vaxtı imzanın altında, mərkəzdə
        elif _text_of(paragraph).strip().startswith("Bakı Dövlət"):
            _replace_in_texts(list(paragraph.iter(WNS + "t")), re.compile("Xanım"), "xanım")
        elif _text_of(paragraph).strip().startswith("Nəzərinizə"):
            _replace_in_texts(list(paragraph.iter(WNS + "t")), re.compile("25 Faiz"), exam_name)
        elif _text_of(paragraph).strip() == "ƏRİZƏ":
            _set_spaced_title(paragraph)

    table = body.find(WNS + "tbl")
    subjects = [
        (r.get("subject", ""), r.get("credits", ""), r.get("entry_score") or NO_ENTRY_TEXT)
        for r in active
    ]
    while len(table.findall(WNS + "tr")) - 1 < len(subjects):
        table.append(copy.deepcopy(table.findall(WNS + "tr")[-1]))
    while len(table.findall(WNS + "tr")) - 1 > len(subjects):
        table.remove(table.findall(WNS + "tr")[-1])
    for number, (subject, credits, entry) in enumerate(subjects, start=1):
        cells = table.findall(WNS + "tr")[number].findall(WNS + "tc")
        _set_cell_text(cells[0], str(number))
        _set_cell_text(cells[1], subject)
        _set_cell_text(cells[2], str(credits))
        _set_cell_text(cells[3], str(entry))

    _force_arial(root)
    replacements, additions = {}, {}
    note = _footer_note(active)
    if note or signature:
        rels = _docx_part(template, DOCX_RELS_PART)
        types = _docx_part(template, DOCX_TYPES_PART)
        if note:
            # Qeyd A4-ün aşağısında (footer) yazılır
            _add_footer_reference(root)
            rels = _with_footer_rel(rels)
            types = _with_footer_type(types)
            additions[DOCX_FOOTER_PART] = _footer_xml(note)
        if signature:
            rels = _with_image_rel(rels)
            types = _with_png_type(types)
            additions[SIGNATURE_PART] = signature
        replacements[DOCX_RELS_PART] = rels
        replacements[DOCX_TYPES_PART] = types
    replacements[DOCX_DOCUMENT_PART] = _serialize_docx_xml(root, original, "document")

    styles_original = _docx_part(template, DOCX_STYLES_PART)
    styles_root = _parse_docx_xml(styles_original)
    _force_arial(styles_root)
    replacements[DOCX_STYLES_PART] = _serialize_docx_xml(styles_root, styles_original, "styles")
    return _write_docx(template, replacements, additions)


def _paragraph_inline_html(paragraph, sig_src):
    """Abzasın içi: mətn run-ları və imza şəkli Word-dakı sırada."""
    pieces = []
    for run in paragraph.findall(WNS + "r"):
        if run.find(WNS + "br") is not None:
            pieces.append("<br>")
        elif run.find(WNS + "drawing") is not None:
            if sig_src:
                pieces.append(f'<img src="{sig_src}" alt="İmza" style="max-width:132px;max-height:57px;vertical-align:middle">')
        else:
            pieces.append(esc(_text_of(run)))
    return "".join(pieces).rstrip()


def _twips_px(value):
    """Word ölçüsü (twips, 1/1440 düym) → ekran pikseli."""
    try:
        return round(int(value) / 1440 * 96)
    except (TypeError, ValueError):
        return 0


def application_preview_html(data):
    """Word faylını ekranda kağız kimi göstərmək üçün sadə HTML önizləməsi (Arial)."""
    root = _parse_docx_xml(_docx_part(data))
    body = root.find(WNS + "body")
    try:
        sig_src = "data:image/png;base64," + base64.b64encode(_docx_part(data, SIGNATURE_PART)).decode("ascii")
    except KeyError:
        sig_src = ""
    align_css = {"center": "center", "right": "right", "end": "right",
                 "both": "justify", "left": "left", "start": "left"}
    parts = []
    for child in list(body):
        if child.tag == WNS + "p":
            text = _text_of(child).rstrip()
            if not text.strip():
                parts.append('<div style="height:10px"></div>')
                continue
            inline = _paragraph_inline_html(child, sig_src)
            jc = child.find(WNS + "pPr/" + WNS + "jc")
            align = align_css.get(jc.get(WNS + "val") if jc is not None else "", "left")
            runs = [r for r in child.findall(WNS + "r") if _text_of(r).strip()]
            weight = "700" if all(_is_bold(r) for r in runs) else "400"
            ppr = child.find(WNS + "pPr")
            ind = ppr.find(WNS + "ind") if ppr is not None else None
            indent = ""
            if ind is not None:
                left_px = _twips_px(ind.get(WNS + "left"))
                right_px = _twips_px(ind.get(WNS + "right"))
                indent = f"margin-left:{left_px}px;margin-right:{right_px}px;"
            border = ""
            if ppr is not None and ppr.find(WNS + "pBdr/" + WNS + "bottom") is not None:
                border = "border-bottom:1px solid #111827;padding-bottom:2px;"
            parts.append(
                f'<p style="margin:0 0 6px;text-align:{align};font-weight:{weight};{indent}{border}'
                f'white-space:pre-wrap">{inline}</p>'
            )
        elif child.tag == WNS + "tbl":
            rows_html = "".join(
                "<tr>" + "".join(
                    '<td style="border:1px solid #6b7280;padding:6px 8px;vertical-align:top">'
                    + esc(_cell_text(cell)) + "</td>"
                    for cell in row.findall(WNS + "tc")
                ) + "</tr>"
                for row in child.findall(WNS + "tr")
            )
            parts.append(
                '<table style="width:100%;border-collapse:collapse;margin:10px 0;font-size:14px">'
                f"{rows_html}</table>"
            )
    footer_html = "".join(
        f'<p style="margin:0;text-align:center;font-style:italic;font-size:13px">{esc(footer)}</p>'
        for footer in _footer_texts(data)
    )
    # A4 şaquli vərəq: en 210 mm, şablonun kənar boşluqları; qeyd vərəqin ən altında
    return (
        '<div class="doc-scroll"><div data-noi18n="1" class="doc-page" style="background:#ffffff;color:#111827;box-sizing:border-box;width:100%;max-width:210mm;'
        'min-height:297mm;margin:0 auto;padding:52px 44px 40px;border:1px solid #d1d5db;'
        'box-shadow:0 1px 4px rgba(0,0,0,.12);display:flex;flex-direction:column;'
        "font-family:Arial,Helvetica,sans-serif;font-size:15px;line-height:1.5\">"
        + "".join(parts)
        + ('<div style="margin-top:auto;padding-top:18px">' + footer_html + "</div>" if footer_html else "")
        + "</div></div>"
    )


def ensure_application_link(app):
    """Eyni FİN və tarixli fənnlər bir ərizə sənədi olur. Artıq yüklənibsə həmin link istifadə olunur."""
    batch = [
        a for a in db.list_applications(fin=app["fin"])
        if a["date"] == app["date"] and a["status"] != STATUS_CANCELLED
    ]
    if not any(a["row"] == app["row"] for a in batch):
        batch.append(app)
    existing = next((a["application_link"] for a in batch if a.get("application_link")), "")
    if existing:
        return existing
    return db.upload_application_doc(build_application_docx(batch), application_file_name(batch))


DOC_PREVIEW_NOTE = (
    "Ərizə hələ təsdiqlənməyib. Aşağıdakı önizləmə cari məlumatlardan hazırlanıb; "
    "tyutor təsdiqləyəndə Drive-a yüklənəcək."
)


def _application_doc_body(data, note, file_name):
    if note:
        st.info(note)
    st.markdown(application_preview_html(data), unsafe_allow_html=True)
    st.download_button(
        "Ərizəni yüklə",
        data,
        file_name=file_name,
        mime=db.DOCX_MIME,
        key=f"dl_{file_name}",
    )


def _receipt_dialog_body(receipt, key):
    receipt_panel(receipt, key=key)


application_doc_dialog = _make_dialog("📄 Elektron ərizə", _application_doc_body)
receipt_dialog = _make_dialog("🧾 Ödəniş qəbzi", _receipt_dialog_body)


def _document_dialog_body(receipt, key):
    receipt_panel(receipt, key=key, docs=True)


document_dialog = _make_dialog("📎 Müvafiq sənəd", _document_dialog_body)


def application_doc_button(items, key, label):
    """Ərizə həmişə açılır: təsdiqlənibsə Drive-dakı sənəd, təsdiqlənməyibsə cari məlumatlardan önizləmə.
    Sənəd yalnız düymə basılanda hazırlanır və pəncərədə açılır."""
    link = next((x["application_link"] for x in items if x.get("application_link")), "")
    if not st.button(label, key=f"docbtn_{key}"):
        return
    try:
        if link:
            data, _ = db.get_receipt(link)
            note = ""
        else:
            data, note = build_application_docx(items), DOC_PREVIEW_NOTE
    except Exception as e:
        st.error(f"Elektron ərizə açılmadı. Səbəb: {type(e).__name__}: {str(e)[:300]}")
        return
    application_doc_dialog(data, note, application_file_name(items))


SIGNATURE_PAD_HTML = r"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>İmza</title>
<style>
html, body { margin: 0; padding: 0; background: transparent; font-family: Arial, Helvetica, sans-serif; }
#box { position: relative; border: 2px dashed #9ca3af; border-radius: 12px; background: #ffffff; }
#pad { display: block; width: 100%; height: 200px; border-radius: 10px; touch-action: none; cursor: crosshair; }
#hint { position: absolute; left: 14px; top: 10px; color: #9ca3af; font-size: 14px; pointer-events: none; }
.bar { display: flex; gap: 10px; margin-top: 10px; }
button { padding: 9px 16px; border-radius: 8px; border: 1px solid #d1d5db; background: #ffffff; color: #111827; font-size: 14px; cursor: pointer; }
button.primary { background: #166534; border-color: #166534; color: #ffffff; }
#msg { margin-top: 8px; min-height: 16px; font-size: 13px; color: #b91c1c; }
</style></head>
<body>
<div id="box"><div id="hint">İmzanızı buraya çəkin</div><canvas id="pad"></canvas></div>
<div class="bar"><button id="clear" type="button">Təmizlə</button><button id="send" type="button" class="primary">İmzanı təsdiqlə</button></div>
<div id="msg"></div>
<script>
(function () {
  var canvas = document.getElementById("pad");
  var ctx = canvas.getContext("2d");
  var hint = document.getElementById("hint");
  var msg = document.getElementById("msg");
  var drawing = false, drawn = false, last = null, sizedWidth = 0;

  function send(type, data) {
    var payload = { isStreamlitMessage: true, type: type };
    for (var k in data) { payload[k] = data[k]; }
    window.parent.postMessage(payload, "*");
  }
  function frameHeight() {
    send("streamlit:setFrameHeight", { height: document.body.scrollHeight + 4 });
  }
  function resize() {
    var ratio = window.devicePixelRatio || 1;
    sizedWidth = canvas.clientWidth;
    canvas.width = Math.round(sizedWidth * ratio);
    canvas.height = Math.round(canvas.clientHeight * ratio);
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    ctx.lineWidth = 2.8; ctx.lineCap = "round"; ctx.lineJoin = "round"; ctx.strokeStyle = "#111827";
  }
  function point(e) {
    var r = canvas.getBoundingClientRect();
    var p = e.touches ? e.touches[0] : e;
    return { x: p.clientX - r.left, y: p.clientY - r.top };
  }
  function start(e) { e.preventDefault(); drawing = true; last = point(e); }
  function move(e) {
    if (!drawing) { return; }
    e.preventDefault();
    var p = point(e);
    ctx.beginPath(); ctx.moveTo(last.x, last.y); ctx.lineTo(p.x, p.y); ctx.stroke();
    last = p;
    if (!drawn) { drawn = true; hint.style.display = "none"; msg.textContent = ""; }
  }
  function end() { drawing = false; }
  // Boş kənarları kəsir: imza həmişə eyni ölçüdə sənədə düşsün (böyük və ya kiçik çəkilməsindən asılı olmayaraq)
  function inkPng() {
    var w = canvas.width, h = canvas.height;
    var px = ctx.getImageData(0, 0, w, h).data;
    var minX = w, minY = h, maxX = -1, maxY = -1;
    for (var y = 0; y < h; y++) {
      for (var x = 0; x < w; x++) {
        if (px[(y * w + x) * 4 + 3] > 0) {
          if (x < minX) { minX = x; }
          if (x > maxX) { maxX = x; }
          if (y < minY) { minY = y; }
          if (y > maxY) { maxY = y; }
        }
      }
    }
    if (maxX < 0) { return canvas.toDataURL("image/png"); }
    var pad = Math.round(8 * (window.devicePixelRatio || 1));
    minX = Math.max(0, minX - pad); minY = Math.max(0, minY - pad);
    maxX = Math.min(w - 1, maxX + pad); maxY = Math.min(h - 1, maxY + pad);
    var out = document.createElement("canvas");
    out.width = maxX - minX + 1; out.height = maxY - minY + 1;
    out.getContext("2d").drawImage(canvas, minX, minY, out.width, out.height, 0, 0, out.width, out.height);
    return out.toDataURL("image/png");
  }
  function clearPad() {
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    drawn = false; hint.style.display = "block";
  }

  canvas.addEventListener("mousedown", start);
  canvas.addEventListener("mousemove", move);
  window.addEventListener("mouseup", end);
  canvas.addEventListener("touchstart", start, { passive: false });
  canvas.addEventListener("touchmove", move, { passive: false });
  canvas.addEventListener("touchend", end);
  document.getElementById("clear").addEventListener("click", clearPad);
  document.getElementById("send").addEventListener("click", function () {
    if (!drawn) { msg.textContent = "Əvvəlcə imzanızı çəkin."; return; }
    send("streamlit:setComponentValue", { value: inkPng(), dataType: "json" });
  });

  window.addEventListener("message", function (event) {
    if (!event.data || event.data.type !== "streamlit:render") { return; }
    if (!drawn && canvas.clientWidth !== sizedWidth) { resize(); }
    frameHeight();
  });

  resize();
  send("streamlit:componentReady", { apiVersion: 1 });
  frameHeight();
})();
</script>
</body></html>
"""


def _signature_pad_component():
    """İmza pəncərəsi: hər dil üçün HTML müvəqqəti qovluğa yazılır və ayrı Streamlit komponenti kimi qeydiyyatdan keçir."""
    lang = ui_lang()
    if lang not in _SIGNATURE_PADS:
        name = f"muraciet_imza_pad_{lang}"
        folder = Path(tempfile.gettempdir()) / name
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "index.html").write_text(tr(SIGNATURE_PAD_HTML, deep=True), encoding="utf-8")
        _SIGNATURE_PADS[lang] = components.declare_component(name, path=str(folder))
    return _SIGNATURE_PADS[lang]


def signature_pad(key, default=None):
    """İmza sahəsi: aktiv dilin komponentini çağırır."""
    return _signature_pad_component()(key=key, default=default)


def _decode_signature(value):
    """Brauzerdən gələn PNG (data URL) → bayt. Yanlış dəyər olarsa None."""
    if not isinstance(value, str) or "," not in value:
        return None
    try:
        png = base64.b64decode(value.split(",", 1)[1])
    except (ValueError, TypeError):
        return None
    return png if png[:8] == b"\x89PNG\r\n\x1a\n" else None


def _student_conflict(student, records):
    """Təzə məlumatla yoxlayır: eyni fənn artıq müraciət olunubsa və ya 25% limiti dolubsa, boş olmayan mətn qaytarır."""
    fresh = [x for x in db.list_applications(fin=student["fin"]) if x["status"] != STATUS_CANCELLED]
    taken = {(x["subject"], x["semester"]) for x in fresh}
    if any((r["subject"], r["semester"]) in taken for r in records):
        return "Seçdiyiniz fənlərdən biri üçün artıq müraciət var (25% və ya Gəlmədi). Qaralamanı ləğv edib yenidən seçin."
    remaining = max(MAX_SUBJECTS - sum(1 for x in fresh if app_kind(x) == KIND_25), 0)
    if app_kind(records[0]) == KIND_25 and len(records) > remaining:
        return (f"25% müraciətində ən çox {remaining} fənn seçə bilərsiniz (kreditin cəmindən asılı deyil). "
                "Qaralamanı ləğv edib yenidən seçin.")
    return ""


def finish_student_draft(student, draft, signature):
    """İmzalı ərizəni Drive-a yükləyir (ərizə və qəbz eyni anda), sonra müraciətləri Sheet-ə yazır.
    Qaytarır: boş mətn — uğurlu; boş olmayan mətn — qəbul olunmayan səbəb."""
    records = draft["records"]
    problem = _student_conflict(student, records)
    if problem:
        return problem
    signed_at = datetime.now(BAKU).strftime("%d.%m.%Y %H:%M:%S")
    doc_bytes = build_application_docx(records, signature=signature)
    doc_name = application_file_name(records)
    receipt_bytes = draft["receipt"]
    receipt_link = ""
    with ThreadPoolExecutor(max_workers=2) as pool:
        doc_job = pool.submit(db.upload_application_doc, doc_bytes, doc_name)
        receipt_job = pool.submit(db.upload_receipt, receipt_bytes, draft["receipt_name"]) if receipt_bytes else None
        link = doc_job.result()
        if receipt_job is not None:
            receipt_link = receipt_job.result()
    for record in records:
        record["application_link"] = link
        record["signed_at"] = signed_at
    db.create_applications(records, receipt_link=receipt_link)
    return ""


def draft_panel(student):
    """Tələbə müraciət edəndən sonra: ilkin qaralama, 'Ərizəni imzala' düyməsi və imza çəkmə sahəsi."""
    draft = st.session_state["draft"]
    st.markdown('<div class="section">İlkin ərizə qaralaması</div>', unsafe_allow_html=True)
    st.info("Ərizə hələ qəbul edilməyib. Qaralamaya baxın, sonra **Ərizəni imzala** basıb imzanızı çəkin. "
            "İmzalandıqdan sonra müraciətiniz qəbul olunur.")
    st.markdown(application_preview_html(draft["doc"]), unsafe_allow_html=True)
    if st.button("✍️ Ərizəni imzala", key="draft_sign", type="primary"):
        draft["signing"] = True
    if draft["signing"]:
        st.write("İmzanızı aşağıdakı sahəyə çəkin, sonra **İmzanı təsdiqlə** basın.")
        png = _decode_signature(signature_pad(key=f"draft_pad_{draft['id']}", default=None))
        if png is not None:
            digest = hashlib.sha256(png).hexdigest()
            if draft["done"] != digest:
                draft["done"] = digest
                try:
                    problem = finish_student_draft(student, draft, png)
                except Exception as e:
                    st.error("Müraciət qəbul olunmadı. Səbəb:")
                    st.code(f"{type(e).__name__}: {str(e)[:800]}")
                    return
                if problem:
                    st.error(problem)
                    return
                st.session_state.pop("draft", None)
                st.session_state["celebrate"] = True
                st.rerun()
                return
    if st.button("Qaralamanı ləğv et", key="draft_cancel"):
        st.session_state.pop("draft", None)
        st.rerun()


def application_doc_preview(items, key):
    """Tələbə üçün ərizə düymə basmadan avtomatik göstərilir: təsdiqlənibsə Drive-dakı sənəd,
    təsdiqlənməyibsə cari məlumatlardan önizləmə. Xəta olsa səhifə çökmür, xəbərdarlıq göstərilir."""
    link = next((x["application_link"] for x in items if x.get("application_link")), "")
    try:
        if link:
            data, _ = db.get_receipt(link)
            note = ""
        else:
            data, note = build_application_docx(items), DOC_PREVIEW_NOTE
        html = application_preview_html(data)
    except Exception as e:
        st.warning(f"Elektron ərizə göstərilə bilmədi. Səbəb: {type(e).__name__}: {str(e)[:200]}")
        return
    with st.expander("📄 Elektron ərizə", expanded=True):
        if note:
            st.info(note)
        st.markdown(html, unsafe_allow_html=True)
        st.download_button(
            "Ərizəni yüklə",
            data,
            file_name=application_file_name(items),
            mime=db.DOCX_MIME,
            key=f"dl_inline_{key}",
        )


def student_documents(fin):
    """Tələbə üçün qəbz və elektron ərizə. Ərizə avtomatik göstərilir; qəbz düymə ilə açılır."""
    apps = [a for a in db.list_applications(fin=fin) if a["status"] != STATUS_CANCELLED]
    if not apps:
        return
    st.markdown('<div class="section">Qəbzlər və elektron ərizələr</div>', unsafe_allow_html=True)
    for n, items in enumerate(group_payments(apps), start=1):
        receipt = next((a["receipt"] for a in items if a["receipt"]), "")
        docs = is_relevant_docs(items)
        key = f"stu_{fin}_{min(a['row'] for a in items)}"
        with st.container(border=True):
            st.markdown(
                payment_header_html(n, items, items[0]["date"] or "—", receipt, docs=docs),
                unsafe_allow_html=True,
            )
            if receipt:
                if docs:
                    if st.button("📎 Müvafiq sənədə bax", key=f"rcpt_{key}"):
                        document_dialog(receipt, key)
                elif st.button("🧾 Qəbzə bax", key=f"rcpt_{key}"):
                    receipt_dialog(receipt, key)
            else:
                st.caption("Sənəd yüklənməyib." if docs else "Qəbz yüklənməyib.")
            application_doc_preview(items, key)
            signed = next((x["signed_at"] for x in items if x.get("signed_at")), "")
            if signed:
                st.caption(f"✅ Ərizə imzalanıb və qəbul edilib ({signed})")


def application_panels(student_fin, apps):
    """Müraciətlər ödənişlər üzrə qruplaşır. Eyni qəbzlə edilən fənlər bir kartda,
    qəbz isə bir dəfə göstərilir. Hər fənnin statusu ayrıca dəyişir."""
    if not apps:
        st.info("Bu tələbənin hələ müraciəti yoxdur.")
        return

    st.markdown(
        '<div class="section">Ödənişlər · fənnə klik edib statusa baxın</div>',
        unsafe_allow_html=True,
    )

    for n, items in enumerate(group_payments(apps), start=1):
        receipt = next((a["receipt"] for a in items if a["receipt"]), "")
        docs = is_relevant_docs(items)
        date_text = items[0]["date"] or "—"
        pay_key = f"{student_fin}_{min(a['row'] for a in items)}"

        with st.container(border=True):
            st.markdown(
                payment_header_html(n, items, date_text, receipt, docs=docs),
                unsafe_allow_html=True,
            )
            left, right = st.columns([1, 1], gap="large")
            with left:
                for i, a in enumerate(items):
                    label = (
                        f'{KIND_EMOJI[status_kind(a["status"])]}  {a["subject"]} · '
                        f'{a["semester"]} · {a["credits"]} kredit'
                    )
                    with st.expander(label, expanded=(n == 1 and i == 0)):
                        application_editor(a)
            with right:
                if receipt:
                    receipt_panel(receipt, key=pay_key, docs=docs)
                elif docs:
                    st.warning("Tyutor tərəfindən müvafiq sənəd yüklənmədi.")
                else:
                    st.warning("Tyutor tərəfindən qəbz yüklənmədi.")
                application_doc_button(items, pay_key, label="📄 Ərizəyə bax")


# ---------- Tyutor: tələbə paneli ----------

def student_detail(member, tutor, back_label=None, back_cb=None):
    """Tələbənin tam paneli: ödənişlər (qəbzlə birlikdə), yeni müraciət, parol."""
    s = member["student"]
    apps = member["apps"]

    if back_label:
        st.button(back_label, on_click=back_cb)

    st.markdown(
        '<div class="ex-card">'
        '<div class="ex-card-top">'
        '<div class="ex-avatar">🧑‍🎓</div>'
        f'<div><div class="ex-name">{esc(s["name"])}</div>'
        f'<div class="ex-fin">FİN: {esc(s["fin"])}</div></div></div>'
        '<div class="ex-chips">'
        f'<span class="ex-chip">🎯 {esc(s["specialty"])}</span>'
        f'<span class="ex-chip">📅 Kurs {esc(s["course"])}</span>'
        f'<span class="ex-chip">👥 Qrup {esc(s["group"])}</span>'
        f'<span class="ex-chip">🪙 {esc(s["payment_form"])}</span>'
        f'<span class="ex-chip">🌐 {esc(s["language"])}</span>'
        '</div>'
        f'<div class="pills left">{counts_html(apps)}</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    tab_apps, tab_new, tab_pw = st.tabs(["Müraciətlər", "25% və ya Gəlmədi imtahanı əlavə et", "Parol"])

    with tab_apps:
        application_panels(s["fin"], apps)
    with tab_new:
        tutor_apply_form(s, tutor)
    with tab_pw:
        password_block(s)

def student_row(group, m):
    """Qrupda tələbə: adı, FIN, ixtisas və müraciət sayğacı (müraciəti olmayanda 'Müraciət yoxdur')."""
    s = m["student"]
    with st.container(border=True):
        c1, c2 = st.columns([5, 1])
        c1.markdown(
            '<div class="ex-card-top">'
            '<div class="ex-avatar">🧑‍🎓</div>'
            f'<div><div class="ex-name">{esc(s["name"])}</div>'
            f'<div class="ex-fin">FİN: {esc(s["fin"])}</div></div></div>'
            '<div class="ex-chips">'
            f'<span class="ex-chip">🎯 {esc(s["specialty"])}</span>'
            f'<span class="ex-chip">📅 Kurs {esc(s["course"])}</span>'
            '</div>'
            f'<div class="pills left">{counts_html(m["apps"])}</div>',
            unsafe_allow_html=True,
        )
        c2.button(
            "Aç",
            key=f"open_{s['fin']}",
            on_click=open_student,
            args=(group, s["fin"]),
            type="primary",
            use_container_width=True,
        )

def group_view(group, members):
    # Yalnız müraciət edən tələbələr. Müraciəti olmayana qrup nömrəsi ilə axtarışdan müraciət əlavə olunur.
    applicants = sorted((m for m in members if m["apps"]), key=lambda m: m["student"]["name"].lower())
    title = group if group == UNGROUPED else f"Qrup {group}"

    st.button("← Qruplara qayıt", on_click=go_groups)
    st.markdown(
        f'<div class="section">{esc(title)} · {len(applicants)} müraciət edən tələbə</div>',
        unsafe_allow_html=True,
    )

    if not applicants:
        st.info("Bu qrupda müraciət edən tələbə yoxdur.")
        return

    for m in applicants:
        student_row(group, m)

    st.caption("Müraciəti olmayan tələbəyə müraciət əlavə etmək üçün 'Tələbə əlavə et' düyməsindən istifadə edin.")


def groups_overview(groups_map):
    st.markdown('<div class="section">Müraciət edən tələbələrin qrupları</div>', unsafe_allow_html=True)
    groups = sorted(groups_map, key=natural_key)
    for i in range(0, len(groups), 3):
        cols = st.columns(3)
        for idx, (col, g) in enumerate(zip(cols, groups[i:i + 3])):
            applicants = [m for m in groups_map[g] if m["apps"]]
            apps = [a for m in applicants for a in m["apps"]]
            title = g if g == UNGROUPED else f"Qrup {g}"
            grad = GROUP_GRADIENTS[(i + idx) % len(GROUP_GRADIENTS)]
            with col:
                st.markdown(
                    f'<div class="ex-group-head" style="background:{grad};">'
                    f'<span>{esc(title)}</span>'
                    f'<span class="ex-group-count">{len(applicants)} nəfər</span></div>',
                    unsafe_allow_html=True,
                )
                with st.container(border=True):
                    st.markdown(f'<div class="pills left">{counts_html(apps)}</div>', unsafe_allow_html=True)
                    st.button(
                        "Qrupu aç",
                        key=f"grp_{g}",
                        on_click=open_group,
                        args=(g,),
                        use_container_width=True,
                    )


def tutor_groups_mode(roster, tutor):
    """Yalnız müraciət edən tələbəsi olan qruplar. Excel yükləmə düyməsi də buradadır."""
    visible = {g: ms for g, ms in roster.items() if any(m["apps"] for m in ms)}
    if not visible:
        st.info(
            "Hələ müraciət edən tələbə yoxdur. "
            "Tələbə əlavə et düyməsi ilə tapıb müraciət əlavə edə bilərsiniz."
        )
        return

    group = st.session_state.get("t_group")
    fin = st.session_state.get("t_fin")
    if group not in visible:
        st.session_state.pop("t_group", None)
        st.session_state.pop("t_fin", None)
        group, fin = None, None

    if group is None:
        groups_overview(visible)
        return

    members = visible[group]
    if fin:
        member = next(
            (m for m in members if m["student"]["fin"].upper() == fin.upper()),
            None,
        )
        if member:
            student_detail(member, tutor, back_label="← Qrupa qayıt", back_cb=go_group)
            return
        st.session_state.pop("t_fin", None)

    group_view(group, members)


def toggle_add_panel():
    st.session_state["t_add_open"] = not st.session_state.get("t_add_open", False)


def tutor_add_student_panel(roster, tutor):
    """Tələbə əlavə et: bir axtarış yeri. Yazdıqca siyahı süzülür, Enter lazım deyil."""
    members = sorted(
        (m for ms in roster.values() for m in ms),
        key=lambda m: (natural_key(m["student"]["group"] or ""), m["student"]["name"].lower()),
    )
    labels = {
        m["student"]["fin"].upper(): f'{m["student"]["name"]} · Qrup {m["student"]["group"] or "—"} · {m["student"]["fin"]}'
        for m in members
    }

    st.markdown('<div class="section">Tələbə axtarışı</div>', unsafe_allow_html=True)
    pick = st.selectbox(
        "Tələbə",
        options=list(labels),
        index=None,
        format_func=lambda f: labels[f],
        placeholder="Qrup nömrəsi, FİN kodu və ya ad-soyad yazın",
        key="t_add_pick",
    )
    if not pick:
        st.caption("Qrup nömrəsi, FİN kodu və ya ad-soyadın bir hissəsini yazın. Siyahı yazdıqca süzülür.")
        return
    member = next(m for m in members if m["student"]["fin"].upper() == pick)
    student_detail(member, tutor)


# ---------- Tyutor: müraciət məlumatının Excel-ə yüklənməsi ----------

XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
# Tyutorun Excel-də gördüyü sütunlar (yalnız bunlar, bu sıra ilə)
EXCEL_KEYS = ("name", "specialty", "course", "group", "division", "payment_form", "subject",
              "semester", "credits", "exam_date", "entry_score", "exam_score", "result",
              "status", "kind", "exam_note")
NUMERIC_EXPORT_KEYS = ("entry_score", "credits")       # rəqəm kimi yazılır
EDITABLE_EXPORT_KEYS = ("entry_score", "exam_score")  # Excel-də yalnız bunlar əl ilə yazılır
REQUIRED_SHEET_KEYS = ("kind", "exam_note", "result", "status", "entry_score", "exam_score", "cancel_reason")


def sheets_ready():
    """sheets.py köhnədirsə (yeni sütun və ya funksiya yoxdursa) tətbiq aydın xəbər verir."""
    return (all(k in db.APP_COLS for k in REQUIRED_SHEET_KEYS)
            and hasattr(db, "queue_application_update")
            and hasattr(db, "upload_application_doc"))


def _xlsx_safe(value):
    """Excel-də düstur kimi açılmasın deyə təhlükəli əvvəlliyi neytrallaşdırır."""
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@"):
        return "'" + value
    return value


def application_export_rows(roster):
    """Yalnız təsdiqlənmiş müraciətlər (qrup və ad sırası ilə)."""
    rows = []
    for g in sorted(roster, key=natural_key):
        applicants = sorted((m for m in roster[g] if m["apps"]), key=lambda m: m["student"]["name"].lower())
        for m in applicants:
            s = m["student"]
            for a in m["apps"]:
                if a["status"] != STATUS_APPROVED:
                    continue
                rows.append({
                    "name": s["name"],
                    "specialty": s["specialty"],
                    "course": s["course"],
                    "group": s["group"],
                    "division": s["language"],
                    "payment_form": s["payment_form"],
                    "subject": a["subject"],
                    "semester": a["semester"],
                    "credits": a["credits"],
                    "exam_date": a["exam_date"],
                    "entry_score": a["entry_score"],
                    "exam_score": a["exam_score"],
                    "status": a["status"],
                    "kind": app_kind(a),
                })
    return rows


def excel_formulas(r, col):
    """Nəticə (cəm/hərf) və İmtahan qeydi düsturları. Qaydalar evaluate_exam ilə eynidir."""
    M = f"{col['entry_score']}{r}"   # giriş balı
    N = f"{col['exam_score']}{r}"    # imtahan balı və ya kod
    absent = f'ISNUMBER(SEARCH("{NOTE_ABSENT}",{N}))'
    viol = f'ISNUMBER(SEARCH("{NOTE_VIOLATION}",{N}))'
    flagged = f"OR({absent},{viol})"
    cut = f"AND(ISNUMBER({N}),{N}<{PASS_MIN_EXAM})"
    ok = f"AND(ISNUMBER({M}),ISNUMBER({N}))"
    total = f"ROUND({M}+{N},6)"
    pardon = f"IF({ok},IF(AND(NOT({flagged}),NOT({cut}),{total}=50),1,0),0)"
    passed = f"IF({ok},IF(AND(NOT({flagged}),NOT({cut}),{total}>=51),1,0),0)"
    grade = (f'IF({total}>=91,"A",IF({total}>=81,"B",IF({total}>=71,"C",'
             f'IF({total}>=61,"D",IF({total}>=51,"E","F")))))')
    result = (f'=IF({flagged},IF(ISNUMBER({M}),{M}&"/F","F"),'
              f'IF({cut},"F",IF({ok},{total}&"/"&{grade},"")))')
    note = (f'=MID(IF({absent},"{NOTE_SEP}{NOTE_ABSENT}","")'
            f'&IF({viol},"{NOTE_SEP}{NOTE_VIOLATION}","")'
            f'&IF({cut},"{NOTE_SEP}{NOTE_CUT}","")'
            f'&IF({pardon}=1,"{NOTE_SEP}{NOTE_PARDON}","")'
            f'&IF({passed}=1,"{NOTE_SEP}{NOTE_PASS}",""),4,500)')
    return result, note


def build_applications_xlsx(rows, password=None):
    from openpyxl.styles import Font, Protection
    from openpyxl.utils import get_column_letter
    from openpyxl.workbook.protection import WorkbookProtection
    from openpyxl.worksheet.datavalidation import DataValidation

    keys = list(EXCEL_KEYS)
    headers = [db.APP_COLS[k] for k in keys]
    col = {k: get_column_letter(i + 1) for i, k in enumerate(keys)}

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Müraciətlər"
    ws.append(headers)
    for cell in ws[1]:
        cell.font = Font(bold=True)

    for r, values in enumerate(rows, start=2):
        res_formula, note_formula = excel_formulas(r, col)
        line = []
        for k in keys:
            if k == "result":
                line.append(res_formula)
            elif k == "exam_note":
                line.append(note_formula)
            elif k in NUMERIC_EXPORT_KEYS:
                n = to_number(values.get(k, ""))
                line.append(n if n is not None else "")
            elif k == "exam_score":
                raw = values.get(k, "")
                n = to_number(raw)
                line.append(n if n is not None else _xlsx_safe(raw))
            else:
                line.append(_xlsx_safe(values.get(k, "")))
        ws.append(line)

    last = max(len(rows) + 1, 2)
    ws.freeze_panes = "A2"
    for i in range(1, len(headers) + 1):
        ws.column_dimensions[get_column_letter(i)].width = 22

    ent, exm = col["entry_score"], col["exam_score"]
    dv_entry = DataValidation(type="decimal", operator="between", formula1="0", formula2=str(MAX_SCORE),
                              allow_blank=True, showErrorMessage=True,
                              errorTitle="Yanlış dəyər",
                              error=f"Giriş balı 0-dan {MAX_SCORE}-yə qədər rəqəm olmalıdır.")
    ws.add_data_validation(dv_entry)
    dv_entry.add(f"{ent}2:{ent}{last}")

    # İmtahan balı: siyahıdan 0–50 və ya 'Gəlmədi' / 'i/q pozub' seçmək olar; rəqəm də yazmaq olar
    choices = wb.create_sheet("Siyahi")
    exam_items = list(range(0, MAX_SCORE + 1)) + [NOTE_ABSENT, NOTE_VIOLATION]
    for i, item in enumerate(exam_items, start=1):
        choices.cell(row=i, column=1, value=item)
    choices.sheet_state = "hidden"
    dv_exam = DataValidation(
        type="list",
        formula1=f"Siyahi!$A$1:$A${len(exam_items)}",
        allow_blank=True,
        showErrorMessage=True,
        errorTitle="Yanlış dəyər",
        error=(f"İmtahan balı 0-dan {MAX_SCORE}-yə qədər tam rəqəm olmalıdır, "
               f"ya da '{NOTE_ABSENT}' və ya '{NOTE_VIOLATION}' seçin."),
        showInputMessage=True,
        promptTitle="İmtahan balı",
        prompt=f"0-dan {MAX_SCORE}-yə qədər bal yazın və ya siyahıdan '{NOTE_ABSENT}' / '{NOTE_VIOLATION}' seçin.",
    )
    ws.add_data_validation(dv_exam)
    dv_exam.add(f"{exm}2:{exm}{last}")

    # Yalnız giriş və imtahan balı əl ilə yazılır; Nəticə və İmtahan qeydi qorunur
    for r in range(2, last + 1):
        for k in EDITABLE_EXPORT_KEYS:
            ws[f"{col[k]}{r}"].protection = Protection(locked=False)
    # Parol verilməyibsə təsadüfi parol qoyulur: heç kim (tyutor da) qorunmanı bir kliklə aça bilmir.
    # Parol Streamlit secrets-də 'excel_password' ilə sabit təyin oluna bilər.
    password = password or secrets.token_urlsafe(16)
    ws.protection.sheet = True
    ws.protection.formatColumns = False
    ws.protection.set_password(password)
    choices.protection.sheet = True
    choices.protection.set_password(password)
    wb.security = WorkbookProtection(lockStructure=True)
    wb.security.set_workbook_password(password)

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _excel_password():
    """İstəyə bağlı: Streamlit secrets-də 'excel_password' varsa, qoruma parollu olur."""
    try:
        return str(st.secrets["excel_password"])
    except Exception:
        return None


def export_button(roster, tutor):
    if openpyxl is None:
        st.caption("Excel yükləmək üçün requirements.txt faylında 'openpyxl' olmalıdır.")
        return
    rows = application_export_rows(roster)
    title = " ".join(p for p in [tutor["name"], "sessiya", "imtahanı"] if p)
    st.download_button(
        f"⬇️ Müraciətləri Excel-ə yüklə ({len(rows)} təsdiqlənmiş sətir)",
        build_applications_xlsx(rows, password=_excel_password()),
        file_name=safe_filename(title) + ".xlsx",
        mime=XLSX_MIME,
        key="t_xlsx_export",
    )


def apply_write_errors(rows=None):
    """Arxa planda yazma xətaları: ekranı əvvəlki dəyərlərə qaytarır və səbəbi göstərir.
    rows verilsə yalnız cari tyutorun tələbələrinin sətirləri götürülür (başqa tyutorun xətası görünmür)."""
    errors = db.pop_all_write_errors() if rows is None else db.pop_write_errors(rows)
    for row, (label, message) in errors.items():
        st.session_state[f"ver_{row}"] = st.session_state.get(f"ver_{row}", 0) + 1
        st.error(f"Saxlanmadı: {label}. Səbəb: {message}. Ekran əvvəlki dəyərlərə qaytarıldı.")


@st.fragment(run_every=2)
def write_watch():
    """Yalnız cari tyutorun tələbələrinin yazma xətası olanda səhifəni yeniləyir."""
    if db.has_write_errors(st.session_state.get("t_own_rows", set())):
        st.rerun()


def tutor_page(tutor_name):
    tutor = find_tutor(tutor_name)
    if tutor is None:
        st.error("Tyutor məlumatı tapılmadı. Tutorlar cədvəlini yoxlayın.")
        return

    tyutor_hero(tutor_name)
    roster = build_roster(tutor_name)
    own_rows = {a["row"] for ms in roster.values() for m in ms for a in m["apps"]}
    st.session_state["t_own_rows"] = own_rows
    apply_write_errors(own_rows)
    write_watch()

    flash = st.session_state.pop("flash", None)
    if flash:
        st.success(flash)

    tutor_info_cards(tutor)

    members = [m for ms in roster.values() for m in ms]
    if not members:
        st.info("Sizin tələbələrinizə aid məlumat tapılmadı.")
        return

    all_apps = [a for m in members for a in m["apps"]]
    stat_tiles([
        (len(members), "Tələbə"),
        (sum(1 for m in members if m["apps"]), "Müraciət edən"),
        (sum(1 for a in all_apps if status_kind(a["status"]) == "wait"), "Gözləyir"),
        (sum(1 for a in all_apps if a["status"] == STATUS_APPROVED), "Təsdiqlənmiş"),
    ])

    # Excel yükləmə və tələbə əlavə et: yan-yana
    c_xlsx, c_add = st.columns(2)
    with c_xlsx:
        export_button(roster, tutor)
    with c_add:
        opened = st.session_state.get("t_add_open", False)
        st.button(
            "✕ Axtarışı bağla" if opened else "➕ Tələbə əlavə et",
            key="t_add_toggle",
            on_click=toggle_add_panel,
            use_container_width=True,
        )
    if st.session_state.get("t_add_open", False):
        tutor_add_student_panel(roster, tutor)

    # Müraciət edən tələbələrin qrupları
    st.markdown('<div class="custom-divider"></div>', unsafe_allow_html=True)
    tutor_groups_mode(roster, tutor)


# ---------- Əsas axın ----------

# ---------- Ərizə şablonu ----------
# 25_faiz_ərizə_forması.docx faylının base64 kodu. Şablon tətbiqin içində saxlanılır ki, ayrıca fayl yüklənməsin.
APPLICATION_TEMPLATE_B64 = (
    "UEsDBBQABgAIAAAAIQDfpNJsWgEAACAFAAATAAgCW0NvbnRlbnRfVHlwZXNdLnhtbCCiBAIooAACAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAC0lMtuwjAQ"
    "RfeV+g+Rt1Vi6KKqKgKLPpYtUukHGHsCVv2Sx7z+vhMCUVUBkQpsIiUz994zVsaD0dqabAkRtXcl6xc9loGTXmk3K9nX5C1/"
    "ZBkm4ZQw3kHJNoBsNLy9GUw2ATAjtcOSzVMKT5yjnIMVWPgAjiqVj1Ykeo0zHoT8FjPg973eA5feJXApT7UHGw5eoBILk7LX"
    "NX1uSCIYZNlz01hnlUyEYLQUiep86dSflHyXUJBy24NzHfCOGhg/mFBXjgfsdB90NFEryMYipndhqYuvfFRcebmwpCxO2xzg"
    "9FWlJbT62i1ELwGRztyaoq1Yod2e/ygHpo0BvDxF49sdDymR4BoAO+dOhBVMP69G8cu8E6Si3ImYGrg8RmvdCZFoA6F59s/m"
    "2NqciqTOcfQBaaPjP8ber2ytzmngADHp039dm0jWZ88H9W2gQB3I5tv7bfgDAAD//wMAUEsDBBQABgAIAAAAIQAekRq37wAA"
    "AE4CAAALAAgCX3JlbHMvLnJlbHMgogQCKKAAAgAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAArJLBasMwDEDvg/2D0b1R2sEYo04vY9DbGNkHCFtJTBPb2GrX"
    "/v082NgCXelhR8vS05PQenOcRnXglF3wGpZVDYq9Cdb5XsNb+7x4AJWFvKUxeNZw4gyb5vZm/cojSSnKg4tZFYrPGgaR+IiY"
    "zcAT5SpE9uWnC2kiKc/UYySzo55xVdf3mH4zoJkx1dZqSFt7B6o9Rb6GHbrOGX4KZj+xlzMtkI/C3rJdxFTqk7gyjWop9Swa"
    "bDAvJZyRYqwKGvC80ep6o7+nxYmFLAmhCYkv+3xmXBJa/ueK5hk/Nu8hWbRf4W8bnF1B8wEAAP//AwBQSwMEFAAGAAgAAAAh"
    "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"
    "Ahc9yKyZt4cNly0v56bf+VMWg1wTE8NNQvDUhrF9uBwvQ5gburUVVTfte+/oCwrI+tWZ3lvLzLhyPLd+F7N8+LU+juhDfvnX"
    "EloUilxhFuGK92AXTXYsRzP1J7vM26UDAxa+3I68ueXmcgYSpHAPBlI7WtORrXufE349BhrEMOxkswOhcjYSDH0fNmqqsq4L"
    "ez/ZaMZGz0nM5wVd5K8KIn5JC3y2c4RwqOum/hm+Kt051qyt6Bwdx5Tl+hMJL/iPskFUL+0ab9W9bliO7djtL6T7DWZSuX7v"
    "0A/dzmQtxYA5+Jcapj24NpYy/q3a0IxaS261+JynoA3FUmTZrDkltaGpuqPzJcvH1MZofiEgk2IprJJNaoqwaVoxFPnZi2GA"
    "mMRQdH3pB6vHRWtQumK365ptfMbndozSZV1zlI465zpPlM4O1QendLXVMXTF4lp+ovSK3rK1lvXFZnhbRulKvWZqSnuObDSl"
    "1pQdXeA8UfpqSueXdMV2zs+apqM59UfYvMzkn9/tOiYBTqRXeCQd0QCFHGS677UkM9sBW5LD98Lmk+e4Tl2i4DRtuRcv9A+K"
    "3K412xtsZWYL+6pR16ZnqO+6G1YzvvRu2O4YFvwf8a4vDZEvLvp8L1yqAWWOAy93XMWGvlizag8f5qDldP8AdfN28I0ZXiqi"
    "CfdF6NQyrs9e3SUrrOYH1dEU23mMjfE/tJoVRddaijL3E5UtUfNah1B2UPlmq23qVvsRRgxPyl8kmI6ptFWTr2I8Kf+xlV/r"
    "yLYOqppVvmwbtuw0+UxtO5S/HWcDP3NcdGvGkOs7ye0Dsfv6HOcHh/lGGQnO+W9nGjOjvNG6P/ra5SHt8sbmSWXPuW+VBkqf"
    "h2/7eMBimrqBz3+v2JV6fPuUejM6Ws5YstVsKu02nyUWGKumtmRNU3kPviOMtdWdxROFLfkco5ic/bE4Szb3FXVflVVDUqyv"
    "qOWzPTkO996+mWephiI3VOMPZW3xKUHBqgwj9ro+v1Ot1A1bt/l6zIYUXFDoEwU/UfDip4Rv6lrH7MCUZtY3ZdVRbH4suOib"
    "sqNbHb7gsuCbxche3aylEiXYZa9nqGK2qjeQPz/kOHnDFc13kRSL/20uMBncG/V0u9GlHtScbd1EJz8ijs5oxF+vpYvv6bJ4"
    "XbQ8O/k9zU3/fohiyuIUex8jD8MQ05QFeI9SVng8GTLxmB3Cjk5eDYPjcYQhK2Eo5jhpjkt97giZWkw1K+BRlx8x5rWSEL8m"
    "zIWWqOkx5mquHHGb/rGW6vRP9x3+HwAA//8DAFBLAwQUAAYACAAAACEA1mSzUfQAAAAxAwAAHAAIAXdvcmQvX3JlbHMvZG9j"
    "dW1lbnQueG1sLnJlbHMgogQBKKAAAQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAACskstqwzAQRfeF"
    "/oOYfS07fVBC5GxKIdvW/QBFHj+oLAnN9OG/r0hJ69BguvByrphzz4A228/BineM1HunoMhyEOiMr3vXKnipHq/uQRBrV2vr"
    "HSoYkWBbXl5sntBqTkvU9YFEojhS0DGHtZRkOhw0ZT6gSy+Nj4PmNMZWBm1edYtyled3Mk4ZUJ4wxa5WEHf1NYhqDPgftm+a"
    "3uCDN28DOj5TIT9w/4zM6ThKWB1bZAWTMEtEkOdFVkuK0B+LYzKnUCyqwKPFqcBhnqu/XbKe0y7+th/G77CYc7hZ0qHxjiu9"
    "txOPn+goIU8+evkFAAD//wMAUEsDBBQABgAIAAAAIQArU3v71QYAAM8gAAAVAAAAd29yZC90aGVtZS90aGVtZTEueG1s7FnN"
    "ixs3FL8X+j+IuTsej7+XeIM/s012kyXrpOSoteUZrTWjQZJ314RASU69FApp6aXQWw+lNKWBhl566X+ykNCmf0Qlje0Z2Zpu"
    "PjY0lF3DeiT93tNP7z09PWuuXjsNCThGjGMatZzSFdcBKBrRMY78lnN3OCg0HMAFjMaQ0Ai1nDnizrXtjz+6CrdEgEIEpHzE"
    "t2DLCYSIt4pFPpLdkF+hMYrk2ISyEArZZH5xzOCJ1BuSoue6tWIIceSACIZS7e3JBI8QGCrRP352tpfq+0T+iwRXHSPCDpRy"
    "ZMho7HhaUl98zruEgWNIWo6caUxPhuhUOIBALuRAy3H1n1PcvlpcCRGRI5uRG+i/hdxCYDz1tBzzD1eCbt9rVEor/RpAxCau"
    "31CflT4NgKORXGnCJYstVWtuw1tgM6Dk0aK7WS+VTXxGf3lTf7PW8SoGXoOSx8rmGgfNfq9q4DUoeaxu4Nuu12mWDbwGJY+1"
    "DXyl3657fQOvQQHB0XQTXas3GrUFegWZULJjhTdrNbfeW8BTVDETXYl8JPJiLYRHlA0kQDsXChwBMY/RBI4krh0LykEP85jA"
    "uQNiGFEuu12vVJKBV3G91UdbHG4hmJFOukZ8o0vxAXzEcCxazg2p1clAXjx/fvbo2dmjX88ePz579BPYxX4gLHI7MPKzcq++"
    "//Lvbz8Df/3y3asnX9nxPIt/+ePnL3/7/d/UC4PW109fPnv64psv/vzhiQXeZvAwCx/iEHFwC52AOzSUC7RMgA7Zm0kMA4iz"
    "Eu3I5zCCSsaC7ovAQN+aQwItuA4y7XiPyXRhA16fHRmEDwI2E9gCvBmEBnCPUtKhzLqmm2qurBVmkW+fnM2yuDsQHtvm7q55"
    "uT+LZdxjm8pugAya+0S6HPooQgKoMTpFyCJ2H2PDrnt4xCinEwHuY9CB2GqSIT40oikV2sGh9MvcRlD627DN3j3QocSmvoeO"
    "TaTcG5DYVCJimPE6nAkYWhnDkGSRu1AENpIHczYyDM6F9LSPCAX9MeLcJnObzQ26N6HMW1a375F5aCKZwFMbchdSmkX26LQb"
    "wDC2csZRkMV+wqcyRCHYp8JKgpo7RLWlH2CU6+57GBnuPn9v35VpyB4gamTGbFsCUXM/zskEIpvyNguNFNtm2BodnZlvhPYu"
    "QgSewDFC4O4nNjyNDZunpG8EMqvsIJttbkAzVlU7QlxVS6e2RLyLuRGyB8inOXz25muJZw6jELI8zbemZsj0D5ncjLZ4JaOp"
    "kUoxU5vWTuI2D4315WrdD6ARVqrN7fE6Z4b/XmePSZmjt5BBbywjE/tr22YIiTFBGjBDiMGuLd1KEcP9qYjaTlpsZpWbmJs2"
    "dUNxregJcXROBfTfVD4WiYupeezAd6l28hLKeo2Th1uvbLqUjfGHX9j04CzaR/IssUAv65rLuuZ/X9fk7efLauaymrmsZuwi"
    "76GaSQsYfQ20vOzRWsLcm58JJuRAzAna5br04XLvjweyUze00OqiKQ7k42I6A+czqJ8Bo+JTLIKDAMZympKewecL1T4HMeWy"
    "fNLdVt1qgMzCPTpe3OOpOkvfbUoBKNJ+t7rql6WaSHpr9fQidKVet3x92bokoGTfhERmMpNE2UKivuw8h4Re2YWwaFpYNJT6"
    "XBb6a+EVeTgBqC7Gq5WEkQw3GdJj5adEfundC/d0njHNZXuW5TUV14vxtEEiE24miUwYBvLwWO++YF83U5ca9JQpNmnUG+/D"
    "1yqJrOUGEpktcCL3XLkq1Yxg3HIm8meTfAxjqY+rTAWJH7WckVgY+m0yS8y46EEeJDA9lKw/xAIxQHAoYz3rBhKl3EpeXa3x"
    "AyXXdD88y+mvrJPRZIJGIqcnbcqxRIl19B3BqkFnkvRBMD4Bh2TG7kBpqGq9pAw4xlysrDnGLBPcqRXX0tViKxpvgNItCkkc"
    "wMWJkk3mCVw/r+hk1qGZrq/KbC8Wc+grJ73zqXu+kBrIJM2cA0Sdmvb88f4O+QyrNO8brJLUvZ7rmstcl3dKvPuBkKGWTmZQ"
    "U4wt1NJek9oFFgSZ6VahmXdGXPRpsB616oBY1pW6tfFymx4eycjvyWp1RgTXVOWvFga7y9eSSSbQvcvscirAjOGW88Cttitd"
    "r9otuI1qv1ApV9xCo9ouF9rVarnUr5bcXsd7KI0igrBUTeYeyB/7ZL54e6/7N97gh8tS+8qIhkWq6+CiFtZv8Eue9Q2+GncA"
    "lpZ5UPMGzXKzUys0y+1BodLrNArNbq1T6NW69d6g1602moOHDjjW4Eq73K3U+o1CrdTtFio1V9FvNAv1iue1K/V2o19pP1zY"
    "Wq58+b00r+a1/Q8AAAD//wMAUEsDBBQABgAIAAAAIQCyLDM+sgQAAAgOAAARAAAAd29yZC9zZXR0aW5ncy54bWy0V9tu4zYQ"
    "fS/QfzD8XMe6+iKss/AlarKIu0WcokDfKImyiZCiQFJxvIv+e4eUaNmNuohT5CWm5sycGQ5nhsynzy+M9p6xkIQXs7575fR7"
    "uEh5RortrP/HYzyY9HtSoSJDlBd41j9g2f98/fNPn/aRxEqBmuwBRSEjls76O6XKaDiU6Q4zJK94iQsAcy4YUvAptkOGxFNV"
    "DlLOSqRIQihRh6HnOKN+Q8Nn/UoUUUMxYCQVXPJcaZOI5zlJcfNjLcRb/NYmK55WDBfKeBwKTCEGXsgdKaVlY+9lA3BnSZ5/"
    "tIlnRq3e3nXesN09F9nR4i3haYNS8BRLCQfEqA2QFK3j4BXR0fcV+G62aKjA3HXM6jTy8DIC7xXBKMUvl3FMGo4hWJ7ykOwy"
    "ntGRh7SJdUfvC+aEIKsuovB8G4f+0eYnXDJT2e4yOntGQ22LFNoheazImjGnlzEGJ4x1gVGePp1y4suSFh4JD6w9Q/k6rI6q"
    "rqF7kggk6pnRlDRLo7ttwQVKKIQDpd2D6uyZ6PRfOGT9Y5b4xch1bptFTvUCUn8NI+0b56y3j0osUuhrmIeO0x9qALqJ5xuF"
    "FDBGW4EYzLFZP6UYFbVChnNUUfWIko3iJSg9I9jU2Gvsd4dyhwszbf6COWrxwAtrPN0hgVKFxaZEKfTskhdKcGr1Mv4bV0uY"
    "mQJaurEwE7RdbeppDBYFYpCGswm75hmMy31UCfL289IGxrtrg+x0xOH2ECTDjzr9G3WgOIbgN+QbnhfZl0oqAoxm5/8jgh8F"
    "AHkFz1+hYB4PJY4xUhWk6YOcmZOIKSnXRAgu7ooMCuXDnJE8xwIcECi8NZQXEXxv8nyLUQaX9gf5rST+E5ShX/1HKMunBVeK"
    "s9u2ht/v1/TD8LR84emRSbt44FwdVZ1gPva9ZR2pRlvEWYTTOO5C3Pko9KadyMJ1vEkXAm24COedSOj4884I/ju2ke97N34n"
    "Mh4t/aaZzpHxKvBvOvczXYwDf9WFzL2R6zfz5RxZLoLQ69zPMg4mq87YVmNn7nudyNQPbjp3Gse+Fy+aE23OkUX6IfS7sCs9"
    "DHqstlgilgiCemv9VBpqjUQ8LUhh8QTDvMenyKZKLDgY1IBkiNIYytICJgUsyogsVzg3a7pGYtvyNhqiUwqT+8uRS499LH4V"
    "vCprdC9QWTe5VXGDoLEkhbonzMpllWysVQE31AlUFdnXZ2Hy1KZnHyloGjMs75FpPqOrxODxQbdLQjJoMCQGm+YkUyo2us/w"
    "GpVl3a7J1p31KdnulKtNFHxl8MA2H8nWazDPYF6NmQ+U6o2CdrNoZZ6Vnej5Vua3ssDKglYWWlnYykZWNtIyuAaxoKR4gslh"
    "l1qec0r5Hme3Lf5KVCdB7lCJV/VlC9XGa0Fz+8rec4Rf4N7GGVHwf0tJMoZe9DXujbR5o03RgVfqTFdjWrk8Z9CvqGZWDs+M"
    "TcX/Kxb9CEgJVOfmwJL27v6lDpwSCXO2hGtecXGOuUGU8fROv1KCpsamnnsTekENh+Z5oMwohnN/wPkCSZw1mDUNa9Pvq/Bm"
    "OQ2CcHCzXI0HQTz3B1N3vBrE7mTqLMPpZLFw/m561v4Ld/0PAAAA//8DAFBLAwQUAAYACAAAACEAziy5x48QAAD2sQAADwAA"
    "AHdvcmQvc3R5bGVzLnhtbORdXXObSBZ936r9D5Sfdh88tiVZclzjmbKdeJNaJ+MZOztV+9aClsUYgRZQHM+v3/4CgS6NuM2N"
    "I3sqVbEEuoemzzmX/gD6x5+/LiLvC0+zMInP9o5+ONzzeOwnQRjfn+19vrvaP9nzspzFAYuSmJ/tPfFs7+ef/v63Hx9Ps/wp"
    "4pknAOLsdOGf7c3zfHl6cJD5c75g2Q/Jksdi5yxJFywXX9P7gwVLH1bLfT9ZLFkeTsMozJ8OBoeH4z0Dk3ZBSWaz0OdvE3+1"
    "4HGu4g9SHgnEJM7m4TIr0B67oD0mabBME59nmTjpRaTxFiyMS5ijEQBahH6aZMks/0GcjCmRghLhR4fq0yJaAxzjAAYAYOzz"
    "rziME4NxICKrOGGAwxmXOGFQwXErTAUgWKEgBsOiHPKPDK9gZUEezHFwBUcHMpblbM6yeR1xFuEQRxVELbAo8R+qmBxXaccl"
    "4NNCcrjwTz/cx0nKppFAEqr0hLA8BSz/F/zIP+oj/6q2y2oxH2aR/CBq7Sdh3SDx3/IZW0V5Jr+mN6n5ar6pP1dJnGfe4ynL"
    "/DC8E+UVB12E4vjvz+Ms3BN7OMvy8yxkjTvn8kPjHj/LK5svwiDcO5BHzP4UO78wUe2DUbHlUpagti1i8X2xjcf7n2+rJals"
    "mgrcsz2W7t+eq8Cj0WkU3rN8lYqkJb8pBJ3b0uBSnCz/mq9YJH98YGpB/63UzXLzmyrlkvmhKhSb5VyksKPxoSxBFMqMOZic"
    "FF9+W0ni2CpPzEEUgP5bwh4AekRmE3nuVqdbsZfProWweHCbix1ne+pYYuPnDzdpmKQipZ7tvXljNt7yRfg+DAIeV34Yz8OA"
    "/z7n8eeMB+vtv14p1ZoNfrKKxefhZKwkE2XBu68+X8okK/bGTBL4SQZE8tercH1wFf6/AuzI0NYUP+dMXmm8o00IVXwUxEBG"
    "ZJWzbcZcbZy7+hXqQMPnOtDouQ50/FwHGj/XgSbPdSBl7ec4kIL5lgcK40BcNNTv4WEA6jYcixvROBazoXEsXkLjWKyCxrE4"
    "AY1jEToax6JjNI5FpgicPPFtKqyIfWhRezvu9muEG+72S4Ib7vYrgBvu9oTvhrs9v7vhbk/nbrjbs7cb7vZkjcfVTS3vg7BZ"
    "nPd22SxJ8jjJuScbvb3RWCywVPebBk9e9HhKcpIEMDqzmQtxbzSfqe/bFaJM6n49z2Uv0Utm3iy8l12e3gXn8RceJUvusSAQ"
    "eISAKRedMkuNuGg65TOe8tjnlMKmA5U9QS9eLaYE2lyyezIsHgfE1VcgkiSFUtCi/zyXJgkJRL1gfpr0L1rCyPLDdZj1rysJ"
    "4l2soogTYX2ikZjC6t83UDD9uwYKpn/PQMH07xhUOKOqIoNGVFMGjajCDBpRvWl9UtWbQSOqN4NGVG8GrX+93YV5pFJ8tdVx"
    "1H3s7jJK5IRJ73LchvexGpXtjWTGTL0blrL7lC3nnhzCboatnjP2OBdJ8OTdUVzTSiSqdr2SiBzLDuNV/wqtoVGZq8QjsleJ"
    "R2SwEq+/xT6KZrJsoL2n6c/crqZ5o2kVUifT3rJopRu0/d3G8v4KWxvgKkwzMhs0wxIo+JNszko6KTLfupT9C7bG6m+rzaxE"
    "WjwDSVBKObtKk4bfPy15KrplD72RrpIoSh55QId4m6eJ1lrV8gNFSSfLv1ss5ywLVV+pBtH9Ul/cauF9ZMveJ3QTsTCm4e3d"
    "/oKFkUfXgnh/9/Hau0uWspspK4YG8CLJ82RBhmlGAv/xO5/+k6aA56ITHD8Rne050fCQArsMCS4yGikJiJBEMzOMQ5JrqML7"
    "N3+aJiwNaNBuUq5vPsk5EeItWyx1o4PAWyIvPor8Q9AaUnj/YWkox4WoTHVHAlYZNsxW0z+43z/VfUo8kpGhX1a5Gn9UTV0V"
    "TQfXv5lQg+vfRFBsisuD1C/Bydbg+p9sDY7qZC8jlmWhdQrVGY/qdAs86vPt3/kzeEmUpLNVRFeBBSBZDRaAZFWYRKtFnFGe"
    "scIjPGGFR32+hJJReARDcgrvX2kYkJGhwKiYUGBUNCgwKg4UGCkB/e/QqYD1v02nAtb/Xh0NRtQEqIBR6Yz08k80y1MBo9KZ"
    "AqPSmQKj0pkCo9LZ8K3HZzPRCKa7xFQgqTRXgaS70MQ5XyyTlKVPRJDvIn7PCAZINdpNmszkYy9JrG/iJoCUY9QRYWNbw1GR"
    "/DufkhVNYlGWi2BElEVRkhCNra0vOCqyfu/atjD12EfvItxEzOfzJAp4ajkne6zoL9/qxzI2i6+K0WnY8zq8n+fe7bwc7a/C"
    "jA+3RhYd9lrY9gM21fl40BL2kQfhalEUFD5MMR52D1aKrgUXj920BK9bErXI446R8Jjj7ZHrVnItctIxEh7zpGOk8mktss0P"
    "b1n60CiESZt+yj6eRXyTNhWVwY2HbRNSGdkkwUmbimpW8c59X84WQHa6ecYe38089niMi+woGDvZUTr7yg7RZrDf+JdQXtkx"
    "SVMdr7x7AuR91YjulDl/XSV63L424dT9oa4PouEUZ9xrxBl2n7iqZRl7PXZON3aIznnHDtE5AdkhOmUiazgqJdlROucmO0Tn"
    "JGWHQGcreEXAZSsYj8tWMN4lW0EUl2zVoxVgh+jcHLBDoI0KIdBG7dFSsEOgjArCnYwKUdBGhRBoo0IItFFhAwxnVBiPMyqM"
    "dzEqRHExKkRBGxVCoI0KIdBGhRBoo0IItFEd2/bWcCejQhS0USEE2qgQAm1U1V7sYVQYjzMqjHcxKkRxMSpEQRsVQqCNCiHQ"
    "RoUQaKNCCLRRIQTKqCDcyagQBW1UCIE2KoRAG1U/auhuVBiPMyqMdzEqRHExKkRBGxVCoI0KIdBGhRBoo0IItFEhBMqoINzJ"
    "qBAFbVQIgTYqhEAbVU0W9jAqjMcZFca7GBWiuBgVoqCNCiHQRoUQaKNCCLRRIQTaqBACZVQQ7mRUiII2KoRAGxVCtOnTTFHa"
    "brM/wo96Wu/Y7z51ZQr1W/VR7irUsDtUUSo7VvdnES6S5MFrfPBwqPob3UDCaRQmaojaMq1exVW3RKAmPn+5bH/Cp4re86VL"
    "5lkINWcKwEddI8GYyqhN8tVI0MkbtSm9GglanaO27FuNBJfBUVvSVb4sbkoRlyMQ3JZmKsFHlvC2bF0Jh1XclqMrgbCG2zJz"
    "JRBWcFs+rgQeezI5b0Yfd6yncXl/KUBok2MFYWJHaJMl5KpIx9AYXUmzI3Rlz47QlUY7AopPKwyeWDsUmmE7lBvV0GZYqt2N"
    "akfAUg0RnKgGMO5UQyhnqiGUG9UwMWKphghYqt2Tsx3BiWoA4041hHKmGkK5UQ0vZViqIQKWaoiApbrnBdkK4041hHKmGkK5"
    "UQ0bd1iqIQKWaoiApRoiOFENYNyphlDOVEMoN6pBLxlNNUTAUg0RsFRDBCeqAYw71RDKmWoI1Ua1GkWpUY1iuBKOa4RVAnEX"
    "5EogLjlXAh16S5Vox95SBcGxtwS5KjjH9ZaqpNkRurJnR+hKox0BxacVBk+sHQrNsB3KjWpcb6mJanej2hGwVON6S1aqcb2l"
    "VqpxvaVWqnG9JTvVuN5SE9W43lIT1e7J2Y7gRDWut9RKNa631Eo1rrdkpxrXW2qiGtdbaqIa11tqorrnBdkK4041rrfUSjWu"
    "t2SnGtdbaqIa11tqohrXW2qiGtdbslKN6y21Uo3rLbVSjest2anG9ZaaqMb1lpqoxvWWmqjG9ZasVON6S61U43pLrVTjeksf"
    "RUhI8Aqo2wVLc4/ufXHvWTbPWf+XE36OU54l0RceeLSneo06y4PH2vJXElutOyh+n4s6k29ArzyuFOg3wBpA9cMPQblMlQyW"
    "JfHM6mFmsypwmol+tNl+ePh2cng+NOzbFvkaHNYW+VLqsS/yZVlW7WzvkkXhNK0tp1bbqJZRq23xs/VXVcLKummmzLV10woV"
    "V9ZNY3/uX7M83j//r9rXvDRanMTcnEKxGJqq0S0clLVuJtGPQL2vV/1SBZsyQfcvUiaAlVi+MbJhu3RKsb04zOWcpXrv2sPF"
    "b0yWMnPyDYSPzifDwWWN8AfOl5/E8dU2+UUIl2e6ekstTOXL1kQNDPWKb0YaJ12Wf3s8TfTbrq6/RGVBOkimWFKP/dGyEp/c"
    "+c5sK1XUGLlejE9uvigX4/NldizLdTWajJWn1I9V5hRnovLmerO8mUcAXVxtyrKYpK/Kspy4B8v52RWZbVusz0WfA6s+jXFo"
    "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"
)


# Tərcümə cədvəli: açar — AZ mətni (dəyişmədən, mənbə kodundakı kimi); dəyər — EN və ya RU.
# Yer tutucular ({...}) EN və RU-da eyni adla qalır. Fənn və tələbə adları bura daxil deyil.
I18N_TABLES = {
    "en": {
        '25% imtahanına qeydiyyat': '25% Exam Registration',
        'Gəlmədi': 'Absent',
        'Müraciətiniz qəbul edildi': 'Your application has been received',
        'Müraciətinizə baxılır': 'Your application is under review',
        'Müraciətiniz təsdiq edildi': 'Your application has been approved',
        'Müraciətiniz ləğv edildi': 'Your application has been cancelled',
        'Müraciət qəbul edildi': 'Application received',
        'Müraciətə baxılır': 'Under review',
        'Müraciət təsdiq edildi': 'Application approved',
        'Müraciət ləğv edildi': 'Application cancelled',
        'Qəbul': 'Received',
        'Baxılır': 'Under review',
        'Təsdiq': 'Approved',
        'Payız': 'Autumn',
        'Yaz': 'Spring',
        'Seçilməyib': 'Not selected',
        'Məlumatları səhv qeyd etmisiniz və ya qeydiyyatdan keçməmisiniz. <b>Arayış portalından</b> qeydiyyatdan keçmisinizsə, orada təyin etdiyiniz <b>şifrəni</b> daxil edin. Qeydiyyatdan keçməmisinizsə, <a href="': 'You entered incorrect details or you have not registered. If you registered on the <b>reference portal</b>, enter the <b>password</b> you set there. If you have not registered, set a password on the <a href="',
        '" target="_blank">arayış saytında</a> şifrə təyin edin və sonra bu səhifəyə qayıdıb yenidən daxil olun.': '" target="_blank">reference website</a> and then come back to this page and log in again.',
        '<div class="tyu-hi">✿ XOŞ GƏLMİSİNİZ ✿</div>': '<div class="tyu-hi">✿ WELCOME ✿</div>',
        '<div class="tyu-sub">Qruplar üzrə tələbələr, müraciətlər və ödəniş qəbzləri</div>': '<div class="tyu-sub">Students by group, applications and payment receipts</div>',
        '<div class="tyu-pill">🌿 Tyutor paneli</div>': '<div class="tyu-pill">🌿 Tutor panel</div>',
        '<span class="pill pill-ok">{counts[\'ok\']} təsdiq</span>': '<span class="pill pill-ok">{counts[\'ok\']} approved</span>',
        '<span class="pill pill-wait">{counts[\'wait\']} gözləmə</span>': '<span class="pill pill-wait">{counts[\'wait\']} pending</span>',
        '<span class="pill pill-bad">{counts[\'bad\']} ləğv</span>': '<span class="pill pill-bad">{counts[\'bad\']} cancelled</span>',
        '<span class="pill pill-neutral">Müraciət yoxdur</span>': '<span class="pill pill-neutral">No applications</span>',
        'Kəsildi': 'Below 17',
        '1 bal bağışlanma': '1 point grace',
        'Keçdi': 'Passed',
        'Gəlmədi və ya i/q pozub üçün yuxarıdakı seçimdən istifadə edin.': 'For Absent or academic misconduct, use the option above.',
        'İmtahan balını rəqəm kimi yazın (məsələn 72 və ya 72,5).': 'Enter the exam score as a number (for example 72 or 72.5).',
        '<div class="reg-info"><div><div class="lbl">Açıq semestr</div><div class="val">{esc(semester)}</div></div><div><div class="lbl">Son tarix</div><div class="val">{esc(until)}</div></div></div>': '<div class="reg-info"><div><div class="lbl">Open semester</div><div class="val">{esc(semester)}</div></div><div><div class="lbl">Deadline</div><div class="val">{esc(until)}</div></div></div>',
        '<div class="reg-banner"><div class="reg-banner-icon">🎓</div><div class="reg-banner-title">25% İMTAHANINA QEYDİYYAT</div><div class="reg-banner-line"></div><div class="reg-banner-sub">Müraciət portalı</div></div>': '<div class="reg-banner"><div class="reg-banner-icon">🎓</div><div class="reg-banner-title">25% EXAM REGISTRATION</div><div class="reg-banner-line"></div><div class="reg-banner-sub">Application portal</div></div>',
        '<div class="ex-paper"><div class="ex-paper-org">25% İMTAHANINA QEYDİYYAT</div><div class="ex-paper-fac">MÜRACİƏT PORTALI</div><div class="ex-paper-seal">🎓</div><div class="ex-paper-title">SİSTEMƏ GİRİŞ</div><div class="ex-paper-kind">TYUTOR</div><div class="ex-paper-rule"></div><div class="ex-paper-greet">{esc(greet)}</div><div class="ex-paper-sub">{esc(sub)}</div><div class="ex-paper-meta"><span>Sənəd № {doc_no}</span><span>{esc(role_label)}</span><span>Tarix: {now}</span></div></div>': '<div class="ex-paper"><div class="ex-paper-org">25% EXAM REGISTRATION</div><div class="ex-paper-fac">APPLICATION PORTAL</div><div class="ex-paper-seal">🎓</div><div class="ex-paper-title">LOG IN</div><div class="ex-paper-kind">TUTOR</div><div class="ex-paper-rule"></div><div class="ex-paper-greet">{esc(greet)}</div><div class="ex-paper-sub">{esc(sub)}</div><div class="ex-paper-meta"><span>Document № {doc_no}</span><span>{esc(role_label)}</span><span>Date: {now}</span></div></div>',
        '👁️ Şifrəni göstər': '👁️ Show password',
        'Şifrə': 'Password',
        'Tyutor kodu': 'Tutor code',
        '<div class="notice notice-open"><div class="card-title">🔐 Siz ilk öncə qeydiyyatdan keçməlisiniz</div><div class="card-meta">Bu FİN kodu üçün şifrə hələ təyin olunmayıb. Aşağıdakı keçid vasitəsilə qeydiyyat səhifəsinə keçin və şifrənizi təyin edin.</div></div>': '<div class="notice notice-open"><div class="card-title">🔐 You must register first</div><div class="card-meta">No password has been set for this FIN code yet. Use the link below to go to the registration page and set your password.</div></div>',
        '🔗 Qeydiyyat səhifəsinə keç': '🔗 Go to the registration page',
        'Şifrənizi təyin etdikdən sonra bu səhifəyə qayıdın və yeni şifrənizlə daxil olun.': 'After setting your password, return to this page and log in with your new password.',
        '⚠️ Zəhmət olmasa, FİN kodunuzu daxil edin.': '⚠️ Please enter your FIN code.',
        '❌ FİN kod və ya şifrə yanlışdır.': '❌ Incorrect FIN code or password.',
        'Müraciət tarixi təyin edilməyib': 'Application deadline not set',
        'Tyutorunuz hələ müraciət bitmə tarixi qoymayıb.': 'Your tutor has not set an application deadline yet.',
        'Müraciət qəbulu dayandırılmışdır': 'Applications are closed',
        "Bitmə tarixi: {fmt_dt(status['until'])}": "Deadline: {fmt_dt(status['until'])}",
        '<div class="reg-cd-title">Müraciət bitməsinə qalan vaxt</div>': '<div class="reg-cd-title">Time left until the deadline</div>',
        'FİN kodu': 'FIN code',
        'FİN kodunuzu yazın': 'Enter your FIN code',
        'Şifrənizi yazın': 'Enter your password',
        'Tyutor girişi': 'Tutor login',
        'Tyutor kodunuzu daxil edin': 'Enter your tutor code',
        'Giriş səhifəsi': 'Login page',
        '❌ Tyutor kodu yanlışdır!': '❌ Incorrect tutor code!',
        '🔐 Tyutor girişi': '🔐 Tutor login',
        'Tyutor hələ müraciət tarixi təyin etməyib. Müraciət hazırda mümkün deyil.': 'Your tutor has not set an application deadline yet. Applications are not possible right now.',
        'Müraciət tarixi bitmişdir.': 'The application deadline has passed.',
        'Tyutorunuz hələ açıq semestr seçməyib. Müraciət hazırda mümkün deyil.': 'Your tutor has not chosen an open semester yet. Applications are not possible right now.',
        'Aktiv müraciət': 'Active applications',
        'Qalan müraciət hüququ': 'Remaining application quota',
        'Təsdiqlənmiş': 'Approved',
        'Hələ müraciətiniz yoxdur.': 'You have no applications yet.',
        'Yeni müraciət': 'New application',
        'Müraciətlərim': 'My applications',
        'Tələbə məlumatı tapılmadı.': 'Student data not found.',
        'Tələbə paneli': 'Student panel',
        "{student['specialty']} · Kurs: {student['course']} · Qrup: {student['group']}": "{student['specialty']} · Course: {student['course']} · Group: {student['group']}",
        'Bölmə': 'Section',
        'Gəlmədi — fənn sayına limit yoxdur. Fənlər açıq semestrə aiddir.': 'Absent — there is no limit on the number of subjects. Subjects belong to the open semester.',
        'Aktiv 25% müraciətlərinin limiti ({MAX_SUBJECTS} fən) dolub. Yeni müraciət üçün mövcud müraciətlərdən biri ləğv edilməlidir.': 'The active 25% application limit ({MAX_SUBJECTS} subjects) is full. To make a new application, one of the existing applications must be cancelled.',
        'Bu ixtisas üçün {season_label(season)} semestrində müraciət edilə biləcək fənn yoxdur.': 'There are no subjects available for application in the {season_label(season)} semester for this specialty.',
        '<span class="pill pill-neutral">Tyutor tərəfindən · tarix məhdudiyyəti yoxdur</span>': '<span class="pill pill-neutral">Added by tutor · no date restriction</span>',
        'Ödənişin qəbzi (mütləq)': 'Payment receipt (required)',
        'Tyutor 25% müraciətinə ödənişin qəbzini mütləq əlavə edir.': 'The tutor must attach the payment receipt for a 25% application.',
        '<span class="pill pill-ok">Müraciət açıqdır</span>': '<span class="pill pill-ok">Applications open</span>',
        'Ödənişin qəbzi (PDF, JPG və ya PNG)': 'Payment receipt (PDF, JPG or PNG)',
        'Seçdiyiniz bütün fənnlər üçün bir qəbz yükləyin.': 'Upload one receipt for all the subjects you selected.',
        'Müvafiq sənəd (mütləq)': 'Relevant document (required)',
        'Gəlmədi müraciətinə müvafiq sənədi (ərizə, arayış və s.) mütləq əlavə edin.': 'You must attach the relevant document (application, certificate, etc.) to an Absent application.',
        '<span class="pill pill-received">Qalan hüquq: {remaining_25} fən</span>': '<span class="pill pill-received">Remaining quota: {remaining_25} subjects</span>',
        '<span class="pill pill-receipt">Açıq semestr: {esc(season_label(season))}</span> {quota} {tail}': '<span class="pill pill-receipt">Open semester: {esc(season_label(season))}</span> {quota} {tail}',
        '**25% müraciəti:** kreditin cəmindən asılı olmayaraq ən çox **{MAX_SUBJECTS} fən** seçilə bilər. Qalan hüquq: **{remaining_25} fən**. Ən azı 1 fənn seçilməlidir; ikinci fənn istəyə bağlıdır.': '**25% application:** regardless of the total credits, you can select at most **{MAX_SUBJECTS} subjects**. Remaining quota: **{remaining_25} subjects**. At least 1 subject must be selected; the second subject is optional.',
        'Gəlmədi növündə fənnlərin sayına limit yoxdur. Neçə fənn olduğunu seçin; hər fənn ayrı siyahıdan seçilir.': 'For Absent there is no limit on the number of subjects. Choose how many subjects; each subject is selected from a separate list.',
        'Neçə fənn üçün Gəlmədi?': 'How many subjects for Absent?',
        'Artıq müraciət etdiyiniz fənlər siyahıda göstərilmir. Eyni fənn həm 25%, həm də Gəlmədi üçün seçilə bilməz.': 'Subjects you have already applied for are not shown in the list. The same subject cannot be selected for both 25% and Absent.',
        '1-ci fənn (məcburi)': '1st subject (required)',
        'Fənn seçin': 'Select a subject',
        '2-ci fənn (istəyə bağlı)': '2nd subject (optional)',
        'Yalnız bir fənn istəyirsinizsə boş buraxın': 'Leave empty if you want only one subject',
        "{i + 1}-ci fənn ({'məcburi' if i == 0 else 'istəyə bağlı'})": "Subject {i + 1} ({'məcburi' if i == 0 else 'istəyə bağlı'})",
        'məcburi': 'required',
        'istəyə bağlı': 'optional',
        'Bu fənni seçmək istəmirsinizsə boş buraxın': 'Leave empty if you do not want to select this subject',
        'Müraciət et': 'Submit application',
        '1-ci fənni seçin.': 'Select the 1st subject.',
        'Ən azı bir fənn seçin.': 'Select at least one subject.',
        'Eyni fənni iki dəfə seçmək olmaz.': 'You cannot select the same subject twice.',
        'Seçdiyiniz fənlərdən biri üçün artıq müraciət var (25% və ya Gəlmədi). Eyni fənn yenidən seçilə bilməz.': 'There is already an application for one of the subjects you selected (25% or Absent). The same subject cannot be selected again.',
        'Aktiv 25% müraciətlərinin limiti dolub. Yeni müraciət üçün mövcud müraciətlərdən biri ləğv edilməlidir.': 'The active 25% application limit is full. To make a new application, one of the existing applications must be cancelled.',
        '25% müraciətində ən çox {fresh_remaining_25} fənn seçə bilərsiniz (kreditin cəmindən asılı deyil).': 'In a 25% application you can select at most {fresh_remaining_25} subject(s) (regardless of total credits).',
        'Müvafiq sənədi yükləyin.': 'Upload the relevant document.',
        'Ödənişin qəbzini yükləyin.': 'Upload the payment receipt.',
        'Qəbzi yükləyin.': 'Upload the receipt.',
        'Fayl {MAX_RECEIPT_MB} MB-dan böyük ola bilməz.': 'The file cannot be larger than {MAX_RECEIPT_MB} MB.',
        'Ərizə qaralaması yaradılmadı. Səbəb:': 'The application draft was not created. Reason:',
        'Elektron ərizə yaradılmadı, müraciət saxlanılmadı. Səbəb:': 'The electronic application was not created and the request was not saved. Reason:',
        'Müraciət göndərilir, bir az gözləyin...': 'Submitting your application, please wait...',
        'Elektron ərizə Drive-a yüklənmədi, müraciət saxlanılmadı. Səbəb:': 'The electronic application was not uploaded to Drive and the request was not saved. Reason:',
        'Qəbz Drive-a yüklənmədi, müraciət saxlanılmadı. Səbəb:': 'The receipt was not uploaded to Drive and the request was not saved. Reason:',
        'Müraciət saxlanılmadı. Səbəb:': 'The request was not saved. Reason:',
        "{student['name']} üçün {len(chosen)} fən üzrə ({kind}) müraciət yaradıldı.": "Created {len(chosen)} ({kind}) application(s) for {student['name']}.",
        ' Qəbz tutor tərəfindən yüklənmədi.': ' The receipt was not uploaded by the tutor.',
        '<span class="pill pill-bad">Format tanınmadı</span>': '<span class="pill pill-bad">Format not recognised</span>',
        '<span class="pill pill-ok">Açıqdır</span>': '<span class="pill pill-ok">Open</span>',
        '<span class="pill pill-neutral">Təyin edilməyib</span>': '<span class="pill pill-neutral">Not set</span>',
        '<div class="card"><div class="lbl">Açıq semestr</div><div class="val">{esc(season)}</div>{season_pill}</div>': '<div class="card"><div class="lbl">Open semester</div><div class="val">{esc(season)}</div>{season_pill}</div>',
        '<div class="card"><div class="lbl">Müraciət bitmə tarixi</div><div class="val">{esc(deadline_value)}</div>{dl_pill}</div>': '<div class="card"><div class="lbl">Application deadline</div><div class="val">{esc(deadline_value)}</div>{dl_pill}</div>',
        "Semestr və bitmə tarixi Google Sheet-in 'Tutorlar' cədvəlindən oxunur. Dəyişiklik üçün həmin cədvəli redaktə edin.": "The semester and deadline are read from the 'Tutors' sheet of the Google Sheet. To change them, edit that sheet.",
        "Açıq semestr təyin edilməyib. Tutorlar cədvəlində 'Semestr' xanasını doldurun.": "The open semester is not set. Fill in the 'Semester' cell in the 'Tutors' sheet.",
        "{student['name']} üçün müraciət yaradırsınız. Fənlər açıq semestrə və tələbənin ixtisasına görə göstərilir. 25% növündə maksimum 2 fən, Gəlmədi növündə limit yoxdur.": "You are creating an application for {student['name']}. Subjects are shown according to the open semester and the student's specialty. For the 25% type, at most 2 subjects; for the Absent type, there is no limit.",
        '<span class="pill pill-ok">Parol təyin edilib</span>': '<span class="pill pill-ok">Password set</span>',
        '<span class="pill pill-neutral">Parol hələ təyin edilməyib</span>': '<span class="pill pill-neutral">Password not yet set</span>',
        '<div class="card"><div class="head"><div><div class="card-title">Parol idarəsi</div><div class="card-meta">Parolu sıfırladıqda tələbə növbəti girişdə qeydiyyat keçidinə yönləndiriləcək və orada yeni şifrə təyin edəcək.</div><div class="card-meta">Yeni şifrəni siz görmürsünüz.</div></div>{pill}</div></div>': '<div class="card"><div class="head"><div><div class="card-title">Password management</div><div class="card-meta">When you reset the password, the student will be redirected to the registration page at the next login, where they will set a new password.</div><div class="card-meta">You will not see the new password.</div></div>{pill}</div></div>',
        'Parol artıq sıfırlanıb və ya hələ təyin edilməyib. Sıfırlamağa ehtiyac yoxdur.': 'The password has already been reset or is not set yet. No reset is needed.',
        'Parolu sıfırla': 'Reset password',
        "{student['name']} üçün mövcud parol silinəcək. Əminsinizmi?": "The current password for {student['name']} will be deleted. Are you sure?",
        'Bəli, parolu sıfırla': 'Yes, reset the password',
        'Parol sıfırlanmadı. Səbəb:': 'The password was not reset. Reason:',
        "{student['name']} üçün parol sıfırlandı. Tələbə qeydiyyat səhifəsindən yeni şifrə təyin etməlidir.": "The password for {student['name']} has been reset. The student must set a new password on the registration page.",
        '<span class="pill pill-receipt">📎 Sənəd {n}</span>': '<span class="pill pill-receipt">📎 Document {n}</span>',
        '<span class="pill pill-neutral">Sənəd yoxdur</span>': '<span class="pill pill-neutral">No document</span>',
        '<span class="pill pill-receipt">🧾 Qəbz {n}</span>': '<span class="pill pill-receipt">🧾 Receipt {n}</span>',
        '<span class="pill pill-neutral">Qəbz yoxdur</span>': '<span class="pill pill-neutral">No receipt</span>',
        '<div class="head"><div><div class="card-title">Ödəniş {n} · {len(items)} fən</div><div class="card-meta">Müraciət tarixi: {esc(date_text)}</div></div><div class="pills">{kind_pill(app_kind(items[0]))}{tag}</div></div><div class="pills left">{counts_html(items)}</div>': '<div class="head"><div><div class="card-title">Payment {n} · {len(items)} subjects</div><div class="card-meta">Application date: {esc(date_text)}</div></div><div class="pills">{kind_pill(app_kind(items[0]))}{tag}</div></div><div class="pills left">{counts_html(items)}</div>',
        '<div class="card k-{kind}"><div class="head"><div><div class="card-title">Hazırkı vəziyyət</div><div class="card-meta">Nəticə: <b>{esc(app[\'result\']) or \'—\'}</b></div><div class="card-meta">Qeydiyyat: {esc(app[\'date\'])}</div><div class="card-meta">İmtahan qeydi: <b>{esc(app.get(\'exam_note\')) or \'—\'}</b></div></div>{status_badge(app[\'status\'])}</div></div>': '<div class="card k-{kind}"><div class="head"><div><div class="card-title">Current status</div><div class="card-meta">Result: <b>{esc(app[\'result\']) or \'—\'}</b></div><div class="card-meta">Registration: {esc(app[\'date\'])}</div><div class="card-meta">Exam note: <b>{esc(app.get(\'exam_note\')) or \'—\'}</b></div></div>{status_badge(app[\'status\'])}</div></div>',
        'Hörmətli {tutor}, ': 'Dear {tutor}, ',
        '{greet}universitetin müəyyən edilmiş qaydalarına əsasən, {field} maksimum {MAX_SCORE} ola bilər. {MAX_SCORE} baldan yuxarı nəticənin daxil edilməsinə icazə verilmir. Tərəfinizdən {typed} bal qeyd edildiyi üçün həmin nəticə sistemdə saxlanılmamışdır. Xahiş edirik, balı müvafiq qaydalara uyğun olaraq yenidən daxil edəsiniz.': '{greet}according to the rules set by the university, {field} can be at most {MAX_SCORE}. A score above {MAX_SCORE} points cannot be entered. Because you entered {typed} points, that result was not saved in the system. Please enter the score again in accordance with the rules.',
        '⚠️ Xəbərdarlıq': '⚠️ Warning',
        'Giriş balını rəqəm kimi yazın (məsələn 72 və ya 72,5).': 'Enter the entry score as a number (for example 72 or 72.5).',
        'giriş balı': 'entry score',
        'imtahan balı': 'exam score',
        'Bu statusa keçid mümkün deyil.': 'Changing to this status is not possible.',
        'Elektron ərizə Drive-a yüklənmədi, müraciət təsdiqlənmədi. Səbəb: {type(e).__name__}: {str(e)[:300]}': 'The electronic application was not uploaded to Drive and the application was not approved. Reason: {type(e).__name__}: {str(e)[:300]}',
        'Giriş balı': 'Entry score',
        '0–{MAX_SCORE} arası rəqəm yazın. Yazıb Enter basın və ya başqa xanaya keçin.': 'Enter a number between 0 and {MAX_SCORE}. Type it and press Enter or move to another field.',
        'İmtahanda topladığı bal': 'Score earned in the exam',
        '0–{MAX_SCORE} arası rəqəm yazın. Aşağıdan Gəlmədi və ya i/q pozub seçilibsə bu xana boş qalır.': 'Enter a number between 0 and {MAX_SCORE}. If Absent or academic misconduct is selected below, this field stays empty.',
        'Xüsusi hal (imtahan)': 'Special case (exam)',
        'Yalnız biri seçilə bilər. İmtahan balı yazılıbsa bu seçim bağlanır.': 'Only one can be selected. If an exam score is entered, this option is locked.',
        'Giriş və imtahan balı yalnız təsdiqlənmiş müraciətdə yazılır.': 'Entry and exam scores are recorded only for an approved application.',
        'Gəlmədi və ya i/q pozub yalnız biri seçilə bilər. Seçilibsə imtahan balı bağlanır; imtahan balı yazılıbsa bu seçim bağlanır.': 'Only one of Absent or academic misconduct can be selected. If one is selected, the exam score is locked; if an exam score is entered, this option is locked.',
        "Nəticə (avtomatik): {res_now or '—'}   ·   İmtahan qeydi: {note_now or '—'}": "Result (automatic): {res_now or '—'}   ·   Exam note: {note_now or '—'}",
        'Müraciətin statusu': 'Application status',
        'Bu müraciətin statusu artıq son vəziyyətdədir və dəyişdirilə bilməz.': 'The status of this application is already final and cannot be changed.',
        'Dəyişikliklər avtomatik yadda saxlanılır. Statusu geri qaytarmaq mümkün deyil.': 'Changes are saved automatically. The status cannot be reverted.',
        'Müvafiq sənəd': 'Relevant document',
        'Ödəniş qəbzi': 'Payment receipt',
        ' açılmadı. Drive icazələrini yoxlayın.': ' could not be opened. Check the Drive permissions.',
        'Sənəd': 'Document',
        'Qəbz': 'Receipt',
        'Bu fayl brauzerdə önizlənmir. Aşağıdakı düymə ilə yükləyib baxa bilərsiniz.': 'This file cannot be previewed in the browser. Use the button below to download and view it.',
        'Sənədi yüklə': 'Download document',
        'Qəbzi yüklə': 'Download receipt',
        'Məlumat tapılmadı': 'No information found',
        'Tyutor': 'Tutor',
        'Tyutor tərəfindən manual olaraq əlavə edilib.': 'Added manually by the tutor.',
        'Tələbə': 'Student',
        'Tələbə özü müraciət edibdir.': 'The student applied on their own.',
        'Ərizə hələ təsdiqlənməyib. Aşağıdakı önizləmə cari məlumatlardan hazırlanıb; tyutor təsdiqləyəndə Drive-a yüklənəcək.': 'The application is not approved yet. The preview below is prepared from the current data; it will be uploaded to Drive when the tutor approves it.',
        'Ərizəni yüklə': 'Download application',
        '📄 Elektron ərizə': '📄 Electronic application',
        '🧾 Ödəniş qəbzi': '🧾 Payment receipt',
        '📎 Müvafiq sənəd': '📎 Relevant document',
        'Elektron ərizə açılmadı. Səbəb: {type(e).__name__}: {str(e)[:300]}': 'The electronic application could not be opened. Reason: {type(e).__name__}: {str(e)[:300]}',
        'Seçdiyiniz fənlərdən biri üçün artıq müraciət var (25% və ya Gəlmədi). Qaralamanı ləğv edib yenidən seçin.': 'There is already an application for one of the subjects you selected (25% or Absent). Cancel the draft and select again.',
        '25% müraciətində ən çox {remaining} fənn seçə bilərsiniz (kreditin cəmindən asılı deyil). Qaralamanı ləğv edib yenidən seçin.': 'In a 25% application you can select at most {remaining} subject(s) (regardless of total credits). Cancel the draft and select again.',
        '<div class="section">İlkin ərizə qaralaması</div>': '<div class="section">Preliminary application draft</div>',
        'Ərizə hələ qəbul edilməyib. Qaralamaya baxın, sonra **Ərizəni imzala** basıb imzanızı çəkin. İmzalandıqdan sonra müraciətiniz qəbul olunur.': 'The application has not been accepted yet. Review the draft, then press **Sign the application** and draw your signature. The application is accepted after signing.',
        '✍️ Ərizəni imzala': '✍️ Sign the application',
        'İmzanızı aşağıdakı sahəyə çəkin, sonra **İmzanı təsdiqlə** basın.': 'Draw your signature in the field below, then press **Confirm signature**.',
        'Müraciət qəbul olunmadı. Səbəb:': 'The application was not accepted. Reason:',
        'Qaralamanı ləğv et': 'Cancel the draft',
        'Elektron ərizə göstərilə bilmədi. Səbəb: {type(e).__name__}: {str(e)[:200]}': 'The electronic application could not be displayed. Reason: {type(e).__name__}: {str(e)[:200]}',
        '<div class="section">Qəbzlər və elektron ərizələr</div>': '<div class="section">Receipts and electronic applications</div>',
        '📎 Müvafiq sənədə bax': '📎 View relevant document',
        '🧾 Qəbzə bax': '🧾 View receipt',
        'Sənəd yüklənməyib.': 'No document has been uploaded.',
        'Qəbz yüklənməyib.': 'No receipt has been uploaded.',
        '✅ Ərizə imzalanıb və qəbul edilib ({signed})': '✅ Application signed and accepted ({signed})',
        'Bu tələbənin hələ müraciəti yoxdur.': 'This student has no applications yet.',
        '<div class="section">Ödənişlər · fənnə klik edib statusa baxın</div>': '<div class="section">Payments · click a subject to view its status</div>',
        'Tyutor tərəfindən müvafiq sənəd yüklənmədi.': 'No relevant document was uploaded by the tutor.',
        'Tyutor tərəfindən qəbz yüklənmədi.': 'No receipt was uploaded by the tutor.',
        '📄 Ərizəyə bax': '📄 View application',
        '<div class="ex-card"><div class="ex-card-top"><div class="ex-avatar">🧑\u200d🎓</div><div><div class="ex-name">{esc(s[\'name\'])}</div><div class="ex-fin">FİN: {esc(s[\'fin\'])}</div></div></div><div class="ex-chips"><span class="ex-chip">🎯 {esc(s[\'specialty\'])}</span><span class="ex-chip">📅 Kurs {esc(s[\'course\'])}</span><span class="ex-chip">👥 Qrup {esc(s[\'group\'])}</span><span class="ex-chip">🪙 {esc(s[\'payment_form\'])}</span><span class="ex-chip">🌐 {esc(s[\'language\'])}</span></div><div class="pills left">{counts_html(apps)}</div></div>': '<div class="ex-card"><div class="ex-card-top"><div class="ex-avatar">🧑\u200d🎓</div><div><div class="ex-name">{esc(s[\'name\'])}</div><div class="ex-fin">FIN: {esc(s[\'fin\'])}</div></div></div><div class="ex-chips"><span class="ex-chip">🎯 {esc(s[\'specialty\'])}</span><span class="ex-chip">📅 Course {esc(s[\'course\'])}</span><span class="ex-chip">👥 Group {esc(s[\'group\'])}</span><span class="ex-chip">🪙 {esc(s[\'payment_form\'])}</span><span class="ex-chip">🌐 {esc(s[\'language\'])}</span></div><div class="pills left">{counts_html(apps)}</div></div>',
        'Müraciətlər': 'Applications',
        '25% və ya Gəlmədi imtahanı əlavə et': 'Add a 25% or Absent exam',
        '<div class="ex-card-top"><div class="ex-avatar">🧑\u200d🎓</div><div><div class="ex-name">{esc(s[\'name\'])}</div><div class="ex-fin">FİN: {esc(s[\'fin\'])}</div></div></div><div class="ex-chips"><span class="ex-chip">🎯 {esc(s[\'specialty\'])}</span><span class="ex-chip">📅 Kurs {esc(s[\'course\'])}</span></div><div class="pills left">{counts_html(m[\'apps\'])}</div>': '<div class="ex-card-top"><div class="ex-avatar">🧑\u200d🎓</div><div><div class="ex-name">{esc(s[\'name\'])}</div><div class="ex-fin">FIN: {esc(s[\'fin\'])}</div></div></div><div class="ex-chips"><span class="ex-chip">🎯 {esc(s[\'specialty\'])}</span><span class="ex-chip">📅 Course {esc(s[\'course\'])}</span></div><div class="pills left">{counts_html(m[\'apps\'])}</div>',
        'Aç': 'Open',
        'Qrup {group}': 'Group {group}',
        '← Qruplara qayıt': '← Back to groups',
        '<div class="section">{esc(title)} · {len(applicants)} müraciət edən tələbə</div>': '<div class="section">{esc(title)} · {len(applicants)} students applied</div>',
        'Bu qrupda müraciət edən tələbə yoxdur.': 'No students in this group have applied.',
        "Müraciəti olmayan tələbəyə müraciət əlavə etmək üçün 'Tələbə əlavə et' düyməsindən istifadə edin.": "To add an application for a student who has none, use the 'Add student' button.",
        '<div class="section">Müraciət edən tələbələrin qrupları</div>': '<div class="section">Groups of students who applied</div>',
        'Qrup {g}': 'Group {g}',
        '<div class="ex-group-head" style="background:{grad};"><span>{esc(title)}</span><span class="ex-group-count">{len(applicants)} nəfər</span></div>': '<div class="ex-group-head" style="background:{grad};"><span>{esc(title)}</span><span class="ex-group-count">{len(applicants)} people</span></div>',
        'Qrupu aç': 'Open group',
        'Hələ müraciət edən tələbə yoxdur. Tələbə əlavə et düyməsi ilə tapıb müraciət əlavə edə bilərsiniz.': "No students have applied yet. Use the 'Add student' button to find a student and add an application.",
        '← Qrupa qayıt': '← Back to group',
        "{m['student']['name']} · Qrup {m['student']['group'] or '—'} · {m['student']['fin']}": "{m['student']['name']} · Group {m['student']['group'] or '—'} · {m['student']['fin']}",
        '<div class="section">Tələbə axtarışı</div>': '<div class="section">Student search</div>',
        'Qrup nömrəsi, FİN kodu və ya ad-soyad yazın': 'Enter group number, FIN code or full name',
        'Qrup nömrəsi, FİN kodu və ya ad-soyadın bir hissəsini yazın. Siyahı yazdıqca süzülür.': 'Enter a group number, FIN code or part of the full name. The list filters as you type.',
        "Excel yükləmək üçün requirements.txt faylında 'openpyxl' olmalıdır.": "To download Excel, 'openpyxl' must be in the requirements.txt file.",
        '⬇️ Müraciətləri Excel-ə yüklə ({len(rows)} təsdiqlənmiş sətir)': '⬇️ Download applications to Excel ({len(rows)} approved rows)',
        'Saxlanmadı: {label}. Səbəb: {message}. Ekran əvvəlki dəyərlərə qaytarıldı.': 'Not saved: {label}. Reason: {message}. The screen was restored to the previous values.',
        'Tyutor məlumatı tapılmadı. Tutorlar cədvəlini yoxlayın.': 'Tutor data not found. Check the Tutors sheet.',
        'Sizin tələbələrinizə aid məlumat tapılmadı.': 'No data found for your students.',
        'Müraciət edən': 'Applicants',
        'Gözləyir': 'Pending',
        '✕ Axtarışı bağla': '✕ Close search',
        '➕ Tələbə əlavə et': '➕ Add student',
        'Tətbiq köhnə sheets.py ilə işləyir. Yeni sheets.py faylını yükləyin və tətbiqi yenidən başladın.': 'The app is running with an old sheets.py. Upload the new sheets.py file and restart the app.',
        'Çıxış': 'Log out',
        'gün': 'days',
        'saat': 'hours',
        'dəqiqə': 'minutes',
        'saniyə': 'seconds',
        'Uzaqlaşdır': 'Zoom out',
        'Yaxınlaşdır': 'Zoom in',
        'Sığdır': 'Fit',
        'Təkər və ya barmaqla böyüdün': 'Scroll or pinch to zoom',
        'İmza': 'Signature',
        'İmzanızı buraya çəkin': 'Draw your signature here',
        'Təmizlə': 'Clear',
        'İmzanı təsdiqlə': 'Confirm signature',
        'Əvvəlcə imzanızı çəkin.': 'First draw your signature.',
        'Parol': 'Password',
        'i/q pozub': 'Misconduct',
        'Bu şəkil brauzerdə önizlənmir. Aşağıdakı düymə ilə yükləyib baxa bilərsiniz.': 'This image cannot be previewed in the browser. Use the button below to download and view it.',
        'Qrupsuz': 'Ungrouped',
        'Status yoxdur': 'No status',
        '🔓 Daxil ol': '🔓 Log in',
        '🔐 Daxil ol': '🔐 Log in',
        'Müraciət qəbulu bitib, yeni müraciət etmək mümkün deyil. Əvvəlki müraciətlərinizin statusuna və sənədlərinə baxa bilərsiniz.': 'Application period has ended, so new applications cannot be made. You can view the status and documents of your earlier applications.',
        'Ləğv səbəbi': 'Cancellation reason',
        'Ləğv səbəbi qeyd edilməyib.': 'No cancellation reason was recorded.',
        'Müraciətin niyə ləğv edildiyini qısaca yazın': 'Briefly write why the application is being cancelled',
        "Bu səbəb tələbənin müraciətlərində görünəcək və Google Sheet-də 'Ləğv səbəbi' sütununa yazılacaq.": "This reason will be visible to the student in their applications and will be written to the 'Cancellation reason' column of the Google Sheet.",
        'Ləğvi təsdiqlə': 'Confirm cancellation',
        "Ləğv etmək üçün səbəbi yazıb 'Ləğvi təsdiqlə' düyməsini basın. Ləğv edilmiş müraciət geri qaytarılmır. Fikrinizi dəyişsəniz, statusu başqa seçimə qaytarın.": "To cancel, write the reason and press 'Confirm cancellation'. A cancelled application cannot be restored. If you change your mind, set the status back to another option.",
        'Ləğv səbəbini yazın: tələbə bu səbəbi müraciətlərində görəcək.': 'Write the cancellation reason: the student will see it in their applications.',
        'Status yalnız irəli dəyişir. Dəyişiklik dərhal qəbul olunur. Ləğv etmək üçün səbəb yazmaq lazımdır.': 'The status changes only forward. The change is applied immediately. A reason is required to cancel.',
        'Salam,': 'Hello,',
    },
    "ru": {
        '25% imtahanına qeydiyyat': 'Регистрация на экзамен 25%',
        'Gəlmədi': 'Не явился',
        'Müraciətiniz qəbul edildi': 'Ваше заявление принято',
        'Müraciətinizə baxılır': 'Ваше заявление рассматривается',
        'Müraciətiniz təsdiq edildi': 'Ваше заявление утверждено',
        'Müraciətiniz ləğv edildi': 'Ваше заявление отменено',
        'Müraciət qəbul edildi': 'Заявление принято',
        'Müraciətə baxılır': 'На рассмотрении',
        'Müraciət təsdiq edildi': 'Заявление утверждено',
        'Müraciət ləğv edildi': 'Заявление отменено',
        'Qəbul': 'Принято',
        'Baxılır': 'На рассмотрении',
        'Təsdiq': 'Утверждено',
        'Payız': 'Осень',
        'Yaz': 'Весна',
        'Seçilməyib': 'Не выбрано',
        'Məlumatları səhv qeyd etmisiniz və ya qeydiyyatdan keçməmisiniz. <b>Arayış portalından</b> qeydiyyatdan keçmisinizsə, orada təyin etdiyiniz <b>şifrəni</b> daxil edin. Qeydiyyatdan keçməmisinizsə, <a href="': 'Вы ввели неверные данные или ещё не зарегистрированы. Если вы зарегистрированы на <b>портале справок</b>, введите <b>пароль</b>, который задали там. Если вы не зарегистрированы, задайте пароль на <a href="',
        '" target="_blank">arayış saytında</a> şifrə təyin edin və sonra bu səhifəyə qayıdıb yenidən daxil olun.': '" target="_blank">сайте справок</a> и затем вернитесь на эту страницу и войдите снова.',
        '<div class="tyu-hi">✿ XOŞ GƏLMİSİNİZ ✿</div>': '<div class="tyu-hi">✿ ДОБРО ПОЖАЛОВАТЬ ✿</div>',
        '<div class="tyu-sub">Qruplar üzrə tələbələr, müraciətlər və ödəniş qəbzləri</div>': '<div class="tyu-sub">Студенты по группам, заявления и квитанции об оплате</div>',
        '<div class="tyu-pill">🌿 Tyutor paneli</div>': '<div class="tyu-pill">🌿 Панель тьютора</div>',
        '<span class="pill pill-ok">{counts[\'ok\']} təsdiq</span>': '<span class="pill pill-ok">{counts[\'ok\']} утверждено</span>',
        '<span class="pill pill-wait">{counts[\'wait\']} gözləmə</span>': '<span class="pill pill-wait">{counts[\'wait\']} ожидает</span>',
        '<span class="pill pill-bad">{counts[\'bad\']} ləğv</span>': '<span class="pill pill-bad">{counts[\'bad\']} отменено</span>',
        '<span class="pill pill-neutral">Müraciət yoxdur</span>': '<span class="pill pill-neutral">Заявлений нет</span>',
        'Kəsildi': 'Ниже 17',
        '1 bal bağışlanma': '1 балл (снисхождение)',
        'Keçdi': 'Сдано',
        'Gəlmədi və ya i/q pozub üçün yuxarıdakı seçimdən istifadə edin.': 'Для «Не явился» или нарушения правил используйте выбор выше.',
        'İmtahan balını rəqəm kimi yazın (məsələn 72 və ya 72,5).': 'Введите балл за экзамен числом (например, 72 или 72,5).',
        '<div class="reg-info"><div><div class="lbl">Açıq semestr</div><div class="val">{esc(semester)}</div></div><div><div class="lbl">Son tarix</div><div class="val">{esc(until)}</div></div></div>': '<div class="reg-info"><div><div class="lbl">Открытый семестр</div><div class="val">{esc(semester)}</div></div><div><div class="lbl">Крайний срок</div><div class="val">{esc(until)}</div></div></div>',
        '<div class="reg-banner"><div class="reg-banner-icon">🎓</div><div class="reg-banner-title">25% İMTAHANINA QEYDİYYAT</div><div class="reg-banner-line"></div><div class="reg-banner-sub">Müraciət portalı</div></div>': '<div class="reg-banner"><div class="reg-banner-icon">🎓</div><div class="reg-banner-title">РЕГИСТРАЦИЯ НА ЭКЗАМЕН 25%</div><div class="reg-banner-line"></div><div class="reg-banner-sub">Портал заявлений</div></div>',
        '<div class="ex-paper"><div class="ex-paper-org">25% İMTAHANINA QEYDİYYAT</div><div class="ex-paper-fac">MÜRACİƏT PORTALI</div><div class="ex-paper-seal">🎓</div><div class="ex-paper-title">SİSTEMƏ GİRİŞ</div><div class="ex-paper-kind">TYUTOR</div><div class="ex-paper-rule"></div><div class="ex-paper-greet">{esc(greet)}</div><div class="ex-paper-sub">{esc(sub)}</div><div class="ex-paper-meta"><span>Sənəd № {doc_no}</span><span>{esc(role_label)}</span><span>Tarix: {now}</span></div></div>': '<div class="ex-paper"><div class="ex-paper-org">РЕГИСТРАЦИЯ НА ЭКЗАМЕН 25%</div><div class="ex-paper-fac">ПОРТАЛ ЗАЯВЛЕНИЙ</div><div class="ex-paper-seal">🎓</div><div class="ex-paper-title">ВХОД В СИСТЕМУ</div><div class="ex-paper-kind">ТЬЮТОР</div><div class="ex-paper-rule"></div><div class="ex-paper-greet">{esc(greet)}</div><div class="ex-paper-sub">{esc(sub)}</div><div class="ex-paper-meta"><span>Документ № {doc_no}</span><span>{esc(role_label)}</span><span>Дата: {now}</span></div></div>',
        '👁️ Şifrəni göstər': '👁️ Показать пароль',
        'Şifrə': 'Пароль',
        'Tyutor kodu': 'Код тьютора',
        '<div class="notice notice-open"><div class="card-title">🔐 Siz ilk öncə qeydiyyatdan keçməlisiniz</div><div class="card-meta">Bu FİN kodu üçün şifrə hələ təyin olunmayıb. Aşağıdakı keçid vasitəsilə qeydiyyat səhifəsinə keçin və şifrənizi təyin edin.</div></div>': '<div class="notice notice-open"><div class="card-title">🔐 Сначала необходимо зарегистрироваться</div><div class="card-meta">Для этого FIN-кода пароль ещё не задан. Перейдите на страницу регистрации по ссылке ниже и задайте пароль.</div></div>',
        '🔗 Qeydiyyat səhifəsinə keç': '🔗 Перейти на страницу регистрации',
        'Şifrənizi təyin etdikdən sonra bu səhifəyə qayıdın və yeni şifrənizlə daxil olun.': 'После установки пароля вернитесь на эту страницу и войдите с новым паролем.',
        '⚠️ Zəhmət olmasa, FİN kodunuzu daxil edin.': '⚠️ Пожалуйста, введите ваш FIN-код.',
        '❌ FİN kod və ya şifrə yanlışdır.': '❌ Неверный FIN-код или пароль.',
        'Müraciət tarixi təyin edilməyib': 'Срок подачи заявлений не установлен',
        'Tyutorunuz hələ müraciət bitmə tarixi qoymayıb.': 'Ваш тьютор ещё не установил срок подачи заявлений.',
        'Müraciət qəbulu dayandırılmışdır': 'Приём заявлений приостановлен',
        "Bitmə tarixi: {fmt_dt(status['until'])}": "Срок: {fmt_dt(status['until'])}",
        '<div class="reg-cd-title">Müraciət bitməsinə qalan vaxt</div>': '<div class="reg-cd-title">Время до окончания приёма</div>',
        'FİN kodu': 'FIN-код',
        'FİN kodunuzu yazın': 'Введите ваш FIN-код',
        'Şifrənizi yazın': 'Введите пароль',
        'Tyutor girişi': 'Вход для тьютора',
        'Tyutor kodunuzu daxil edin': 'Введите код тьютора',
        'Giriş səhifəsi': 'Страница входа',
        '❌ Tyutor kodu yanlışdır!': '❌ Неверный код тьютора!',
        '🔐 Tyutor girişi': '🔐 Вход для тьютора',
        'Tyutor hələ müraciət tarixi təyin etməyib. Müraciət hazırda mümkün deyil.': 'Тьютор ещё не установил срок подачи заявлений. Подача заявлений сейчас невозможна.',
        'Müraciət tarixi bitmişdir.': 'Срок подачи заявлений истёк.',
        'Tyutorunuz hələ açıq semestr seçməyib. Müraciət hazırda mümkün deyil.': 'Тьютор ещё не выбрал открытый семестр. Подача заявлений сейчас невозможна.',
        'Aktiv müraciət': 'Активные заявления',
        'Qalan müraciət hüququ': 'Оставшееся право на заявления',
        'Təsdiqlənmiş': 'Утверждённые',
        'Hələ müraciətiniz yoxdur.': 'У вас пока нет заявлений.',
        'Yeni müraciət': 'Новое заявление',
        'Müraciətlərim': 'Мои заявления',
        'Tələbə məlumatı tapılmadı.': 'Данные студента не найдены.',
        'Tələbə paneli': 'Панель студента',
        "{student['specialty']} · Kurs: {student['course']} · Qrup: {student['group']}": "{student['specialty']} · Курс: {student['course']} · Группа: {student['group']}",
        'Bölmə': 'Раздел',
        'Gəlmədi — fənn sayına limit yoxdur. Fənlər açıq semestrə aiddir.': '«Не явился» — ограничения на количество предметов нет. Предметы относятся к открытому семестру.',
        'Aktiv 25% müraciətlərinin limiti ({MAX_SUBJECTS} fən) dolub. Yeni müraciət üçün mövcud müraciətlərdən biri ləğv edilməlidir.': 'Лимит активных заявлений 25% ({MAX_SUBJECTS} предм.) исчерпан. Для нового заявления нужно отменить одно из существующих.',
        'Bu ixtisas üçün {season_label(season)} semestrində müraciət edilə biləcək fənn yoxdur.': 'Для этой специальности в семестре {season_label(season)} нет предметов, на которые можно подать заявление.',
        '<span class="pill pill-neutral">Tyutor tərəfindən · tarix məhdudiyyəti yoxdur</span>': '<span class="pill pill-neutral">Добавлено тьютором · без ограничения по сроку</span>',
        'Ödənişin qəbzi (mütləq)': 'Квитанция об оплате (обязательно)',
        'Tyutor 25% müraciətinə ödənişin qəbzini mütləq əlavə edir.': 'Тьютор обязательно прикрепляет квитанцию об оплате к заявлению 25%.',
        '<span class="pill pill-ok">Müraciət açıqdır</span>': '<span class="pill pill-ok">Приём заявлений открыт</span>',
        'Ödənişin qəbzi (PDF, JPG və ya PNG)': 'Квитанция об оплате (PDF, JPG или PNG)',
        'Seçdiyiniz bütün fənnlər üçün bir qəbz yükləyin.': 'Загрузите одну квитанцию для всех выбранных предметов.',
        'Müvafiq sənəd (mütləq)': 'Соответствующий документ (обязательно)',
        'Gəlmədi müraciətinə müvafiq sənədi (ərizə, arayış və s.) mütləq əlavə edin.': 'К заявлению «Не явился» обязательно прикрепите соответствующий документ (заявление, справку и т. п.).',
        '<span class="pill pill-received">Qalan hüquq: {remaining_25} fən</span>': '<span class="pill pill-received">Осталось мест: {remaining_25} предм.</span>',
        '<span class="pill pill-receipt">Açıq semestr: {esc(season_label(season))}</span> {quota} {tail}': '<span class="pill pill-receipt">Открытый семестр: {esc(season_label(season))}</span> {quota} {tail}',
        '**25% müraciəti:** kreditin cəmindən asılı olmayaraq ən çox **{MAX_SUBJECTS} fən** seçilə bilər. Qalan hüquq: **{remaining_25} fən**. Ən azı 1 fənn seçilməlidir; ikinci fənn istəyə bağlıdır.': '**Заявление 25%:** независимо от суммы кредитов можно выбрать не более **{MAX_SUBJECTS} предм.** Осталось: **{remaining_25} предм.** Нужно выбрать минимум 1 предмет; второй предмет необязателен.',
        'Gəlmədi növündə fənnlərin sayına limit yoxdur. Neçə fənn olduğunu seçin; hər fənn ayrı siyahıdan seçilir.': 'Для «Не явился» ограничения на количество предметов нет. Выберите количество предметов; каждый предмет выбирается из отдельного списка.',
        'Neçə fənn üçün Gəlmədi?': 'По скольким предметам «Не явился»?',
        'Artıq müraciət etdiyiniz fənlər siyahıda göstərilmir. Eyni fənn həm 25%, həm də Gəlmədi üçün seçilə bilməz.': 'Предметы, на которые вы уже подали заявление, в списке не показываются. Один и тот же предмет нельзя выбрать одновременно для 25% и для «Не явился».',
        '1-ci fənn (məcburi)': '1-й предмет (обязательно)',
        'Fənn seçin': 'Выберите предмет',
        '2-ci fənn (istəyə bağlı)': '2-й предмет (необязательно)',
        'Yalnız bir fənn istəyirsinizsə boş buraxın': 'Оставьте пустым, если нужен только один предмет',
        "{i + 1}-ci fənn ({'məcburi' if i == 0 else 'istəyə bağlı'})": "{i + 1}-й предмет ({'məcburi' if i == 0 else 'istəyə bağlı'})",
        'məcburi': 'обязательный',
        'istəyə bağlı': 'необязательный',
        'Bu fənni seçmək istəmirsinizsə boş buraxın': 'Оставьте пустым, если не хотите выбирать этот предмет',
        'Müraciət et': 'Подать заявление',
        '1-ci fənni seçin.': 'Выберите 1-й предмет.',
        'Ən azı bir fənn seçin.': 'Выберите хотя бы один предмет.',
        'Eyni fənni iki dəfə seçmək olmaz.': 'Один и тот же предмет нельзя выбрать дважды.',
        'Seçdiyiniz fənlərdən biri üçün artıq müraciət var (25% və ya Gəlmədi). Eyni fənn yenidən seçilə bilməz.': 'По одному из выбранных предметов уже есть заявление (25% или «Не явился»). Тот же предмет нельзя выбрать повторно.',
        'Aktiv 25% müraciətlərinin limiti dolub. Yeni müraciət üçün mövcud müraciətlərdən biri ləğv edilməlidir.': 'Лимит активных заявлений 25% исчерпан. Для нового заявления нужно отменить одно из существующих.',
        '25% müraciətində ən çox {fresh_remaining_25} fənn seçə bilərsiniz (kreditin cəmindən asılı deyil).': 'В заявлении 25% можно выбрать не более {fresh_remaining_25} предм. (независимо от суммы кредитов).',
        'Müvafiq sənədi yükləyin.': 'Загрузите соответствующий документ.',
        'Ödənişin qəbzini yükləyin.': 'Загрузите квитанцию об оплате.',
        'Qəbzi yükləyin.': 'Загрузите квитанцию.',
        'Fayl {MAX_RECEIPT_MB} MB-dan böyük ola bilməz.': 'Файл не может быть больше {MAX_RECEIPT_MB} МБ.',
        'Ərizə qaralaması yaradılmadı. Səbəb:': 'Черновик заявления не создан. Причина:',
        'Elektron ərizə yaradılmadı, müraciət saxlanılmadı. Səbəb:': 'Электронное заявление не создано, заявление не сохранено. Причина:',
        'Müraciət göndərilir, bir az gözləyin...': 'Заявление отправляется, пожалуйста, подождите...',
        'Elektron ərizə Drive-a yüklənmədi, müraciət saxlanılmadı. Səbəb:': 'Электронное заявление не загружено в Drive, заявление не сохранено. Причина:',
        'Qəbz Drive-a yüklənmədi, müraciət saxlanılmadı. Səbəb:': 'Квитанция не загружена в Drive, заявление не сохранено. Причина:',
        'Müraciət saxlanılmadı. Səbəb:': 'Заявление не сохранено. Причина:',
        "{student['name']} üçün {len(chosen)} fən üzrə ({kind}) müraciət yaradıldı.": "Для {student['name']} создано заявление ({kind}) по предметам: {len(chosen)}.",
        ' Qəbz tutor tərəfindən yüklənmədi.': ' Квитанция не загружена тьютором.',
        '<span class="pill pill-bad">Format tanınmadı</span>': '<span class="pill pill-bad">Формат не распознан</span>',
        '<span class="pill pill-ok">Açıqdır</span>': '<span class="pill pill-ok">Открыто</span>',
        '<span class="pill pill-neutral">Təyin edilməyib</span>': '<span class="pill pill-neutral">Не задано</span>',
        '<div class="card"><div class="lbl">Açıq semestr</div><div class="val">{esc(season)}</div>{season_pill}</div>': '<div class="card"><div class="lbl">Открытый семестр</div><div class="val">{esc(season)}</div>{season_pill}</div>',
        '<div class="card"><div class="lbl">Müraciət bitmə tarixi</div><div class="val">{esc(deadline_value)}</div>{dl_pill}</div>': '<div class="card"><div class="lbl">Срок подачи заявлений</div><div class="val">{esc(deadline_value)}</div>{dl_pill}</div>',
        "Semestr və bitmə tarixi Google Sheet-in 'Tutorlar' cədvəlindən oxunur. Dəyişiklik üçün həmin cədvəli redaktə edin.": 'Семестр и срок подачи читаются из листа «Tutorlar» Google Sheet. Чтобы их изменить, отредактируйте этот лист.',
        "Açıq semestr təyin edilməyib. Tutorlar cədvəlində 'Semestr' xanasını doldurun.": 'Открытый семестр не задан. Заполните ячейку «Semestr» на листе «Tutorlar».',
        "{student['name']} üçün müraciət yaradırsınız. Fənlər açıq semestrə və tələbənin ixtisasına görə göstərilir. 25% növündə maksimum 2 fən, Gəlmədi növündə limit yoxdur.": "Вы создаёте заявление для {student['name']}. Предметы показаны по открытому семестру и специальности студента. Для типа 25% — не более 2 предметов; для «Не явился» ограничения нет.",
        '<span class="pill pill-ok">Parol təyin edilib</span>': '<span class="pill pill-ok">Пароль задан</span>',
        '<span class="pill pill-neutral">Parol hələ təyin edilməyib</span>': '<span class="pill pill-neutral">Пароль ещё не задан</span>',
        '<div class="card"><div class="head"><div><div class="card-title">Parol idarəsi</div><div class="card-meta">Parolu sıfırladıqda tələbə növbəti girişdə qeydiyyat keçidinə yönləndiriləcək və orada yeni şifrə təyin edəcək.</div><div class="card-meta">Yeni şifrəni siz görmürsünüz.</div></div>{pill}</div></div>': '<div class="card"><div class="head"><div><div class="card-title">Управление паролем</div><div class="card-meta">При сбросе пароля студент при следующем входе будет перенаправлен на страницу регистрации, где задаст новый пароль.</div><div class="card-meta">Новый пароль вы не увидите.</div></div>{pill}</div></div>',
        'Parol artıq sıfırlanıb və ya hələ təyin edilməyib. Sıfırlamağa ehtiyac yoxdur.': 'Пароль уже сброшен или ещё не задан. Сброс не требуется.',
        'Parolu sıfırla': 'Сбросить пароль',
        "{student['name']} üçün mövcud parol silinəcək. Əminsinizmi?": "Текущий пароль для {student['name']} будет удалён. Вы уверены?",
        'Bəli, parolu sıfırla': 'Да, сбросить пароль',
        'Parol sıfırlanmadı. Səbəb:': 'Пароль не сброшен. Причина:',
        "{student['name']} üçün parol sıfırlandı. Tələbə qeydiyyat səhifəsindən yeni şifrə təyin etməlidir.": "Пароль для {student['name']} сброшен. Студент должен задать новый пароль на странице регистрации.",
        '<span class="pill pill-receipt">📎 Sənəd {n}</span>': '<span class="pill pill-receipt">📎 Документ {n}</span>',
        '<span class="pill pill-neutral">Sənəd yoxdur</span>': '<span class="pill pill-neutral">Документа нет</span>',
        '<span class="pill pill-receipt">🧾 Qəbz {n}</span>': '<span class="pill pill-receipt">🧾 Квитанция {n}</span>',
        '<span class="pill pill-neutral">Qəbz yoxdur</span>': '<span class="pill pill-neutral">Квитанции нет</span>',
        '<div class="head"><div><div class="card-title">Ödəniş {n} · {len(items)} fən</div><div class="card-meta">Müraciət tarixi: {esc(date_text)}</div></div><div class="pills">{kind_pill(app_kind(items[0]))}{tag}</div></div><div class="pills left">{counts_html(items)}</div>': '<div class="head"><div><div class="card-title">Оплата {n} · предметов: {len(items)}</div><div class="card-meta">Дата заявления: {esc(date_text)}</div></div><div class="pills">{kind_pill(app_kind(items[0]))}{tag}</div></div><div class="pills left">{counts_html(items)}</div>',
        '<div class="card k-{kind}"><div class="head"><div><div class="card-title">Hazırkı vəziyyət</div><div class="card-meta">Nəticə: <b>{esc(app[\'result\']) or \'—\'}</b></div><div class="card-meta">Qeydiyyat: {esc(app[\'date\'])}</div><div class="card-meta">İmtahan qeydi: <b>{esc(app.get(\'exam_note\')) or \'—\'}</b></div></div>{status_badge(app[\'status\'])}</div></div>': '<div class="card k-{kind}"><div class="head"><div><div class="card-title">Текущее состояние</div><div class="card-meta">Результат: <b>{esc(app[\'result\']) or \'—\'}</b></div><div class="card-meta">Регистрация: {esc(app[\'date\'])}</div><div class="card-meta">Примечание к экзамену: <b>{esc(app.get(\'exam_note\')) or \'—\'}</b></div></div>{status_badge(app[\'status\'])}</div></div>',
        'Hörmətli {tutor}, ': 'Уважаемый(ая) {tutor}, ',
        '{greet}universitetin müəyyən edilmiş qaydalarına əsasən, {field} maksimum {MAX_SCORE} ola bilər. {MAX_SCORE} baldan yuxarı nəticənin daxil edilməsinə icazə verilmir. Tərəfinizdən {typed} bal qeyd edildiyi üçün həmin nəticə sistemdə saxlanılmamışdır. Xahiş edirik, balı müvafiq qaydalara uyğun olaraq yenidən daxil edəsiniz.': '{greet}в соответствии с правилами университета, {field} может быть не больше {MAX_SCORE}. Балл выше {MAX_SCORE} не принимается. Поскольку вами указано {typed} баллов, этот результат не сохранён в системе. Пожалуйста, введите балл снова в соответствии с правилами.',
        '⚠️ Xəbərdarlıq': '⚠️ Предупреждение',
        'Giriş balını rəqəm kimi yazın (məsələn 72 və ya 72,5).': 'Введите балл при поступлении числом (например, 72 или 72,5).',
        'giriş balı': 'балл при поступлении',
        'imtahan balı': 'балл за экзамен',
        'Bu statusa keçid mümkün deyil.': 'Переход к этому статусу невозможен.',
        'Elektron ərizə Drive-a yüklənmədi, müraciət təsdiqlənmədi. Səbəb: {type(e).__name__}: {str(e)[:300]}': 'Электронное заявление не загружено в Drive, заявление не утверждено. Причина: {type(e).__name__}: {str(e)[:300]}',
        'Giriş balı': 'Балл при поступлении',
        '0–{MAX_SCORE} arası rəqəm yazın. Yazıb Enter basın və ya başqa xanaya keçin.': 'Введите число от 0 до {MAX_SCORE}. Введите и нажмите Enter или перейдите в другое поле.',
        'İmtahanda topladığı bal': 'Балл, полученный на экзамене',
        '0–{MAX_SCORE} arası rəqəm yazın. Aşağıdan Gəlmədi və ya i/q pozub seçilibsə bu xana boş qalır.': 'Введите число от 0 до {MAX_SCORE}. Если ниже выбрано «Не явился» или нарушение правил, это поле остаётся пустым.',
        'Xüsusi hal (imtahan)': 'Особый случай (экзамен)',
        'Yalnız biri seçilə bilər. İmtahan balı yazılıbsa bu seçim bağlanır.': 'Можно выбрать только одно. Если введён балл за экзамен, этот выбор блокируется.',
        'Giriş və imtahan balı yalnız təsdiqlənmiş müraciətdə yazılır.': 'Баллы при поступлении и за экзамен вносятся только для утверждённого заявления.',
        'Gəlmədi və ya i/q pozub yalnız biri seçilə bilər. Seçilibsə imtahan balı bağlanır; imtahan balı yazılıbsa bu seçim bağlanır.': 'Можно выбрать только «Не явился» или нарушение правил. Если что-то выбрано, балл за экзамен блокируется; если введён балл за экзамен, этот выбор блокируется.',
        "Nəticə (avtomatik): {res_now or '—'}   ·   İmtahan qeydi: {note_now or '—'}": "Результат (автоматически): {res_now or '—'}   ·   Примечание к экзамену: {note_now or '—'}",
        'Müraciətin statusu': 'Статус заявления',
        'Bu müraciətin statusu artıq son vəziyyətdədir və dəyişdirilə bilməz.': 'Статус этого заявления уже окончательный и не может быть изменён.',
        'Dəyişikliklər avtomatik yadda saxlanılır. Statusu geri qaytarmaq mümkün deyil.': 'Изменения сохраняются автоматически. Вернуть статус назад нельзя.',
        'Müvafiq sənəd': 'Соответствующий документ',
        'Ödəniş qəbzi': 'Квитанция об оплате',
        ' açılmadı. Drive icazələrini yoxlayın.': ' не удалось открыть. Проверьте права доступа к Drive.',
        'Sənəd': 'Документ',
        'Qəbz': 'Квитанция',
        'Bu fayl brauzerdə önizlənmir. Aşağıdakı düymə ilə yükləyib baxa bilərsiniz.': 'Этот файл нельзя просмотреть в браузере. Скачайте его кнопкой ниже и откройте.',
        'Sənədi yüklə': 'Скачать документ',
        'Qəbzi yüklə': 'Скачать квитанцию',
        'Məlumat tapılmadı': 'Информация не найдена',
        'Tyutor': 'Тьютор',
        'Tyutor tərəfindən manual olaraq əlavə edilib.': 'Добавлено тьютором вручную.',
        'Tələbə': 'Студент',
        'Tələbə özü müraciət edibdir.': 'Студент подал заявление сам.',
        'Ərizə hələ təsdiqlənməyib. Aşağıdakı önizləmə cari məlumatlardan hazırlanıb; tyutor təsdiqləyəndə Drive-a yüklənəcək.': 'Заявление ещё не утверждено. Предпросмотр ниже составлен по текущим данным; он будет загружен в Drive, когда тьютор его утвердит.',
        'Ərizəni yüklə': 'Скачать заявление',
        '📄 Elektron ərizə': '📄 Электронное заявление',
        '🧾 Ödəniş qəbzi': '🧾 Квитанция об оплате',
        '📎 Müvafiq sənəd': '📎 Соответствующий документ',
        'Elektron ərizə açılmadı. Səbəb: {type(e).__name__}: {str(e)[:300]}': 'Электронное заявление не удалось открыть. Причина: {type(e).__name__}: {str(e)[:300]}',
        'Seçdiyiniz fənlərdən biri üçün artıq müraciət var (25% və ya Gəlmədi). Qaralamanı ləğv edib yenidən seçin.': 'По одному из выбранных предметов уже есть заявление (25% или «Не явился»). Отмените черновик и выберите снова.',
        '25% müraciətində ən çox {remaining} fənn seçə bilərsiniz (kreditin cəmindən asılı deyil). Qaralamanı ləğv edib yenidən seçin.': 'В заявлении 25% можно выбрать не более {remaining} предм. (независимо от суммы кредитов). Отмените черновик и выберите снова.',
        '<div class="section">İlkin ərizə qaralaması</div>': '<div class="section">Предварительный черновик заявления</div>',
        'Ərizə hələ qəbul edilməyib. Qaralamaya baxın, sonra **Ərizəni imzala** basıb imzanızı çəkin. İmzalandıqdan sonra müraciətiniz qəbul olunur.': 'Заявление ещё не принято. Просмотрите черновик, затем нажмите **Подписать заявление** и поставьте подпись. После подписания заявление принимается.',
        '✍️ Ərizəni imzala': '✍️ Подписать заявление',
        'İmzanızı aşağıdakı sahəyə çəkin, sonra **İmzanı təsdiqlə** basın.': 'Нарисуйте подпись в поле ниже, затем нажмите **Подтвердить подпись**.',
        'Müraciət qəbul olunmadı. Səbəb:': 'Заявление не принято. Причина:',
        'Qaralamanı ləğv et': 'Отменить черновик',
        'Elektron ərizə göstərilə bilmədi. Səbəb: {type(e).__name__}: {str(e)[:200]}': 'Электронное заявление не удалось показать. Причина: {type(e).__name__}: {str(e)[:200]}',
        '<div class="section">Qəbzlər və elektron ərizələr</div>': '<div class="section">Квитанции и электронные заявления</div>',
        '📎 Müvafiq sənədə bax': '📎 Посмотреть соответствующий документ',
        '🧾 Qəbzə bax': '🧾 Посмотреть квитанцию',
        'Sənəd yüklənməyib.': 'Документ не загружен.',
        'Qəbz yüklənməyib.': 'Квитанция не загружена.',
        '✅ Ərizə imzalanıb və qəbul edilib ({signed})': '✅ Заявление подписано и принято ({signed})',
        'Bu tələbənin hələ müraciəti yoxdur.': 'У этого студента пока нет заявлений.',
        '<div class="section">Ödənişlər · fənnə klik edib statusa baxın</div>': '<div class="section">Оплаты · нажмите на предмет, чтобы увидеть статус</div>',
        'Tyutor tərəfindən müvafiq sənəd yüklənmədi.': 'Тьютор не загрузил соответствующий документ.',
        'Tyutor tərəfindən qəbz yüklənmədi.': 'Тьютор не загрузил квитанцию.',
        '📄 Ərizəyə bax': '📄 Посмотреть заявление',
        '<div class="ex-card"><div class="ex-card-top"><div class="ex-avatar">🧑\u200d🎓</div><div><div class="ex-name">{esc(s[\'name\'])}</div><div class="ex-fin">FİN: {esc(s[\'fin\'])}</div></div></div><div class="ex-chips"><span class="ex-chip">🎯 {esc(s[\'specialty\'])}</span><span class="ex-chip">📅 Kurs {esc(s[\'course\'])}</span><span class="ex-chip">👥 Qrup {esc(s[\'group\'])}</span><span class="ex-chip">🪙 {esc(s[\'payment_form\'])}</span><span class="ex-chip">🌐 {esc(s[\'language\'])}</span></div><div class="pills left">{counts_html(apps)}</div></div>': '<div class="ex-card"><div class="ex-card-top"><div class="ex-avatar">🧑\u200d🎓</div><div><div class="ex-name">{esc(s[\'name\'])}</div><div class="ex-fin">FIN: {esc(s[\'fin\'])}</div></div></div><div class="ex-chips"><span class="ex-chip">🎯 {esc(s[\'specialty\'])}</span><span class="ex-chip">📅 Курс {esc(s[\'course\'])}</span><span class="ex-chip">👥 Группа {esc(s[\'group\'])}</span><span class="ex-chip">🪙 {esc(s[\'payment_form\'])}</span><span class="ex-chip">🌐 {esc(s[\'language\'])}</span></div><div class="pills left">{counts_html(apps)}</div></div>',
        'Müraciətlər': 'Заявления',
        '25% və ya Gəlmədi imtahanı əlavə et': 'Добавить экзамен 25% или «Не явился»',
        '<div class="ex-card-top"><div class="ex-avatar">🧑\u200d🎓</div><div><div class="ex-name">{esc(s[\'name\'])}</div><div class="ex-fin">FİN: {esc(s[\'fin\'])}</div></div></div><div class="ex-chips"><span class="ex-chip">🎯 {esc(s[\'specialty\'])}</span><span class="ex-chip">📅 Kurs {esc(s[\'course\'])}</span></div><div class="pills left">{counts_html(m[\'apps\'])}</div>': '<div class="ex-card-top"><div class="ex-avatar">🧑\u200d🎓</div><div><div class="ex-name">{esc(s[\'name\'])}</div><div class="ex-fin">FIN: {esc(s[\'fin\'])}</div></div></div><div class="ex-chips"><span class="ex-chip">🎯 {esc(s[\'specialty\'])}</span><span class="ex-chip">📅 Курс {esc(s[\'course\'])}</span></div><div class="pills left">{counts_html(m[\'apps\'])}</div>',
        'Aç': 'Открыть',
        'Qrup {group}': 'Группа {group}',
        '← Qruplara qayıt': '← Назад к группам',
        '<div class="section">{esc(title)} · {len(applicants)} müraciət edən tələbə</div>': '<div class="section">{esc(title)} · подали заявление студентов: {len(applicants)}</div>',
        'Bu qrupda müraciət edən tələbə yoxdur.': 'В этой группе нет студентов, подавших заявление.',
        "Müraciəti olmayan tələbəyə müraciət əlavə etmək üçün 'Tələbə əlavə et' düyməsindən istifadə edin.": 'Чтобы добавить заявление студенту, у которого его нет, используйте кнопку «Добавить студента».',
        '<div class="section">Müraciət edən tələbələrin qrupları</div>': '<div class="section">Группы студентов, подавших заявления</div>',
        'Qrup {g}': 'Группа {g}',
        '<div class="ex-group-head" style="background:{grad};"><span>{esc(title)}</span><span class="ex-group-count">{len(applicants)} nəfər</span></div>': '<div class="ex-group-head" style="background:{grad};"><span>{esc(title)}</span><span class="ex-group-count">{len(applicants)} чел.</span></div>',
        'Qrupu aç': 'Открыть группу',
        'Hələ müraciət edən tələbə yoxdur. Tələbə əlavə et düyməsi ilə tapıb müraciət əlavə edə bilərsiniz.': 'Пока нет студентов, подавших заявление. Используйте кнопку «Добавить студента», чтобы найти студента и добавить заявление.',
        '← Qrupa qayıt': '← Назад к группе',
        "{m['student']['name']} · Qrup {m['student']['group'] or '—'} · {m['student']['fin']}": "{m['student']['name']} · Группа {m['student']['group'] or '—'} · {m['student']['fin']}",
        '<div class="section">Tələbə axtarışı</div>': '<div class="section">Поиск студента</div>',
        'Qrup nömrəsi, FİN kodu və ya ad-soyad yazın': 'Введите номер группы, FIN-код или ФИО',
        'Qrup nömrəsi, FİN kodu və ya ad-soyadın bir hissəsini yazın. Siyahı yazdıqca süzülür.': 'Введите номер группы, FIN-код или часть ФИО. Список фильтруется по мере ввода.',
        "Excel yükləmək üçün requirements.txt faylında 'openpyxl' olmalıdır.": "Для загрузки Excel в файле requirements.txt должна быть строка 'openpyxl'.",
        '⬇️ Müraciətləri Excel-ə yüklə ({len(rows)} təsdiqlənmiş sətir)': '⬇️ Скачать заявления в Excel (утверждённых строк: {len(rows)})',
        'Saxlanmadı: {label}. Səbəb: {message}. Ekran əvvəlki dəyərlərə qaytarıldı.': 'Не сохранено: {label}. Причина: {message}. Экран возвращён к предыдущим значениям.',
        'Tyutor məlumatı tapılmadı. Tutorlar cədvəlini yoxlayın.': 'Данные тьютора не найдены. Проверьте лист «Tutorlar».',
        'Sizin tələbələrinizə aid məlumat tapılmadı.': 'Данных по вашим студентам не найдено.',
        'Müraciət edən': 'Подавшие заявление',
        'Gözləyir': 'Ожидает',
        '✕ Axtarışı bağla': '✕ Закрыть поиск',
        '➕ Tələbə əlavə et': '➕ Добавить студента',
        'Tətbiq köhnə sheets.py ilə işləyir. Yeni sheets.py faylını yükləyin və tətbiqi yenidən başladın.': 'Приложение работает со старым файлом sheets.py. Загрузите новый sheets.py и перезапустите приложение.',
        'Çıxış': 'Выход',
        'gün': 'дн.',
        'saat': 'ч.',
        'dəqiqə': 'мин.',
        'saniyə': 'сек.',
        'Uzaqlaşdır': 'Уменьшить',
        'Yaxınlaşdır': 'Увеличить',
        'Sığdır': 'По размеру',
        'Təkər və ya barmaqla böyüdün': 'Прокрутите или сведите пальцы для масштаба',
        'İmza': 'Подпись',
        'İmzanızı buraya çəkin': 'Нарисуйте подпись здесь',
        'Təmizlə': 'Очистить',
        'İmzanı təsdiqlə': 'Подтвердить подпись',
        'Əvvəlcə imzanızı çəkin.': 'Сначала нарисуйте подпись.',
        'Parol': 'Пароль',
        'i/q pozub': 'Нарушение дисциплины',
        'Bu şəkil brauzerdə önizlənmir. Aşağıdakı düymə ilə yükləyib baxa bilərsiniz.': 'Это изображение нельзя просмотреть в браузере. Скачайте его кнопкой ниже и откройте.',
        'Qrupsuz': 'Без группы',
        'Status yoxdur': 'Статус отсутствует',
        '🔓 Daxil ol': '🔓 Войти',
        '🔐 Daxil ol': '🔐 Войти',
        'Müraciət qəbulu bitib, yeni müraciət etmək mümkün deyil. Əvvəlki müraciətlərinizin statusuna və sənədlərinə baxa bilərsiniz.': 'Приём заявлений завершён, подать новое заявление нельзя. Вы можете посмотреть статус и документы ваших прежних заявлений.',
        'Ləğv səbəbi': 'Причина отмены',
        'Ləğv səbəbi qeyd edilməyib.': 'Причина отмены не указана.',
        'Müraciətin niyə ləğv edildiyini qısaca yazın': 'Кратко напишите, почему заявление отменяется',
        "Bu səbəb tələbənin müraciətlərində görünəcək və Google Sheet-də 'Ləğv səbəbi' sütununa yazılacaq.": 'Эта причина будет видна студенту в его заявлениях и будет записана в столбец «Ləğv səbəbi» Google Sheet.',
        'Ləğvi təsdiqlə': 'Подтвердить отмену',
        "Ləğv etmək üçün səbəbi yazıb 'Ləğvi təsdiqlə' düyməsini basın. Ləğv edilmiş müraciət geri qaytarılmır. Fikrinizi dəyişsəniz, statusu başqa seçimə qaytarın.": 'Чтобы отменить, напишите причину и нажмите «Подтвердить отмену». Отменённое заявление восстановить нельзя. Если передумаете, верните статус на другой вариант.',
        'Ləğv səbəbini yazın: tələbə bu səbəbi müraciətlərində görəcək.': 'Напишите причину отмены: студент увидит её в своих заявлениях.',
        'Status yalnız irəli dəyişir. Dəyişiklik dərhal qəbul olunur. Ləğv etmək üçün səbəb yazmaq lazımdır.': 'Статус меняется только вперёд. Изменение применяется сразу. Для отмены необходимо указать причину.',
        'Salam,': 'Здравствуйте,',
    },
}


def main():
    apply_lang_from_query()
    inject_theme()

    if not sheets_ready():
        st.error("Tətbiq köhnə sheets.py ilə işləyir. Yeni sheets.py faylını yükləyin və tətbiqi yenidən başladın.")
        return

    show_score_notice()
    if st.session_state.get("role") is None:
        login_page()
        return

    _, lang_a, lang_b, lang_c, out = st.columns([5, 0.7, 0.7, 0.7, 1.3])
    lang_switch((lang_a, lang_b, lang_c))
    if out.button("Çıxış"):
        keep_lang = ui_lang()
        st.session_state.clear()
        st.session_state[UI_LANG_KEY] = keep_lang
        st.rerun()
        return

    if st.session_state["role"] == "student":
        student_page(st.session_state["fin"])
    else:
        tutor_page(st.session_state["tutor_name"])


main()
