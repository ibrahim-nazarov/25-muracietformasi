"""Google Sheets və Drive ilə məlumat qatı."""
import base64
import mimetypes
import queue
import re
import threading
import time
from datetime import datetime
from zoneinfo import ZoneInfo

import gspread
import requests
import streamlit as st
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from gspread.utils import rowcol_to_a1

BAKU = ZoneInfo("Asia/Baku")

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

STUDENTS_TAB = "Tələbə bazası"
CURRICULUM_TAB = "Tədris planı"
APPLICATIONS_TAB = "Müraciətlər"
TUTORS_TAB = "Tutorlar"

# Daxili açar -> Sheet-dəki başlıq (dəqiq eyni olmalıdır)
STUDENT_COLS = {
    "name": "Tələbənin S.A.A",
    "group": "Akademik qrup",
    "specialty": "İxtisas",
    "specialty_code": "İxtisasın şifri",
    "fin": "Finkod",
    "tutor": "Tyutor",
    "payment_form": "Ödəniş forması",
    "language": "Tədris dili",
    "course": "Kurs",
}

# Tələbə sheet-indəki parol sütunu (hash saxlanır). Giriş üçün keşsiz oxunur.
PASSWORD_COL = "password_hash"

CURRICULUM_COLS = {
    "subject": "Fənnin adı",
    "credits": "Kredit",
    "semester": "semestr",
    "specialty_code": "Şifr",
}

TUTOR_COLS = {
    "name": "Tyutor",
    "password": "Parol",
    "season": "Semestr",
    "deadline": "Tarix və saat",
}

# Müraciətlər cədvəlinin sütunları (sheet-dəki sıra ilə). Açar -> başlıq.
APP_COLS = {
    "date": "Müraciət qeydiyyat tarixi:",
    "fin": "Fin kod",
    "name": "Tələbənin S.A.A",
    "specialty": "İxtisas",
    "course": "Kurs",
    "group": "Qrup",
    "division": "Bölmə",
    "payment_form": "Ödəniş forması",
    "subject": "Fənn",
    "semester": "Semestr",
    "credits": "Kredit",
    "exam_date": "Tarix",
    "entry_score": "Giriş balı",
    "exam_score": "İmtahanda topladığı bal",
    "result": "Nəticə",
    "status": "Müraciətin statusu",
    "receipt": "Ödənişin qəbzi",
    "application_link": "Ərizə",
    "added_by": "Əlavə edən",
    "signed_at": "İmzalanma tarixi",
    "kind": "25% or Gəlmədi",
    "exam_note": "İmtahan qeydi",
    "cancel_reason": "Ləğv səbəbi",
}

# Sheets tarixi müxtəlif formatda qaytara bilər, hamısını tanıyırıq
DEADLINE_DATETIME_FORMATS = [
    "%d.%m.%Y %H:%M",
    "%d.%m.%Y %H:%M:%S",
    "%d/%m/%Y %H:%M",
    "%d/%m/%Y %H:%M:%S",
    "%m/%d/%Y %H:%M",
    "%m/%d/%Y %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%d %H:%M:%S",
]
DEADLINE_DATE_FORMATS = ["%d.%m.%Y", "%d/%m/%Y", "%m/%d/%Y", "%Y-%m-%d"]


@st.cache_resource
def _clients():
    info = dict(st.secrets["gcp_service_account"])
    creds = Credentials.from_service_account_info(info, scopes=SCOPES)
    gc = gspread.authorize(creds)
    drive = build("drive", "v3", credentials=creds, cache_discovery=False)
    return gc, drive


@st.cache_resource
def _spreadsheet():
    gc, _ = _clients()
    return gc.open_by_key(st.secrets["sheet_id"])


def _code(value):
    # Sheets kodu rəqəm kimi saxlasa, baş sıfır itə bilər (050213 -> 50213)
    return (value or "").strip().lstrip("0")


def _col_index(headers, header):
    if header not in headers:
        raise ValueError(f"Sheet-də '{header}' sütunu tapılmadı.")
    return headers.index(header) + 1  # 1-dən başlayır


def _parse_deadline(text):
    """Mətni Bakı vaxtı ilə tarixə çevirir. Tanınmırsa None qaytarır."""
    text = (text or "").strip()
    if not text:
        return None
    for fmt in DEADLINE_DATETIME_FORMATS:
        try:
            return datetime.strptime(text, fmt).replace(tzinfo=BAKU)
        except ValueError:
            pass
    for fmt in DEADLINE_DATE_FORMATS:
        try:
            # Yalnız tarix yazılıbsa, həmin günün sonu (23:59) qəbul edilir
            return datetime.strptime(text, fmt).replace(hour=23, minute=59, tzinfo=BAKU)
        except ValueError:
            pass
    return None


