import base64
import hashlib
import hmac
import mimetypes
import re
import secrets
from collections import defaultdict
from datetime import datetime
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo

import streamlit as st
import streamlit.components.v1 as components

import sheets as db

st.set_page_config(page_title="25% ödəniş müraciəti", page_icon="🎓", layout="wide")

BAKU = ZoneInfo("Asia/Baku")
MAX_RECEIPT_MB = 10
MAX_SUBJECTS = 2
LIVE_REFRESH_SECONDS = 5
MIN_PASSWORD_LEN = 6
PBKDF2_ITERATIONS = 200_000
UNGROUPED = "Qrupsuz"

STATUS_RECEIVED = "Müraciətiniz qəbul edildi"
STATUS_REVIEW = "Müraciətinizə baxılır"
STATUS_APPROVED = "Müraciətiniz təsdiq edildi"
STATUS_CANCELLED = "Müraciətiniz ləğv edildi"
STATUSES = [STATUS_RECEIVED, STATUS_REVIEW, STATUS_APPROVED, STATUS_CANCELLED]

# Tutor tərəfi: yalnız irəli keçid. Cari status və ondan sonrakılar göstərilir.
# Təsdiqlənmiş müraciət dəyişmir, ləğv edilmiş müraciət də dəyişmir.
STATUS_FLOW = {
    STATUS_RECEIVED: [STATUS_RECEIVED, STATUS_REVIEW, STATUS_APPROVED, STATUS_CANCELLED],
    STATUS_REVIEW: [STATUS_REVIEW, STATUS_APPROVED, STATUS_CANCELLED],
    STATUS_APPROVED: [STATUS_APPROVED],
    STATUS_CANCELLED: [STATUS_CANCELLED],
}

# Tələbə tərəfi (izləmə xətti dəyişməyib)
STUDENT_STATUS_CLASS = {
    STATUS_RECEIVED: "pill-received",
    STATUS_REVIEW: "pill-review",
    STATUS_APPROVED: "pill-approved",
    STATUS_CANCELLED: "pill-cancelled",
}
PROGRESS_STEPS = [STATUS_RECEIVED, STATUS_REVIEW, STATUS_APPROVED]
PROGRESS_LABELS = ["Qəbul", "Baxılır", "Təsdiq"]

# Tutor tərəfi: rəng nişanı (status_kind üzrə)
KIND_EMOJI = {"ok": "🟢", "wait": "🟡", "bad": "🔴"}

SEASONS = ["Payız", "Yaz"]
SEASON_NONE = "Seçilməyib"

APP_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&display=swap');

html, body, .stApp { font-family: 'Manrope', 'Segoe UI', Roboto, sans-serif; }
#MainMenu, footer { visibility: hidden; }
.block-container { padding-top: 1.5rem; padding-bottom: 3rem; max-width: 1180px; }

