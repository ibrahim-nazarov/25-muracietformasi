"""25% müraciət saytı üçün: Arayış portalından gələn imzalı keçidlə (?sso=...) tələbəni avtomatik daxil edir.

Necə işləyir
------------
Arayış portalında bakalavr əyani tələbə «25% müraciət» düyməsinə basanda bu sayt yeni sekmədə
?sso=<token> ilə açılır. Token imzalıdır (HMAC-SHA256), 30 dəqiqə etibarlıdır və tələbənin FİN kodunu daşıyır.
autologin() imzanı yoxlayır, FİN-i bu saytın tələbə cədvəlində tapır və tələbəni daxil edir.
Ad, ixtisas, kurs, qrup, fənlər bu saytda FİN koduna görə cədvəldən özü gəlir.
Token yoxdursa və ya etibarsızdırsa, heç nə dəyişmir: giriş səhifəsi (FİN və şifrə) olduğu kimi qalır.

Qurulum (25% saytı)
-------------------
1) Streamlit Secrets bölməsinə Arayış portalındakı ilə EYNİ açarı əlavə edin:
       FAIZ25_SSO_SECRET = "..."
2) Əsas faylda iki sətir əlavə edin (ətraflı: cavab mətnində):
       import faiz25_sso                      # «import sheets as db» sətrinin altına
       faiz25_sso.autologin()                 # main() içində, show_score_notice()-dən sonra
"""
import base64
import hashlib
import hmac
import json
import time

import streamlit as st

SSO_PARAM = "sso"
SECRET_NAME = "FAIZ25_SSO_SECRET"
MAX_TOKEN_LEN = 4000             # bundan uzun "token" oxunmur
REQUIRE_BACHELOR_FULLTIME = True  # keçiddə bakalavr + əyani olmalıdır (Arayış portalı da yalnız belələrinə düymə göstərir)

_TXT = {
    "az": {
        "bad": "⚠️ Avtomatik giriş alınmadı: keçid etibarsızdır. Arayış portalında «25% müraciət» düyməsinə yenidən basın və ya FİN kod və şifrənizlə daxil olun.",
        "expired": "⚠️ Keçidin müddəti bitib. Arayış portalında «25% müraciət» düyməsinə yenidən basın və ya FİN kod və şifrənizlə daxil olun.",
        "nosecret": "⚠️ Avtomatik giriş bu saytda hələ qurulmayıb. FİN kod və şifrənizlə daxil olun.",
        "notfound": "⚠️ Bu FİN kod 25% saytının tələbə siyahısında tapılmadı. Tyutorunuzla əlaqə saxlayın.",
        "noteligible": "⚠️ Avtomatik giriş yalnız bakalavr əyani tələbələr üçün açıqdır. FİN kod və şifrənizlə daxil ola bilərsiniz.",
        "failed": "⚠️ Avtomatik giriş alınmadı. FİN kod və şifrənizlə daxil olun.",
    },
    "en": {
        "bad": "⚠️ Automatic login failed: the link is invalid. Press the “25% application” button in the reference portal again, or log in with your FIN code and password.",
        "expired": "⚠️ The link has expired. Press the “25% application” button in the reference portal again, or log in with your FIN code and password.",
        "nosecret": "⚠️ Automatic login is not set up on this site yet. Log in with your FIN code and password.",
        "notfound": "⚠️ This FIN code was not found in the student list of the 25% site. Please contact your tutor.",
        "noteligible": "⚠️ Automatic login is available only for full-time bachelor students. You can log in with your FIN code and password.",
        "failed": "⚠️ Automatic login failed. Log in with your FIN code and password.",
    },
    "ru": {
        "bad": "⚠️ Автоматический вход не удался: ссылка недействительна. Нажмите кнопку «Заявка 25%» на портале справок ещё раз или войдите с FIN-кодом и паролем.",
        "expired": "⚠️ Срок действия ссылки истёк. Нажмите кнопку «Заявка 25%» на портале справок ещё раз или войдите с FIN-кодом и паролем.",
        "nosecret": "⚠️ Автоматический вход на этом сайте ещё не настроен. Войдите с FIN-кодом и паролем.",
        "notfound": "⚠️ Этот FIN-код не найден в списке студентов сайта 25%. Обратитесь к вашему тьютору.",
        "noteligible": "⚠️ Автоматический вход доступен только студентам бакалавриата очной формы. Вы можете войти с FIN-кодом и паролем.",
        "failed": "⚠️ Автоматический вход не удался. Войдите с FIN-кодом и паролем.",
    },
}