def _read_tab_raw(tab_name):
    ws = _spreadsheet().worksheet(tab_name)
    values = ws.get_all_values()
    if not values:
        return []
    headers = [h.strip() for h in values[0]]
    records = []
    for row_number, row in enumerate(values[1:], start=2):
        rec = {}
        for j, h in enumerate(headers):
            if h:
                rec[h] = row[j].strip() if j < len(row) else ""
        rec["_row"] = row_number
        records.append(rec)
    return records


@st.cache_data(ttl=30, show_spinner=False)
def _read_tab(tab_name):
    """Dəyişməyən cədvəllər (tələbə, plan, tutorlar) 30 saniyə keşdə saxlanılır."""
    return _read_tab_raw(tab_name)


@st.cache_data(ttl=10, show_spinner=False)
def _applications_rows():
    """Müraciətlər 3 saniyə keşdə saxlanılır. Yazma olanda keş təmizlənir."""
    return _read_tab_raw(APPLICATIONS_TAB)


def get_student(fin):
    for r in _read_tab(STUDENTS_TAB):
        if r.get(STUDENT_COLS["fin"], "").upper() == fin.upper():
            return {k: r.get(h, "") for k, h in STUDENT_COLS.items()}
    return None


def list_students():
    """Bütün tələbələr. has_password yalnız göstərmək üçündür (keşlənmiş).
    Girişdə həmişə get_password_hash (keşsiz) istifadə olunur."""
    result = []
    for r in _read_tab(STUDENTS_TAB):
        if not r.get(STUDENT_COLS["fin"], ""):
            continue
        item = {k: r.get(h, "") for k, h in STUDENT_COLS.items()}
        item["has_password"] = bool(r.get(PASSWORD_COL, ""))
        result.append(item)
    return result


def _student_password_row(fin):
    """Tələbənin parol xanasını keşsiz oxuyur: (sətir nömrəsi, sütun nömrəsi, dəyər).
    Tələbə tapılmasa sətir nömrəsi None olur."""
    ws = _spreadsheet().worksheet(STUDENTS_TAB)
    values = ws.get_all_values()
    headers = [h.strip() for h in values[0]] if values else []
    fin_idx = _col_index(headers, STUDENT_COLS["fin"]) - 1
    pw_col = _col_index(headers, PASSWORD_COL)
    target = fin.strip().upper()
    for row_no, row in enumerate(values[1:], start=2):
        if len(row) > fin_idx and row[fin_idx].strip().upper() == target:
            value = row[pw_col - 1].strip() if len(row) >= pw_col else ""
            return row_no, pw_col, value
    return None, pw_col, ""


def get_password_hash(fin):
    _, _, value = _student_password_row(fin)
    return value


def set_password_hash(fin, value):
    """value="" olarsa parol sıfırlanır: tələbə növbəti girişdə FIN ilə yeni parol təyin edir."""
    row_no, col_no, _ = _student_password_row(fin)
    if row_no is None:
        raise ValueError("Tələbə tapılmadı.")
    ws = _spreadsheet().worksheet(STUDENTS_TAB)
    ws.batch_update([{
        "range": rowcol_to_a1(row_no, col_no),
        "values": [[value]],
    }])
    _read_tab.clear()  # has_password göstəricisi dərhal yenilənsin


def list_tutors():
    result = []
    for r in _read_tab(TUTORS_TAB):
        name = r.get(TUTOR_COLS["name"], "")
        password = r.get(TUTOR_COLS["password"], "")
        if not name or not password:
            continue
        deadline_text = r.get(TUTOR_COLS["deadline"], "")
        result.append({
            "name": name,
            "password": password,
            "season": r.get(TUTOR_COLS["season"], ""),
            "deadline_text": deadline_text,
            "deadline": _parse_deadline(deadline_text),
            "row": r["_row"],
        })
    return result


def list_subjects(specialty_code):
    return [
        {
            "subject": r.get(CURRICULUM_COLS["subject"], ""),
            "credits": r.get(CURRICULUM_COLS["credits"], ""),
            "semester": r.get(CURRICULUM_COLS["semester"], ""),
        }
        for r in _read_tab(CURRICULUM_TAB)
        if r.get(CURRICULUM_COLS["subject"], "")
        and _code(r.get(CURRICULUM_COLS["specialty_code"], "")) == _code(specialty_code)
    ]