/* Səhifə başlığı */
.topbar {
  border-radius: 20px; padding: 24px 28px; margin-bottom: 1.25rem; color: #fff;
  background: radial-gradient(circle at 92% 0%, rgba(255,255,255,.22), transparent 42%),
              linear-gradient(120deg, #1e1b4b 0%, #3730a3 58%, #4f46e5 100%);
  box-shadow: 0 16px 36px -18px rgba(55,48,163,.8);
}
.topbar .eyebrow { font-size: .72rem; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; opacity: .8; }
.topbar h1 { color: #fff; font-size: 1.6rem; font-weight: 800; margin: .25rem 0 0; letter-spacing: -.01em; }
.topbar p { margin: .3rem 0 0; opacity: .88; font-size: .93rem; }

/* Kartlar */
.card { border-radius: 16px; padding: 16px 18px; margin-bottom: 12px; border: 1px solid rgba(127,127,127,.2); background: rgba(127,127,127,.04); }
.card.k-ok { border-left: 5px solid #16a34a; }
.card.k-wait { border-left: 5px solid #eab308; }
.card.k-bad { border-left: 5px solid #dc2626; }
.card-title { font-weight: 800; font-size: 1.02rem; }
.card-meta { font-size: .86rem; opacity: .72; margin-top: 3px; }
.gtitle { font-size: 1.25rem; font-weight: 800; }
.gsub { font-size: .86rem; opacity: .75; margin: 4px 0 10px; }
.lbl { font-size: .72rem; text-transform: uppercase; letter-spacing: .08em; font-weight: 700; opacity: .65; }
.val { font-size: 1.15rem; font-weight: 800; margin: 2px 0 8px; }
.head { display: flex; justify-content: space-between; gap: 12px; align-items: flex-start; flex-wrap: wrap; }
.pills { display: flex; gap: 6px; flex-wrap: wrap; justify-content: flex-end; }
.pills.left { justify-content: flex-start; margin-top: 8px; }
.section { font-size: .78rem; text-transform: uppercase; letter-spacing: .1em; font-weight: 800; opacity: .6; margin: 1rem 0 .6rem; }

/* Açılan fənn pəncərələri */
div[data-testid="stExpander"] { border-radius: 16px !important; border: 1px solid rgba(127,127,127,.22) !important; margin-bottom: .6rem; overflow: hidden; }
div[data-testid="stExpander"] summary p { font-weight: 700; font-size: .97rem; }

/* Statuslar */
.pill { display: inline-flex; align-items: center; gap: 6px; padding: 4px 11px; border-radius: 999px; font-size: .78rem; font-weight: 700; white-space: nowrap; }
.pill-wait { background: #fef08a; color: #713f12; }
.pill-ok { background: #bbf7d0; color: #14532d; }
.pill-bad { background: #fecaca; color: #7f1d1d; }
.pill-neutral { background: rgba(127,127,127,.16); }
.pill-receipt { background: #ede9fe; color: #5b21b6; }
.pill-received { background: #e0e7ff; color: #3730a3; }
.pill-review { background: #fef3c7; color: #92400e; }
.pill-approved { background: #dcfce7; color: #166534; }
.pill-cancelled { background: #fee2e2; color: #991b1b; }

/* Tələbə izləmə xətti (dəyişməyib) */
.steps { display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; margin-top: 14px; }
.step { height: 6px; border-radius: 999px; background: rgba(127,127,127,.22); }
.step.on { background: linear-gradient(90deg, #6366f1, #a855f7); }
.step-labels { display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; font-size: .74rem; opacity: .7; margin-top: 6px; }

.stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; margin-bottom: 1rem; }
.stat { border-radius: 16px; padding: 14px 16px; border: 1px solid rgba(127,127,127,.2); }
.stat .v { font-size: 1.5rem; font-weight: 800; line-height: 1.1; }
.stat .l { font-size: .8rem; opacity: .7; margin-top: 4px; }

.notice { border-radius: 16px; padding: 16px 20px; margin-bottom: 12px; border: 1px solid rgba(127,127,127,.2); }
.notice-open { background: linear-gradient(135deg, rgba(79,70,229,.10), rgba(124,58,237,.08)); }
.notice-closed { background: #fee2e2; border-color: #fecaca; color: #7f1d1d; }
.notice-empty { background: #fef9c3; border-color: #fde68a; color: #713f12; }
.cd-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin-top: 10px; }
.cd { border-radius: 14px; padding: 12px 6px; text-align: center; border: 1px solid rgba(127,127,127,.18); background: rgba(127,127,127,.08); }
.cd-v { font-size: 1.8rem; font-weight: 800; line-height: 1; font-variant-numeric: tabular-nums; }
.cd-l { font-size: .76rem; opacity: .7; margin-top: 6px; }

/* Giriş */
.brand { text-align: center; margin: 1.2rem 0 1rem; }
.brand .logo { width: 58px; height: 58px; margin: 0 auto 10px; border-radius: 18px; display: flex; align-items: center; justify-content: center; font-size: 1.7rem; background: linear-gradient(135deg, #4338ca, #7c3aed); box-shadow: 0 10px 24px -10px rgba(67,56,202,.8); }
.brand h2 { font-size: 1.3rem; font-weight: 800; margin: 0; }
.brand p { font-size: .88rem; opacity: .7; margin: 4px 0 0; }
.auth-title { font-size: 1.2rem; font-weight: 800; }
.auth-sub { font-size: .88rem; opacity: .7; margin: 2px 0 12px; }

div[data-testid="stForm"] { border-radius: 20px; border: 1px solid rgba(127,127,127,.2); padding: 1.4rem 1.5rem 1.2rem; box-shadow: 0 14px 34px -22px rgba(0,0,0,.35); }
div[data-testid="stFormSubmitButton"] button, .stButton > button { border-radius: 12px; font-weight: 700; }
button[role="tab"] { font-weight: 700 !important; }

@media (max-width: 640px) {
  .block-container { padding: 1rem 1rem 2rem; }
  .topbar { padding: 20px; }
  .topbar h1 { font-size: 1.3rem; }
  .cd-v { font-size: 1.4rem; }
}
</style>
"""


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


def status_pill(status):
    """Tələbə tərəfi."""
    cls = STUDENT_STATUS_CLASS.get(status, "pill-received")
    return f'<span class="pill {cls}">{esc(status)}</span>'


def status_badge(status):
    """Tutor tərəfi: yaşıl (təsdiq), sarı (gözləyir), qırmızı (ləğv)."""
    return f'<span class="pill pill-{status_kind(status)}">{esc(status) or "Status yoxdur"}</span>'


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


def countdown_html(deadline, now):
    total = int((deadline - now).total_seconds())
    days, rem = divmod(total, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, seconds = divmod(rem, 60)
    cells = "".join(
        f'<div class="cd"><div class="cd-v">{v:02d}</div><div class="cd-l">{label}</div></div>'
        for v, label in [(days, "gün"), (hours, "saat"), (minutes, "dəqiqə"), (seconds, "saniyə")]
    )
    return (
        '<div class="notice notice-open">'
        '<div class="card-title">Müraciət üçün qalan vaxt</div>'
        f'<div class="card-meta">Bitmə tarixi: {esc(fmt_dt(deadline))}</div>'
        f'<div class="cd-grid">{cells}</div></div>'
    )


def to_number(text):
    text = (text or "").strip().replace(",", ".")
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def fmt_number(value):
    if value is None:
        return ""
    return str(int(value)) if float(value).is_integer() else str(value)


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


def find_tutor(name):
    for t in db.list_tutors():
        if t["name"] == name:
            return t
    return None


def is_deadline_open(tutor):
    return bool(tutor and tutor["deadline"] and datetime.now(BAKU) < tutor["deadline"])


def check_tutor_login(password):
    password = (password or "").strip()
    if not password:
        return None
    for tutor in db.list_tutors():
        if hmac.compare_digest(password.encode(), tutor["password"].encode()):
            return tutor["name"]
    return None


def hash_password(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password, stored):
    try:
        algo, iterations, salt_hex, digest_hex = stored.split("$")
        if algo != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode(), bytes.fromhex(salt_hex), int(iterations)
        )
        return hmac.compare_digest(digest.hex(), digest_hex)
    except (ValueError, AttributeError, TypeError):
        return False


def payment_key(a):
    """Eyni ödənişə aid sətirləri tapır.
    Əsas açar qəbz linkidir. Qəbz yoxdursa, eyni tarix-saniyəyə düşən sətirlər birləşdirilir."""
    if a["receipt"]:
        return ("link", a["receipt"])
    if a["date"]:
        return ("date", a["date"])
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


# ---------- Giriş ----------

def set_login_view(view):
    st.session_state["login_view"] = view


def brand_block():
    st.markdown(
        '<div class="brand"><div class="logo">🎓</div>'
        '<h2>25% ödəniş müraciəti</h2><p>Müraciət portalı</p></div>',
        unsafe_allow_html=True,
    )


def student_login_form():
    with st.form("student_login"):
        st.markdown(
            '<div class="auth-title">Tələbə girişi</div>'
            '<div class="auth-sub">FIN kodunuz və parolunuzla daxil olun</div>',
            unsafe_allow_html=True,
        )
        fin = st.text_input("FIN kod")
        password = st.text_input(
            "Parol",
            type="password",
            help="İlk daxilolmada parol FIN kodunuzdur. Sonra öz parolunuzla daxil olun.",
        )
        ok = st.form_submit_button("Daxil ol", type="primary", use_container_width=True)

    if not ok:
        return

    fin_n = fin.strip().upper()
    pw = password.strip()
    student = db.get_student(fin_n) if fin_n else None
    stored = db.get_password_hash(fin_n) if student else ""

    if student and not stored and pw.upper() == fin_n:
        # İlk daxilolma və ya tutor tərəfindən sıfırlanmış parol
        st.session_state["setup_fin"] = fin_n
        st.rerun()
    if student and stored and verify_password(pw, stored):
        st.session_state.update(role="student", fin=fin_n)
        st.rerun()
    st.error("FIN kod və ya parol yanlışdır.")


def tutor_login_form():
    with st.form("tutor_login"):
        st.markdown(
            '<div class="auth-title">Tutor girişi</div>'
            '<div class="auth-sub">Tutor kodunuzu daxil edin</div>',
            unsafe_allow_html=True,
        )
        password = st.text_input(
            "Tutor kodu",
            type="password",
            help="Tutorunuzun şəxsi kodu (parolu).",
        )
        ok = st.form_submit_button("Daxil ol", type="primary", use_container_width=True)

    if ok:
        name = check_tutor_login(password)
        if name:
            st.session_state.update(role="tutor", tutor_name=name)
            st.rerun()
        st.error("Tutor kodu yanlışdır.")


def setup_password_form(fin):
    st.markdown(
        notice_html(
            "Yeni parol təyin edin",
            "İlk daxilolmanız üçün FIN kodunuz parol kimi qəbul edildi. Davam etmək üçün yeni parol yaradın.",
            "open",
        ),
        unsafe_allow_html=True,
    )
    with st.form("setup_password"):
        new_pw = st.text_input(
            "Yeni parol", type="password", help=f"Ən azı {MIN_PASSWORD_LEN} simvol"
        )
        confirm = st.text_input("Yeni parolu təsdiq edin", type="password")
        save = st.form_submit_button("Parolu təsdiq et", type="primary", use_container_width=True)

    if st.button("← Geri qayıt"):
        st.session_state.pop("setup_fin", None)
        st.rerun()

    if not save:
        return

    new_pw, confirm = new_pw.strip(), confirm.strip()
    problems = []
    if len(new_pw) < MIN_PASSWORD_LEN:
        problems.append(f"Parol ən azı {MIN_PASSWORD_LEN} simvol olmalıdır.")
    if new_pw.upper() == fin:
        problems.append("Parol FIN kodunuzla eyni ola bilməz.")
    if new_pw != confirm:
        problems.append("Parollar eyni deyil.")
    if problems:
        for p in problems:
            st.error(p)
        return

    # Bu arada parol artıq təyin olunubsa, üzərinə yazılmasın
    if db.get_password_hash(fin):
        st.error("Bu hesabın parolu artıq təyin olunub. '← Geri qayıt' düyməsi ilə yenidən daxil olun.")
        return

    try:
        db.set_password_hash(fin, hash_password(new_pw))
    except Exception as e:
        st.error("Parol saxlanmadı. Səbəb:")
        st.code(f"{type(e).__name__}: {str(e)[:500]}")
        return

    st.session_state.pop("setup_fin", None)
    st.session_state.update(
        role="student", fin=fin, flash="Parolunuz təyin edildi. Xoş gəlmisiniz!"
    )
    st.rerun()


def login_page():
    brand_block()
    view = st.session_state.get("login_view", "student")
    left, mid, _ = st.columns([1, 1.15, 1])

    with left:
        if not st.session_state.get("setup_fin"):
            if view == "tutor":
                st.button(
                    "‹ Tələbə girişi",
                    key="to_student",
                    on_click=set_login_view,
                    args=("student",),
                )
            else:
                st.button(
                    "› Tutor girişi",
                    key="to_tutor",
                    on_click=set_login_view,
                    args=("tutor",),
                )

    with mid:
        if st.session_state.get("setup_fin"):
            setup_password_form(st.session_state["setup_fin"])
        elif view == "tutor":
            tutor_login_form()
        else:
            student_login_form()


# ---------- Geri sayım ----------

@st.fragment(run_every=1)
def deadline_panel(tutor_name):
    """Hər saniyə yenilənən geri sayım. Vaxt bitəndə bütün səhifə yenidən yüklənir."""
    tutor = find_tutor(tutor_name)
    deadline = tutor["deadline"] if tutor else None
    now = datetime.now(BAKU)
    is_open = deadline is not None and now < deadline

    # Açıq/bağlı vəziyyəti dəyişibsə, forma da dərhal yenilənsin
    if st.session_state.get("deadline_open") != is_open:
        st.rerun()

    if deadline is None:
        st.markdown(
            notice_html(
                "Müraciət tarixi təyin edilməyib",
                "Tutorunuz hələ müraciət bitmə tarixi qoymayıb.",
                "empty",
            ),
            unsafe_allow_html=True,
        )
    elif not is_open:
        st.markdown(
            notice_html(
                "Müraciət tarixi bitmişdir",
                f"Bitmə tarixi: {fmt_dt(deadline)}",
                "closed",
            ),
            unsafe_allow_html=True,
        )
    else:
        st.markdown(countdown_html(deadline, now), unsafe_allow_html=True)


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
    active = [
        a for a in db.list_applications(fin=student["fin"])
        if a["status"] != STATUS_CANCELLED
    ]
    remaining = MAX_SUBJECTS - len(active)

    if remaining <= 0:
        st.info(
            f"Aktiv müraciətlərin limiti ({MAX_SUBJECTS} fən) dolub. "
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
        tail = '<span class="pill pill-neutral">Tutor tərəfindən · tarix məhdudiyyəti yoxdur</span>'
        upload_label = "Ödənişin qəbzi (istəyə bağlı)"
        upload_help = "Boş buraxsanız, müraciət 'Tutor tərəfindən qəbz yüklənmədi' kimi qeyd olunacaq."
    else:
        tail = f'<span class="pill pill-review">Bitmə: {esc(fmt_dt(deadline))}</span>'
        upload_label = "Ödənişin qəbzi (PDF, JPG və ya PNG)"
        upload_help = "Seçdiyiniz bütün fənnlər üçün bir qəbz yükləyin."

    st.markdown(
        f'<span class="pill pill-receipt">Açıq semestr: {esc(season_label(season))}</span> '
        f'<span class="pill pill-received">Qalan hüquq: {remaining} fən</span> {tail}',
        unsafe_allow_html=True,
    )
    st.caption("Ən azı 1 fənn seçilməlidir. İkinci fənn istəyə bağlıdır.")

    with st.form(form_key):
        first = st.selectbox(
            "1-ci fənn (məcburi)",
            options=keys,
            index=None,
            format_func=label,
            placeholder="Fənn seçin",
            key=f"{form_key}_first",
        )
        second = None
        if remaining >= 2:
            second = st.selectbox(
                "2-ci fənn (istəyə bağlı)",
                options=keys,
                index=None,
                format_func=label,
                placeholder="Yalnız bir fənn istəyirsinizsə boş buraxın",
                key=f"{form_key}_second",
            )
        receipt = st.file_uploader(
            upload_label,
            type=["pdf", "jpg", "jpeg", "png"],
            help=upload_help,
            key=f"{form_key}_receipt",
        )
        submitted = st.form_submit_button("Müraciət et", type="primary")

    if not submitted:
        return

    chosen_keys = [k for k in (first, second) if k is not None]
    now = datetime.now(BAKU)

    problems = []
    if enforce_deadline and deadline and now >= deadline:
        problems.append("Müraciət tarixi bitmişdir.")
    if first is None:
        problems.append("1-ci fənni seçin.")
    if len(chosen_keys) != len(set(chosen_keys)):
        problems.append("Eyni fənni iki dəfə seçmək olmaz.")
    if len(chosen_keys) > remaining:
        problems.append(f"Ən çox {remaining} fənn seçə bilərsiniz.")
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
            "subject": s["subject"],
            "semester": s["semester"],
            "credits": s["credits"],
            "exam_date": "",
            "entry_score": "",
            "exam_score": "",
            "result": "",
            "status": STATUS_RECEIVED,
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
        msg = f"{student['name']} üçün {len(chosen)} fən üzrə müraciət yaradıldı."
        if receipt is None:
            msg += " Qəbz tutor tərəfindən yüklənmədi."
    else:
        msg = f"{len(chosen)} fən üzrə müraciətiniz qəbul edildi."

    st.session_state["flash"] = msg
    st.rerun()


# ---------- Tələbə ----------

def student_page(fin):
    student = db.get_student(fin)
    if student is None:
        st.error("Tələbə məlumatı tapılmadı.")
        return

    tutor = find_tutor(student["tutor"])
    st.session_state["deadline_open"] = is_deadline_open(tutor)

    topbar(
        "Tələbə paneli",
        f"Salam, {student['name']}",
        f"{student['specialty']} · Kurs: {student['course']} · Qrup: {student['group']}",
    )

    deadline_panel(student["tutor"])

    flash = st.session_state.pop("flash", None)
    if flash:
        st.success(flash)

    tab_new, tab_mine = st.tabs(["Yeni müraciət", "Müraciətlərim"])
    with tab_new:
        apply_form(student, tutor)
    with tab_mine:
        my_applications(fin)


def apply_form(student, tutor):
    season = tutor["season"] if tutor else ""
    deadline = tutor["deadline"] if tutor else None

    if deadline is None:
        st.info("Tutor hələ müraciət tarixi təyin etməyib. Müraciət hazırda mümkün deyil.")
        return
    if datetime.now(BAKU) >= deadline:
        st.info("Müraciət tarixi bitmişdir.")
        return
    if season_key(season) == "":
        st.info("Tutorunuz hələ açıq semestr seçməyib. Müraciət hazırda mümkün deyil.")
        return

    application_form(student, season, "apply_form", deadline, True, False)


def student_app_card(a):
    return (
        '<div class="card"><div class="head"><div>'
        f'<div class="card-title">{esc(a["subject"])}</div>'
        f'<div class="card-meta">{esc(a["semester"])} · {esc(a["credits"])} kredit · {esc(a["date"])}</div>'
        f'</div>{status_pill(a["status"])}</div>'
        f'{progress_html(a["status"])}</div>'
    )


@st.fragment(run_every=LIVE_REFRESH_SECONDS)
def my_applications(fin):
    """Tutor statusu dəyişəndə bu hissə avtomatik yenilənir — səhifəni refresh etmək lazım deyil."""
    apps = db.list_applications(fin=fin)
    active = [a for a in apps if a["status"] != STATUS_CANCELLED]
    stat_tiles([
        (len(active), "Aktiv müraciət"),
        (max(MAX_SUBJECTS - len(active), 0), "Qalan müraciət hüququ"),
        (sum(1 for a in apps if a["status"] == STATUS_APPROVED), "Təsdiqlənmiş"),
    ])
    if not apps:
        st.info("Hələ müraciətiniz yoxdur.")
        return
    for a in reversed(apps):
        st.markdown(student_app_card(a), unsafe_allow_html=True)


# ---------- Tutor: naviqasiya ----------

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


def clear_fin_search():
    st.session_state.pop("t_search_fin", None)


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


# ---------- Tutor: müraciət yaratma və parol ----------

def tutor_apply_form(student, tutor):
    """Tutor tələbə adından müraciət yaradır. Tarix məhdudiyyəti yoxdur, qəbz istəyə bağlıdır."""
    season = tutor["season"]
    if season_key(season) == "":
        st.info("Açıq semestr təyin edilməyib. Tutorlar cədvəlində 'Semestr' xanasını doldurun.")
        return
    st.caption(
        f"{student['name']} üçün müraciət yaradırsınız. "
        "Fənlər açıq semestrə və tələbənin ixtisasına görə göstərilir. Maksimum 2 fən."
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
        '<div class="card-meta">Parolu sıfırladıqda tələbə növbəti girişdə FIN kodu ilə daxil olub yeni parol təyin edəcək.</div>'
        '<div class="card-meta">Yeni parolu siz görmürsünüz.</div>'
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
                "Tələbə FIN kodu ilə daxil olub yeni parol təyin etməlidir."
            )
            st.rerun()


# ---------- Tutor: ödəniş kartları və müraciət pəncərələri ----------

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
        f'</div><div class="pills">{tag}</div></div>'
        f'<div class="pills left">{counts_html(items)}</div>'
    )


def status_summary_html(app):
    kind = status_kind(app["status"])
    return (
        f'<div class="card k-{kind}"><div class="head"><div>'
        '<div class="card-title">Hazırkı vəziyyət</div>'
        f'<div class="card-meta">Nəticə: <b>{esc(app["result"]) or "—"}</b></div>'
        f'<div class="card-meta">Qeydiyyat: {esc(app["date"])}</div>'
        f'</div>{status_badge(app["status"])}</div></div>'
    )


def save_application(app):
    """Hər dəyişiklikdə (status seçimi, bal yazıb Enter) avtomatik yadda saxlayır."""
    row = app["row"]
    entry_text = st.session_state.get(f"entry_{row}", "") or ""
    exam_text = st.session_state.get(f"exam_{row}", "") or ""
    new_status = st.session_state.get(f"status_{row}", app["status"])

    entry, exam = to_number(entry_text), to_number(exam_text)
    if (entry_text.strip() and entry is None) or (exam_text.strip() and exam is None):
        st.session_state[f"err_{row}"] = "Balları rəqəm kimi yazın (məsələn 72 və ya 72.5)."
        return

    # Geri qayıtmaq və ya icazəsiz keçid olmasın
    if new_status not in allowed_statuses(app["status"]):
        st.session_state[f"err_{row}"] = "Bu statusa keçid mümkün deyil."
        return

    # Nəticə = Giriş balı + İmtahanda topladığı bal
    result = fmt_number(entry + exam) if entry is not None and exam is not None else ""
    desired = {
        "entry_score": fmt_number(entry),
        "exam_score": fmt_number(exam),
        "result": result,
        "status": new_status,
    }
    # Yalnız dəyişən xanalar yazılır
    updates = {k: v for k, v in desired.items() if str(v) != str(app.get(k, ""))}
    if not updates:
        return

    try:
        db.update_application(row, updates)
    except Exception as e:
        st.session_state[f"err_{row}"] = f"Saxlanmadı. Səbəb: {type(e).__name__}: {str(e)[:300]}"
        return

    if "status" in updates:
        st.session_state[f"flash_{row}"] = f"Status yeniləndi: {new_status}"
    else:
        st.session_state[f"flash_{row}"] = "Ballar yadda saxlanıldı."


def application_editor(app):
    """Balları və statusu göstərir. Yadda saxla düyməsi yoxdur, dəyişiklik dərhal yazılır."""
    row = app["row"]
    current = app["status"] if app["status"] in STATUSES else STATUS_RECEIVED
    options = allowed_statuses(current)

    err = st.session_state.pop(f"err_{row}", None)
    if err:
        st.error(err)
    flash = st.session_state.pop(f"flash_{row}", None)
    if flash:
        st.success(flash)

    st.markdown(status_summary_html(app), unsafe_allow_html=True)

    c1, c2 = st.columns(2)
    c1.text_input(
        "Giriş balı",
        value=app["entry_score"],
        key=f"entry_{row}",
        on_change=save_application,
        args=(app,),
        help="Yazıb Enter basın və ya başqa xanaya keçin.",
    )
    c2.text_input(
        "İmtahanda topladığı bal",
        value=app["exam_score"],
        key=f"exam_{row}",
        on_change=save_application,
        args=(app,),
        help="Yazıb Enter basın və ya başqa xanaya keçin.",
    )

    # Yalnız bir seçim varsa (təsdiq və ya ləğv olunub) siyahı bağlı olur
    st.selectbox(
        "Müraciətin statusu",
        options,
        index=options.index(current),
        key=f"status_{row}",
        on_change=save_application,
        args=(app,),
        disabled=len(options) == 1,
        help="Status yalnız irəli dəyişir. Seçdiyiniz kimi dərhal yadda saxlanılır.",
    )
    if len(options) == 1:
        st.caption("Bu müraciətin statusu artıq son vəziyyətdədir və dəyişdirilə bilməz.")
    else:
        st.caption("Dəyişikliklər avtomatik yadda saxlanılır. Geri qaytarmaq mümkün deyil.")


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
                    st.warning("Tutor tərəfindən qəbz yüklənmədi.")


# ---------- Tutor: tələbə paneli ----------

def student_detail(member, tutor, back_label=None, back_cb=None):
    """Tələbənin tam paneli: ödənişlər (qəbzlə birlikdə), yeni müraciət, parol."""
    s = member["student"]
    apps = member["apps"]

    if back_label:
        st.button(back_label, on_click=back_cb)

    st.markdown(
        '<div class="card"><div class="head"><div>'
        f'<div class="card-title">{esc(s["name"])}</div>'
        f'<div class="card-meta">FIN: {esc(s["fin"])} · {esc(s["specialty"])}</div>'
        f'<div class="card-meta">Kurs: {esc(s["course"])} · Qrup: {esc(s["group"])} · '
        f'{esc(s["payment_form"])} · {esc(s["language"])}</div>'
        f'</div><div class="pills">{counts_html(apps)}</div></div></div>',
        unsafe_allow_html=True,
    )

    tab_apps, tab_new, tab_pw = st.tabs(["Müraciətlər", "Yeni müraciət", "Parol"])

    with tab_apps:
        application_panels(s["fin"], apps)
    with tab_new:
        tutor_apply_form(s, tutor)
    with tab_pw:
        password_block(s)


def applicant_row(group, m):
    """Qrupda yalnız müraciət edən tələbə: adı, FIN və sadə sayğac."""
    s = m["student"]
    with st.container(border=True):
        c1, c2 = st.columns([5, 1])
        c1.markdown(
            f'<div class="card-title">{esc(s["name"])}</div>'
            f'<div class="card-meta">FIN: {esc(s["fin"])} · {esc(s["specialty"])} · Kurs {esc(s["course"])}</div>'
            f'<div class="pills left">{counts_html(m["apps"])}</div>',
            unsafe_allow_html=True,
        )
        c2.button(
            "Aç",
            key=f"open_{s['fin']}",
            on_click=open_student,
            args=(group, s["fin"]),
            use_container_width=True,
        )


def group_view(group, members):
    # Yalnız müraciət edənlər. Müraciət etməyən tələbələr bu siyahıda göstərilmir.
    applicants = [m for m in members if m["apps"]]
    title = group if group == UNGROUPED else f"Qrup {group}"

    st.button("← Qruplara qayıt", on_click=go_groups)
    st.markdown(
        f'<div class="section">{esc(title)} · {len(applicants)} müraciət edən tələbə</div>',
        unsafe_allow_html=True,
    )

    if not applicants:
        st.info("Bu qrupda müraciət edən tələbə yoxdur.")
        return

    applicants.sort(key=lambda m: m["student"]["name"].lower())
    for m in applicants:
        applicant_row(group, m)

    st.caption(
        "Bu siyahıda yalnız müraciət edən tələbələr göstərilir. "
        "Müraciəti olmayan tələbə üçün 'FIN ilə axtarış' bölməsindən istifadə edin."
    )


def groups_overview(groups_map):
    st.markdown('<div class="section">Müraciət edən tələbələrin qrupları</div>', unsafe_allow_html=True)
    groups = sorted(groups_map, key=natural_key)
    for i in range(0, len(groups), 3):
        cols = st.columns(3)
        for col, g in zip(cols, groups[i:i + 3]):
            members = groups_map[g]
            applicants = [m for m in members if m["apps"]]
            apps = [a for m in applicants for a in m["apps"]]
            title = g if g == UNGROUPED else f"Qrup {g}"
            with col:
                with st.container(border=True):
                    st.markdown(
                        f'<div class="gtitle">{esc(title)}</div>'
                        f'<div class="gsub"><b>{len(applicants)}</b> nəfər müraciət edib</div>'
                        f'<div class="pills left">{counts_html(apps)}</div>',
                        unsafe_allow_html=True,
                    )
                    st.button(
                        "Qrupu aç",
                        key=f"grp_{g}",
                        on_click=open_group,
                        args=(g,),
                        use_container_width=True,
                    )


def tutor_groups_mode(roster, tutor):
    # Yalnız ən azı bir müraciəti olan qruplar görünür
    visible = {g: ms for g, ms in roster.items() if any(m["apps"] for m in ms)}
    if not visible:
        st.info(
            "Hələ müraciət edən tələbə yoxdur. "
            "Tələbəni 'FIN ilə axtarış' bölməsindən tapıb müraciət yarada bilərsiniz."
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


def tutor_fin_mode(roster, tutor):
    # Yalnız tutorun öz tələbələri (başqasının tələbəsi bu lüğətdə yoxdur)
    by_fin = {
        m["student"]["fin"].upper(): m
        for members in roster.values()
        for m in members
    }

    st.markdown('<div class="section">FIN ilə tələbə axtarışı</div>', unsafe_allow_html=True)
    with st.form("t_fin_search"):
        fin_in = st.text_input("Tələbənin FIN kodu", placeholder="FIN kodunu daxil edin")
        searched = st.form_submit_button("Axtar", type="primary")

    if searched:
        fin_n = fin_in.strip().upper()
        if not fin_n:
            st.session_state.pop("t_search_fin", None)
            st.warning("FIN kodunu daxil edin.")
        elif fin_n not in by_fin:
            st.session_state.pop("t_search_fin", None)
            st.error(
                "Bu FIN kodu ilə tələbə tapılmadı. "
                "Yalnız sizin tələbə siyahınızda olan tələbələri axtara bilərsiniz."
            )
        else:
            st.session_state["t_search_fin"] = fin_n

    fin = st.session_state.get("t_search_fin")
    if not fin or fin not in by_fin:
        st.session_state.pop("t_search_fin", None)
        st.caption(
            "Tələbənin FIN kodunu yazaraq məlumatlarına baxa, "
            "ona müraciət yarada və ya parolunu sıfırlaya bilərsiniz."
        )
        return

    student_detail(by_fin[fin], tutor, back_label="✕ Axtarışı bağla", back_cb=clear_fin_search)


def tutor_page(tutor_name):
    tutor = find_tutor(tutor_name)
    if tutor is None:
        st.error("Tutor məlumatı tapılmadı. Tutorlar cədvəlini yoxlayın.")
        return

    topbar("Tutor paneli", tutor_name, "Qruplar üzrə tələbələr, müraciətlər və ödəniş qəbzləri")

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

    mode = st.radio(
        "Görünüş",
        ["Qruplar", "FIN ilə axtarış"],
        horizontal=True,
        key="t_mode",
        label_visibility="collapsed",
    )

    if mode == "Qruplar":
        tutor_groups_mode(roster, tutor)
    else:
        tutor_fin_mode(roster, tutor)


# ---------- Əsas axın ----------

def main():
    st.markdown(APP_CSS, unsafe_allow_html=True)

    if st.session_state.get("role") is None:
        login_page()
        return

    _, out = st.columns([6, 1])
    if out.button("Çıxış"):
        st.session_state.clear()
        st.rerun()

    if st.session_state["role"] == "student":
        student_page(st.session_state["fin"])
    else:
        tutor_page(st.session_state["tutor_name"])


main()