def _norm(value):
    """Kiçik hərf və Azərbaycan hərflərinin sadələşdirilməsi: 'Əyani' -> 'eyani', 'BAKALAVR' -> 'bakalavr'."""
    text = str(value or "").replace("İ", "i").replace("I", "i").lower()
    for a, b in (("ə", "e"), ("ı", "i"), ("ö", "o"), ("ü", "u"), ("ç", "c"), ("ş", "s"), ("ğ", "g")):
        text = text.replace(a, b)
    return text


def check_token(token, secret, now=None):
    """(məlumat, səbəb) qaytarır. Uğurludursa səbəb 'ok', əks halda 'bad' (yanlış/saxta) və ya 'expired' (vaxtı keçib)."""
    try:
        token = str(token)
        if not secret or len(token) > MAX_TOKEN_LEN:
            return None, "bad"
        raw, sig = token.split(".", 1)
        good = hmac.new(secret.encode("utf-8"), raw.encode("ascii"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig.encode("ascii"), good.encode("ascii")):
            return None, "bad"
        payload = json.loads(base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)).decode("utf-8"))
        if not isinstance(payload, dict) or payload.get("v") != 1:
            return None, "bad"
        if int(payload.get("exp", 0)) < int(now if now is not None else time.time()):
            return None, "expired"
        return payload, "ok"
    except Exception:
        return None, "bad"


def verify_token(token, secret, now=None):
    """İmza düzgündürsə və vaxtı keçməyibsə məlumat lüğətini, əks halda None qaytarır."""
    return check_token(token, secret, now)[0]


def _secret():
    try:
        return str(st.secrets.get(SECRET_NAME, "") or "").strip()
    except Exception:
        return ""


def _eligible(payload):
    return "bakalavr" in _norm(payload.get("seviyye")) and "eyani" in _norm(payload.get("forma"))


def _pop_token():
    """Ünvandakı ?sso= dəyərini oxuyur və dərhal ünvan xəttindən silir (yenilənəndə və ya paylaşılanda qalmasın)."""
    try:
        token = st.query_params.get(SSO_PARAM)
    except Exception:
        return None
    if token is None:
        return None
    try:
        del st.query_params[SSO_PARAM]
    except Exception:
        pass
    return str(token)


def _login_with_token(token):
    """Tələbəni daxil edir. Uğurlu olanda boş mətn, alınmayanda xəta kodu qaytarır."""
    secret = _secret()
    if not secret:
        return "nosecret"
    payload, why = check_token(token, secret)
    if payload is None:
        return why
    fin = str(payload.get("fin", "")).strip().upper()
    if not fin:
        return "bad"
    if REQUIRE_BACHELOR_FULLTIME and not _eligible(payload):
        return "noteligible"
    try:
        import sheets as db          # 25% saytının öz məlumat qatı (sheets.py)
        student = db.get_student(fin)
        if student is None:
            return "notfound"
        stored = db.get_password_hash(fin)
    except Exception:
        return "failed"
    if not str(stored or "").strip():
        # Şifrə hələ təyin olunmayıb: adi girişdəki kimi qeydiyyat keçidi göstərilir
        st.session_state["login_msg"] = ("register", fin)
        return ""
    st.session_state.update(role="student", fin=fin, login_msg=None)
    return ""


def autologin():
    """25% saytının main() funksiyasında, show_score_notice()-dən sonra və rol yoxlanışından əvvəl çağırılır.
    Token yoxdursa heç nə etmir. Tələbə artıq daxil olubsa tokeni atır."""
    ss = st.session_state
    token = _pop_token()
    if token is not None and ss.get("role") is None:
        ss.pop("sso_notice", None)
        code = _login_with_token(token)
        if code:
            ss["sso_notice"] = code
    code = ss.get("sso_notice")
    if code and ss.get("role") is None:
        lang = ss.get("lang", "az")
        texts = _TXT.get(lang, _TXT["az"])
        st.warning(texts.get(code, texts["failed"]))
