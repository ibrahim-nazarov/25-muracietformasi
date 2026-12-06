import base64
import hashlib
import hmac
import io
import json
import math
import mimetypes
import re
import secrets as _secrets
import time
from collections import defaultdict
from datetime import datetime
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo

import streamlit as st
import streamlit.components.v1 as components

import sheets as db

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
    "Müraciətlərinizi və statusunuzu izləmək üçün <b>FİN kodunuzu</b> böyük hərflərlə yazın. "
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
.reg-banner { background: linear-gradient(135deg, #064E3B 0%, #16A34A 100%); padding: 40px 20px 46px 20px; border-radius: 20px; text-align: center; box-shadow: 0 15px 30px rgba(22,163,74,.25); margin-bottom: 22px; }
.reg-banner > * { position: relative; z-index: 1; }
.reg-banner-icon { font-size: 52px; margin-bottom: 10px; }
.reg-banner-title { color: #FFFFFF !important; font-size: 28px; font-weight: 900; letter-spacing: .6px; line-height: 1.2; margin: 0 0 8px 0; font-family: 'Manrope', 'Segoe UI', Roboto, sans-serif; text-wrap: balance; }
.reg-banner-line { border-top: 2px solid rgba(255,255,255,0.25); width: 80px; margin: 10px auto 14px auto; }
.reg-banner-sub { color: #FBBF24 !important; font-size: 18px; font-weight: 800; margin: 0; letter-spacing: 1px; text-shadow: 0px 2px 4px rgba(0,0,0,0.2); }
@media (max-width: 640px) { .reg-banner { padding: 25px 12px; } .reg-banner-icon { font-size: 40px; } .reg-banner-title { font-size: 20px; } }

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

.reg-info { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-bottom: 14px; }
.reg-info > div { border-radius: 16px; padding: 14px 16px; background: var(--card-bg); border: 1px solid var(--line); box-shadow: 0 8px 20px -14px rgba(6,78,59,.4); }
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

.notice { border-radius: 16px; padding: 16px 20px; margin-bottom: 12px; border: 1px solid var(--line); }
.notice-open { background: var(--card-bg); color: var(--ink); }
.notice-closed { background: #fee2e2; border-color: #fecaca; color: #7f1d1d; }
.notice-empty { background: #fef9c3; border-color: #fde68a; color: #713f12; }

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
  .reg-banner-title { font-size: 21px; letter-spacing: .4px; }
  input, textarea { font-size: 16px !important; }
  .stButton > button, .stDownloadButton > button, div[data-testid="stFormSubmitButton"] button { min-height: 46px; font-size: 16px; }
  div[data-testid="stFormSubmitButton"] button { width: 100%; }
  .stTabs [data-baseweb="tab-list"] { overflow-x: auto; }
  .stTabs [data-baseweb="tab"] p { font-size: 14px; white-space: nowrap; }
  .ex-group-head { font-size: 15px; }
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


def handle_student_login(fin_raw, pw_raw, remember=False):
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
        remember_login("student", fin, remember)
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
    elif kind == "register":
        register_card()


def countdown_source(until):
    return COUNTDOWN_TEMPLATE.replace("__TARGET__", until.replace(microsecond=0).isoformat())


def student_login_panel():
    status = portal_status(db.list_tutors())
    st.markdown(portal_info_html(status), unsafe_allow_html=True)

    if not status["is_open"]:
        if status["until"] is None:
            title, text = "Müraciət tarixi təyin edilməyib", "Tyutorunuz hələ müraciət bitmə tarixi qoymayıb."
        else:
            title, text = "Müraciət qəbulu dayandırılmışdır", f"Bitmə tarixi: {fmt_dt(status['until'])}"
        st.markdown(notice_html(title, text, "closed"), unsafe_allow_html=True)
        return

    st.markdown('<div class="reg-cd-title">Müraciət bitməsinə qalan vaxt</div>', unsafe_allow_html=True)
    components.html(countdown_source(status["until"]), height=112)
    st.markdown(f'<div class="info-note">{STUDENT_INTRO}</div>', unsafe_allow_html=True)

    render_pw_reveal("student_pw_show")
    with st.form("student_login_form"):
        fin_in = st.text_input("FİN kodu", key="login_fin_in", placeholder="FİN kodunuzu yazın")
        pw_in = st.text_input("Şifrə", key="login_pw_in", placeholder="Şifrənizi yazın")
        remember = st.checkbox("Bu cihazda məni yadda saxla (30 gün)", key="student_remember",
                               help="Növbəti dəfə avtomatik daxil olarsınız. Şifrə brauzerdə saxlanılmır.")
        go = st.form_submit_button("🔓 Daxil ol", type="primary", use_container_width=True)
    if go:
        handle_student_login(fin_in, pw_in, remember)
    show_login_message()


def tutor_login_panel():
    ex_paper_header("Tyutor girişi", "Tyutor kodunuzu daxil edin", "Giriş səhifəsi")
    render_pw_reveal("tutor_pw_show")
    with st.form("tutor_login_form"):
        code = st.text_input("Tyutor kodu", key="tutor_pw_in", placeholder="Tyutor kodunuzu daxil edin")
        remember = st.checkbox("Bu cihazda məni yadda saxla (30 gün)", key="tutor_remember",
                               help="Növbəti dəfə avtomatik daxil olarsınız. Kod brauzerdə saxlanılmır.")
        ok = st.form_submit_button("🔐 Daxil ol", type="primary", use_container_width=True)
    if ok:
        name = check_tutor_login(code)
        if name:
            st.session_state.update(role="tutor", tutor_name=name)
            remember_login("tutor", name, remember)
            st.rerun()
        st.error("❌ Tyutor kodu yanlışdır!")


# ---------- Cihazı yadda saxla (parol brauzerdə saxlanılmır; imzalı, müddətli token) ----------
REMEMBER_DAYS = 30
COOKIE_NAMES = {"student": "imt_student", "tutor": "imt_tutor"}


@st.cache_resource
def remember_secret():
    """Token imzası üçün açar. st.secrets-də REMEMBER_KEY varsa o, yoxdursa proses başlayanda təsadüfi."""
    try:
        configured = str(st.secrets.get("REMEMBER_KEY", "") or "")
    except Exception:
        configured = ""
    return configured or _secrets.token_hex(32)


def _password_fingerprint(role, ident):
    """Şifrənin izi (hash-ın SHA-256-sı). Parol dəyişəndə köhnə token etibarsız olur."""
    if role == "student":
        stored = db.get_password_hash(ident)
        if not stored or password_state(stored) == "empty":
            return None
        source = stored
    else:
        tutor = find_tutor(ident)
        if not tutor:
            return None
        source = tutor["password"]
    return hashlib.sha256(str(source).encode("utf-8")).hexdigest()


def _sign(payload, fingerprint):
    key = remember_secret().encode("utf-8")
    return hmac.new(key, f"{payload}|{fingerprint}".encode("utf-8"), hashlib.sha256).hexdigest()


def make_remember_token(role, ident, now=None):
    """role|ident|bitmə_vaxtı imzalanır. Parol token-də yazılmır."""
    fingerprint = _password_fingerprint(role, ident)
    if fingerprint is None:
        return None
    expires = int((time.time() if now is None else now) + REMEMBER_DAYS * 86400)
    payload = f"{role}|{ident}|{expires}"
    body = base64.urlsafe_b64encode(payload.encode("utf-8")).decode("ascii").rstrip("=")
    return f"{body}.{_sign(payload, fingerprint)}"


def verify_remember_token(token, role):
    """Düzgündürsə FIN (tələbə) və ya tyutor adı; əks halda None."""
    try:
        body, sig = str(token).rsplit(".", 1)
        payload = base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)).decode("utf-8")
        token_role, rest = payload.split("|", 1)
        ident, expires = rest.rsplit("|", 1)
        if token_role != role or int(expires) < time.time():
            return None
        fingerprint = _password_fingerprint(role, ident)
        if fingerprint is None or not hmac.compare_digest(_sign(payload, fingerprint), sig):
            return None
        return ident
    except Exception:
        return None


def auto_login_from_cookie():
    """Cihaz yadda saxlanıbsa və token düzgündürsə, giriş səhifəsi göstərilmir."""
    if st.session_state.get("_suppress_auto"):
        return False
    try:
        cookies = st.context.cookies
    except Exception:
        return False
    for role in ("student", "tutor"):
        ident = verify_remember_token(cookies.get(COOKIE_NAMES[role]) or "", role)
        if ident:
            if role == "student":
                st.session_state.update(role="student", fin=ident, login_msg=None)
            else:
                st.session_state.update(role="tutor", tutor_name=ident)
            return True
    return False


def cookie_js(name, value, max_age):
    """Brauzerdə cookie yazan və ya silən kiçik skript (görünməz iframe-də işləyir)."""
    return (
        "<script>(function(){"
        "var s='" + name + "=" + value + "; max-age=" + str(max_age) + "; path=/; SameSite=Lax';"
        "try{window.parent.document.cookie=s;}catch(e){document.cookie=s;}"
        "})();</script>"
    )


def remember_login(role, ident, remember):
    """Uğurlu girişdən sonra: yadda saxlanırsa cookie yazılır, yoxdursa köhnə cookie silinir."""
    st.session_state.pop("_suppress_auto", None)
    token = make_remember_token(role, ident) if remember else None
    if token:
        st.session_state["_cookie_js"] = cookie_js(COOKIE_NAMES[role], token, REMEMBER_DAYS * 86400)
    else:
        st.session_state["_cookie_js"] = cookie_js(COOKIE_NAMES[role], "", 0)


def forget_devices():
    """Çıxışda hər iki cookie silinir və avtomatik giriş bu sessiyada dayandırılır."""
    st.session_state["_cookie_js"] = "".join(cookie_js(n, "", 0) for n in COOKIE_NAMES.values())
    st.session_state["_suppress_auto"] = True


def flush_cookie_js():
    js = st.session_state.pop("_cookie_js", None)
    if js:
        components.html(js, height=0)


def login_page():
    # Tyutor girişi sol yuxarıda açılan pəncərədədir: defolt olaraq bağlıdır, klik edəndə açılır
    left, _ = st.columns([1, 3])
    with left:
        with st.popover("🔐 Tyutor girişi", use_container_width=True):
            tutor_login_panel()

    st.markdown(banner_html(), unsafe_allow_html=True)
    _, mid, _ = st.columns([1, 1.6, 1])
    with mid:
        student_login_panel()


# ---------- Tələbə ----------

def apply_form(student, tutor):
    season = tutor["season"] if tutor else ""
    deadline = tutor["deadline"] if tutor else None

    if deadline is None:
        st.info("Tyutor hələ müraciət tarixi təyin etməyib. Müraciət hazırda mümkün deyil.")
        return
    if datetime.now(BAKU) >= deadline:
        st.info("Müraciət tarixi bitmişdir.")
        return
    if season_key(season) == "":
        st.info("Tyutorunuz hələ açıq semestr seçməyib. Müraciət hazırda mümkün deyil.")
        return

    application_form(student, season, "apply_form", deadline, True, False)


def student_app_card(a):
    return (
        '<div class="card"><div class="head"><div>'
        f'<div class="card-title">{esc(a["subject"])}</div>'
        f'<div class="card-meta">{esc(a["semester"])} · {esc(a["credits"])} kredit · {esc(a["date"])}</div>'
        f'</div><div class="pills">{kind_pill(app_kind(a))}{status_pill(a["status"])}</div></div>'
        f'{progress_html(a["status"])}</div>'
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

    flash = st.session_state.pop("flash", None)
    if flash:
        st.success(flash)

    tab_new, tab_mine = st.tabs(["Yeni müraciət", "Müraciətlərim"])
    with tab_new:
        apply_form(student, tutor)
    with tab_mine:
        my_applications(fin)


# ---------- Müraciət formu (tələbə və tutor üçün ortaq) ----------

def subject_options(student, season, active):
    """Açıq semestrin, tələbənin ixtisasının və hələ götürülməmiş fənlərin siyahısı."""
    taken = {(a["subject"], a["semester"]) for a in active}
    by_key = {}
    for s in db.list_subjects(student["specialty_code"]):
        if season_key(s["semester"]) != season_key(season):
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
        st.caption("25% — ən çox 2 fən (ləğv olunmamış 25% fənləri də bu limitə daxildir). Gəlmədi — fənn sayına limit yoxdur. Fənlər açıq semestrə aiddir.")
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
        upload_label = "Ödənişin qəbzi (istəyə bağlı)"
        upload_help = "Boş buraxsanız, müraciət 'Tyutor tərəfindən qəbz yüklənmədi' kimi qeyd olunacaq."
    else:
        tail = '<span class="pill pill-ok">Müraciət açıqdır</span>'   # tələbəyə vaxt göstərilmir
        upload_label = "Ödənişin qəbzi (PDF, JPG və ya PNG)"
        upload_help = "Seçdiyiniz bütün fənnlər üçün bir qəbz yükləyin."

    if by_tutor and kind == KIND_ABSENT:
        upload_label = "Müvafiq ərizə və ya sənədi yükləyin"
        upload_help = "Gəlmədi növündə ərizə və ya sənəd əlavə edin. Yüklənmədikdə müraciət sənədsiz qeyd olunacaq."

    quota = (f'<span class="pill pill-received">Qalan hüquq: {remaining_25} fən</span>' if limited
             else '<span class="pill pill-kindabs">Limit yoxdur</span>')
    st.markdown(
        f'<span class="pill pill-receipt">Açıq semestr: {esc(season_label(season))}</span> '
        f'{quota} {tail}',
        unsafe_allow_html=True,
    )
    if limited:
        st.caption("Ən azı 1 fənn seçilməlidir. İkinci fənn istəyə bağlıdır.")
    else:
        st.caption("Gəlmədi növündə fənnlərin sayına limit yoxdur. Neçə fənn olduğunu seçin; hər fənn ayrı siyahıdan seçilir.")
        count = int(st.number_input(
            "Neçə fənn üçün Gəlmədi?",
            min_value=1, max_value=len(keys), value=min(2, len(keys)), step=1,
            key=f"{form_key}_count",
        ))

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
    if limited and len(chosen_keys) > remaining_25:
        problems.append(f"Ən çox {remaining_25} fənn seçə bilərsiniz.")
    if receipt is None and not by_tutor:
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
        }
        for s in chosen
    ]

    try:
        db.create_applications(
            records,
            receipt_bytes=receipt.getvalue() if receipt is not None else None,
            receipt_name=file_name,
        )
    except Exception as e:
        st.error("Müraciət saxlanılmadı. Səbəb:")
        st.code(f"{type(e).__name__}: {str(e)[:800]}")
        return

    if by_tutor:
        msg = f"{student['name']} üçün {len(chosen)} fən üzrə ({kind}) müraciət yaradıldı."
        if receipt is None:
            msg += " Qəbz tutor tərəfindən yüklənmədi."
    else:
        msg = f"{len(chosen)} fən üzrə müraciətiniz qəbul edildi."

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
    """Tyutor tələbə adından müraciət yaradır. Tarix məhdudiyyəti yoxdur, qəbz istəyə bağlıdır."""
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

def payment_header_html(n, items, date_text, receipt):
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
    """Bal 0–50 aralığından kənardırsa: tutorun adı, yazdığı rəqəm və hansı xananın səhv olduğu."""
    tutor = st.session_state.get("tutor_name") or ""
    greet = f"Hörmətli {tutor}, " if tutor else ""
    return (f"{greet}{field} 0-dan {MAX_SCORE}-yə qədər (daxil olmaqla) ola bilər. "
            f"Siz {typed} yazmısınız, bu bal saxlanılmadı.")


def save_application(app):
    """Hər dəyişiklikdə işə düşür. Yazma arxa planda gedir, ekran dərhal yenilənir.
    Bal yalnız təsdiqlənmiş müraciətdə yazılır."""
    row = app["row"]
    app = db.with_pending(app)
    errors = []
    desired = {}

    if app["status"] == STATUS_APPROVED:
        entry_text = str(st.session_state.get(_wk("entry", row), "") or "").strip()
        entry = to_number(entry_text)
        if entry_text and entry is None:
            errors.append("Giriş balını rəqəm kimi yazın (məsələn 72 və ya 72,5).")
        if entry is not None and not (0 <= entry <= MAX_SCORE):
            errors.append(score_range_error("giriş balı", entry_text))
        exam_text = str(st.session_state.get(_wk("exam", row), "") or "")
        codes = code_selection(row, exam_text, app.get("exam_score"))
        exam_cell, exam_error = build_exam_cell(codes, exam_text)
        if exam_error:
            errors.append(exam_error)
        if not codes and not exam_error:
            exam_number = to_number(exam_text)
            if exam_number is not None and not (0 <= exam_number <= MAX_SCORE):
                errors.append(score_range_error("imtahan balı", exam_text.strip()))
        if not errors:
            flags, exam = exam_facts(exam_cell)
            result, note = evaluate_exam(entry, exam, flags)
            desired = {"entry_score": fmt_number(entry), "exam_score": exam_cell,
                       "result": result, "exam_note": note}

    new_status = st.session_state.get(_wk("status", row), app["status"])
    if new_status not in allowed_statuses(app["status"]):
        errors.append("Bu statusa keçid mümkün deyil.")
    if errors:
        st.session_state[f"err_{row}"] = " ".join(errors)
        st.session_state[f"ver_{row}"] = st.session_state.get(f"ver_{row}", 0) + 1   # xanalar saxlanmış dəyərə qayıtsın
        return

    desired["status"] = new_status
    updates = {k: v for k, v in desired.items() if str(v) != str(app.get(k, "") or "")}
    if updates:
        db.queue_application_update(row, updates, label=f"{app['name']} · {app['subject']}")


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

    st.selectbox(
        "Müraciətin statusu",
        options,
        index=options.index(current),
        key=_wk("status", row),
        format_func=lambda s: TUTOR_STATUS_LABEL.get(s, s),
        on_change=save_application,
        args=(app,),
        disabled=len(options) == 1,
        help="Status yalnız irəli dəyişir. Dəyişiklik dərhal qəbul olunur.",
    )
    if len(options) == 1:
        st.caption("Bu müraciətin statusu artıq son vəziyyətdədir və dəyişdirilə bilməz.")
    else:
        st.caption("Dəyişikliklər avtomatik yadda saxlanılır. Statusu geri qaytarmaq mümkün deyil.")


def receipt_panel(link, key):
    """Ödəniş qəbzi: önizləmə, yaxınlıq və yükləmə. Bir ödənişə aid qəbz yalnız bir dəfə göstərilir."""
    st.markdown(
        '<div class="lbl" style="margin-bottom:8px">Ödəniş qəbzi</div>',
        unsafe_allow_html=True,
    )

    try:
        data, mime = db.get_receipt(link)
    except Exception:
        st.error("Qəbz açılmadı. Drive icazələrini yoxlayın.")
        return

    zoom = st.slider(
        "Yaxınlıq (%)",
        min_value=50,
        max_value=300,
        value=100,
        step=10,
        key=f"zoom_{key}",
    )

    if mime == "application/pdf":
        b64 = base64.b64encode(data).decode()
        components.html(
            f'<iframe src="data:application/pdf;base64,{b64}#zoom={zoom}" '
            f'style="width:100%;height:600px;border:none;border-radius:14px;"></iframe>',
            height=620,
        )
    elif mime.startswith("image/"):
        st.image(data, width=int(480 * zoom / 100))

    ext = mimetypes.guess_extension(mime) or ""
    st.download_button(
        "Qəbzi yüklə",
        data,
        file_name=f"qebz_{key}{ext}",
        mime=mime,
        key=f"dl_{key}",
    )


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
        date_text = items[0]["date"] or "—"
        pay_key = f"{student_fin}_{min(a['row'] for a in items)}"

        with st.container(border=True):
            st.markdown(
                payment_header_html(n, items, date_text, receipt),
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
                    receipt_panel(receipt, key=pay_key)
                else:
                    st.warning("Tyutor tərəfindən qəbz yüklənmədi.")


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
REQUIRED_SHEET_KEYS = ("kind", "exam_note", "result", "status", "entry_score", "exam_score")


def sheets_ready():
    """sheets.py köhnədirsə (yeni sütun və ya funksiya yoxdursa) tətbiq aydın xəbər verir."""
    return (all(k in db.APP_COLS for k in REQUIRED_SHEET_KEYS)
            and hasattr(db, "queue_application_update"))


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
    dv_exam = DataValidation(
        type="custom",
        formula1=(f'OR(AND(ISNUMBER({exm}2),{exm}2>=0,{exm}2<={MAX_SCORE}),{exm}2="",'
                  f'ISNUMBER(SEARCH("{NOTE_ABSENT}",{exm}2)),ISNUMBER(SEARCH("{NOTE_VIOLATION}",{exm}2)))'),
        allow_blank=True, showErrorMessage=True, errorTitle="Yanlış dəyər",
        error=f"İmtahan balı 0-dan {MAX_SCORE}-yə qədər rəqəm olmalıdır, ya da '{NOTE_ABSENT}' və ya '{NOTE_VIOLATION}' yazın.",
    )
    ws.add_data_validation(dv_entry)
    dv_entry.add(f"{ent}2:{ent}{last}")
    ws.add_data_validation(dv_exam)
    dv_exam.add(f"{exm}2:{exm}{last}")

    # Yalnız giriş və imtahan balı əl ilə yazılır; Nəticə və İmtahan qeydi qorunur
    for r in range(2, last + 1):
        for k in EDITABLE_EXPORT_KEYS:
            ws[f"{col[k]}{r}"].protection = Protection(locked=False)
    ws.protection.sheet = True
    ws.protection.formatColumns = False
    if password:
        ws.protection.set_password(password)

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


def apply_write_errors():
    """Arxa planda yazma xətaları: ekranı əvvəlki dəyərlərə qaytarır və səbəbi göstərir."""
    for row, (label, message) in db.pop_all_write_errors().items():
        st.session_state[f"ver_{row}"] = st.session_state.get(f"ver_{row}", 0) + 1
        st.error(f"Saxlanmadı: {label}. Səbəb: {message}. Ekran əvvəlki dəyərlərə qaytarıldı.")


@st.fragment(run_every=2)
def write_watch():
    """Yalnız yazma xətası olanda səhifəni yeniləyir; əks halda heç nə dəyişmir."""
    if db.has_write_errors():
        st.rerun()


def tutor_page(tutor_name):
    tutor = find_tutor(tutor_name)
    if tutor is None:
        st.error("Tyutor məlumatı tapılmadı. Tutorlar cədvəlini yoxlayın.")
        return

    tyutor_hero(tutor_name)
    apply_write_errors()
    write_watch()

    flash = st.session_state.pop("flash", None)
    if flash:
        st.success(flash)

    tutor_info_cards(tutor)

    roster = build_roster(tutor_name)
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

def main():
    inject_theme()

    if not sheets_ready():
        st.error("Tətbiq köhnə sheets.py ilə işləyir. Yeni sheets.py faylını yükləyin və tətbiqi yenidən başladın.")
        return

    flush_cookie_js()
    if st.session_state.get("role") is None and not auto_login_from_cookie():
        login_page()
        return

    _, out = st.columns([6, 1])
    if out.button("Çıxış"):
        st.session_state.clear()
        forget_devices()
        st.rerun()

    if st.session_state["role"] == "student":
        student_page(st.session_state["fin"])
    else:
        tutor_page(st.session_state["tutor_name"])


main()