def list_applications(fin=None):
    result = []
    for r in _applications_rows():
        item = {k: r.get(h, "") for k, h in APP_COLS.items()}
        if not item["fin"]:
            continue  # boş sətirləri ötür
        item["row"] = r["_row"]
        item = with_pending(item)
        if fin is None or item["fin"].upper() == fin.upper():
            result.append(item)
    return result


# ---------- Arxa planda yazma ----------
# Tyutor statusu və ya balı dəyişəndə ekran dərhal yenilənir; yazma isə arxa planda gedir.
# Hələ cache-ə düşməmiş və ya təzəcə yazılmış dəyərlər bu yaddaşdan götürülür.
_WRITE_LOCK = threading.Lock()
_WRITE_QUEUE = queue.Queue()
_PENDING = {}        # sətir -> {"updates": {...}, "seq": n, "done_at": vaxt və ya None}
_WRITE_ERRORS = {}   # sətir -> (etiket, xəta mətni)
_WRITE_SEQ = [0]
_WRITER = [None]
_OVERLAY_KEEP_SECONDS = 15   # applications cache-i 10 saniyədir; bundan sonra köhnə dəyər qalmır


def _writer_loop():
    while True:
        row, seq, updates, label = _WRITE_QUEUE.get()
        error = None
        try:
            update_application(row, updates)
        except Exception as e:
            error = f"{type(e).__name__}: {str(e)[:300]}"
        with _WRITE_LOCK:
            entry = _PENDING.get(row)
            if error:
                _WRITE_ERRORS[row] = (label, error)
                _PENDING.pop(row, None)
            elif entry and entry["seq"] == seq:
                entry["done_at"] = time.time()
        _WRITE_QUEUE.task_done()


def _ensure_writer():
    with _WRITE_LOCK:
        if _WRITER[0] is None or not _WRITER[0].is_alive():
            _WRITER[0] = threading.Thread(target=_writer_loop, name="tyutor-writer", daemon=True)
            _WRITER[0].start()


def queue_application_update(row, updates, label=""):
    """Dəyişikliyi arxa planda yazmaq üçün növbəyə qoyur və dərhal qayıdır."""
    _ensure_writer()
    with _WRITE_LOCK:
        _WRITE_SEQ[0] += 1
        seq = _WRITE_SEQ[0]
        previous = _PENDING.get(row)
        merged = dict(previous["updates"]) if previous else {}
        merged.update(updates)
        _PENDING[row] = {"updates": merged, "seq": seq, "done_at": None}
        _WRITE_ERRORS.pop(row, None)
    _WRITE_QUEUE.put((row, seq, dict(updates), label))


def with_pending(item):
    """Hələ tətbiq olunmamış (və ya cache-də köhnə qalmış) dəyərləri item-ə qoyur."""
    with _WRITE_LOCK:
        now = time.time()
        for r in [r for r, e in _PENDING.items() if e["done_at"] and now - e["done_at"] > _OVERLAY_KEEP_SECONDS]:
            del _PENDING[r]
        entry = _PENDING.get(item["row"])
        if entry:
            return {**item, **entry["updates"]}
    return item


def has_write_errors(rows=None):
    """rows verilsə yalnız həmin sətirlərdə xəta olub-olmadığına baxır; verilməsə ümumi."""
    with _WRITE_LOCK:
        if rows is None:
            return bool(_WRITE_ERRORS)
        return any(r in _WRITE_ERRORS for r in rows)


def pop_all_write_errors():
    with _WRITE_LOCK:
        errors = dict(_WRITE_ERRORS)
        _WRITE_ERRORS.clear()
    return errors


def pop_write_errors(rows):
    """Yalnız verilən sətirlərin xətalarını götürür: başqa tyutorun tələbəsinin adı görünmür."""
    with _WRITE_LOCK:
        return {r: _WRITE_ERRORS.pop(r) for r in list(_WRITE_ERRORS) if r in rows}


DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def _upload_receipt(data, name, mime=None):
    """Faylı (qəbz və ya ərizə) Apps Script vasitəsilə sizin Drive qovluğunuza yükləyir."""
    payload = {
        "secret": st.secrets["apps_script_secret"],
        "file_name": name,
        "mime_type": mime or mimetypes.guess_type(name)[0] or "application/octet-stream",
        "data": base64.b64encode(data).decode(),
    }
    resp = requests.post(st.secrets["apps_script_url"], json=payload, timeout=120)
    resp.raise_for_status()
    result = resp.json()
    if not result.get("ok"):
        raise RuntimeError(f"Fayl yüklənmədi: {result.get('error')}")
    return result["link"]


def upload_receipt(data, name):
    """Qəbzi Drive-a yükləyir və linkini qaytarır (müraciət yaratmadan əvvəl, paralel)."""
    return _upload_receipt(data, name)


APP_OPTIONAL_KEYS = ("application_link", "added_by", "signed_at", "cancel_reason")  # köhnə Sheet-də yoxdursa avtomatik əlavə olunur


def _ensure_app_headers(ws, headers):
    """Köhnə Sheet-də yoxdursa, 'Ərizə', 'Əlavə edən', 'İmzalanma tarixi' və 'Ləğv səbəbi' sütunlarını cədvəlin sonuna bir dəfəlik əlavə edir."""
    missing = [APP_COLS[k] for k in APP_OPTIONAL_KEYS if APP_COLS[k] not in headers]
    for header in missing:
        ws.update_cell(1, len(headers) + 1, header)
        headers = headers + [header]
    if missing:
        _applications_rows.clear()
    return headers


def upload_application_doc(data, name):
    """Doldurulmuş elektron ərizəni (.docx) Drive-a yükləyir və linkini qaytarır."""
    return _upload_receipt(data, name, mime=DOCX_MIME)


def _set_kind_percent(ws, headers, records, response):
    """'25%' növünü mətn kimi yox, faiz kimi yazır ki, Sheet-də formula çubuğunda ' işarəsi görünməsin."""
    updated = ((response or {}).get("updates") or {}).get("updatedRange", "")
    match = re.search(r"!([A-Z]+)(\d+):([A-Z]+)(\d+)$", updated)
    if not match:
        return
    first_row = int(match.group(2))
    kind_col = re.sub(r"\d", "", rowcol_to_a1(1, _col_index(headers, APP_COLS["kind"])))
    data = [
        {"range": f"{kind_col}{first_row + i}", "values": [[str(rec.get("kind", ""))]]}
        for i, rec in enumerate(records)
        if str(rec.get("kind", "")).endswith("%")
    ]
    if data:
        try:
            ws.batch_update(data, value_input_option="USER_ENTERED")
        except Exception:  # sətirlər artıq yazılıb; yalnız görünüş düzəlişidir, göndərişi pozmamalıdır
            pass


def create_applications(records, receipt_bytes=None, receipt_name=None, receipt_link=None):
    """Qəbz varsa bir dəfə yükləyir, hər fənn üçün Sheet-də ayrı sətir yazır.
    Qəbz verilməyibsə (tutor boş buraxıbsa) qəbz xanası boş qalır."""
    ws = _spreadsheet().worksheet(APPLICATIONS_TAB)
    headers = _ensure_app_headers(ws, [h.strip() for h in ws.row_values(1)])

    for header in APP_COLS.values():
        _col_index(headers, header)

    link = receipt_link or (_upload_receipt(receipt_bytes, receipt_name) if receipt_bytes else "")

    rows = []
    for record in records:
        record = {**record, "receipt": link}
        row = [""] * len(headers)
        for key, header in APP_COLS.items():
            row[_col_index(headers, header) - 1] = str(record.get(key, ""))
        rows.append(row)
    response = ws.append_rows(rows, value_input_option="RAW")
    _set_kind_percent(ws, headers, records, response)
    _applications_rows.clear()


def update_application(row, updates):
    """Bütün dəyişən xanaları bir sorğuda yazır (sürətli)."""
    ws = _spreadsheet().worksheet(APPLICATIONS_TAB)
    headers = _ensure_app_headers(ws, [h.strip() for h in ws.row_values(1)])
    data = [
        {
            "range": rowcol_to_a1(row, _col_index(headers, APP_COLS[key])),
            "values": [[str(value)]],
        }
        for key, value in updates.items()
    ]
    ws.batch_update(data)


@st.cache_data(ttl=3600, show_spinner=False)
def _download_receipt(file_id):
    _, drive = _clients()
    meta = drive.files().get(
        fileId=file_id, fields="mimeType", supportsAllDrives=True
    ).execute()
    data = drive.files().get_media(fileId=file_id, supportsAllDrives=True).execute()
    return data, meta["mimeType"]


def get_receipt(link):
    match = re.search(r"/d/([\w-]+)", link)
    if not match:
        raise ValueError("Qəbz linki düzgün deyil.")
    return _download_receipt(match.group(1))
