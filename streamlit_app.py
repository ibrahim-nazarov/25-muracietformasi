import re
import json
import time
import base64
import urllib.parse
import random
import unicodedata
import datetime
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
try:
    from zoneinfo import ZoneInfo
except ImportError:
    ZoneInfo = None

# 1. Səhifə Ayarları
st.set_page_config(
    page_title="Müraciət Statusunu İzləmə Portalı | BDU", 
    page_icon="🎓", 
    layout="centered",
    initial_sidebar_state="collapsed"
)

# --- DİL TƏRCÜMƏLƏRİ ---
LANG_DICT = {
    "AZE": {
        "uni": "BAKI DÖVLƏT UNİVERSİTETİ",
        "fac": "BEYNƏLXALQ MÜNASİBƏTLƏR VƏ İQTİSADİYYAT FAKÜLTƏSİ",
        "portal_title": "MÜRACİƏT STATUSUNU İZLƏMƏ PORTALI",
        "info": "Sistemdəki sənəd müraciətlərinizin statusunu öyrənmək üçün zəhmət olmasa FİN kodunuzu daxil edin.",
        "fin_placeholder": "FİN kodunuzu daxil edin",
        "search_btn": "🔍 Axtar",
        "error_note": "⚠️ <b>Qeyd:</b> Şəxsi məlumatlarınızda hər hansı səhvlik varsa, zəhmət olmasa qrup nümayəndəsinə bildirin.",
        "warn_empty": "⚠️ Zəhmət olmasa, FİN kod daxil edin.",
        "err_not_found": "❌ Daxil etdiyiniz FİN koda uyğun müraciət tapılmadı.",
        "notfound_warning": "Daxil etdiyiniz <b>{fin}</b> FİN kodu üzrə sistemdə heç bir məlumat tapılmadı. Əgər FİN kodunuzu düzgün daxil etmisinizsə, zəhmət olmasa qrup nümayəndənizlə əlaqə saxlayın.",
        "notfound_fin_exists_warning": "Daxil etdiyiniz <b>{fin}</b> FİN kodunuza uyğun müraciət var, amma bazada bu FİN kodu üzrə tələbə məlumatlarınız tapılmadı. Əgər FİN kodunuz düzgündürsə, zəhmət olmasa qrup nümayəndənizlə əlaqə saxlayın.",
        "notfound_title": "DİQQƏT: Problemli və ya Tapılmayan FİN-lər",
        "notfound_col_date": "Tarix",
        "notfound_col_time": "Saat",
        "notfound_col_name": "Ad Soyad",
        "notfound_name_placeholder": "Məlumat yoxdur (Xətalı FİN)",
        "notfound_note": "ℹ️ Yuxarıdakı siyahıda FİN kodunuz varsa və xətalı hesab edilibsə, dərhal qrup nümayəndənizlə əlaqə saxlayın.",
        "spec": "İxtisas",
        "spec_sub": "İxtisaslaşma",
        "level": "Təhsil Səviyyəsi",
        "group": "Qrup",
        "course": "Kurs",
        "section": "Bölmə",
        "payment": "Ödəniş forması",
        "fin": "FİN Kod",
        "active_req": "⏳ Aktiv Müraciətlər",
        "completed_req": "✅ Tamamlanmış Müraciətlər",
        "req_date": "📅 Müraciət tarixi",
        "doc_type": "📄 Sənədin növü",
        "transcript_kind": "📑 Transkriptin növü",
        "submit_to": "🏢 Təqdim olunacaq yer",
        "pickup_info": "📍 <b>Sənədinizi götürmək üçün:</b> BDU-nun 1 saylı tədris binası, 505-ci otağa yaxınlaşmağınız xahiş olunur.",
        "no_req": "Sistemdə müraciətiniz tapılmadı.",
        "weekend": "Həftəsonu",
        "upper_week": "Üst həftə",
        "lower_week": "Alt həftə",
        "waiting": "Təhvil üçün gözlənilir",
        "given": "Təhvil verildi",
        "given_at": "tarixində təhvil verildi",
        "est_time_label": "Hazırlanma müddəti:",
        "est_transcript": "5-10 iş günü",
        "est_embassy": "10-15 iş günü",
        "est_normal": "7-10 iş günü",
        "cancel_btn": "❌ Müraciəti ləğv et",
        "cancel_ok": "✅ Müraciətiniz ləğv edildi.",
        "cancel_err": "❌ Ləğv etmək mümkün olmadı: {err}"
    },
    "EN": {
        "uni": "BAKU STATE UNIVERSITY",
        "fac": "FACULTY OF INTERNATIONAL RELATIONS AND ECONOMICS",
        "portal_title": "APPLICATION STATUS TRACKING PORTAL",
        "info": "Please enter your FIN code to check the status of your document requests in the system.",
        "fin_placeholder": "Enter your FIN code",
        "search_btn": "🔍 Search",
        "error_note": "⚠️ <b>Note:</b> If there is any mistake in your personal information, please inform your group representative.",
        "warn_empty": "⚠️ Please enter a FIN code.",
        "err_not_found": "❌ No requests found for the entered FIN code.",
        "notfound_warning": "No data was found in the system for the FIN code <b>{fin}</b> you entered. If you entered your FIN code correctly, please contact your group representative.",
        "notfound_fin_exists_warning": "There is a request under the FIN code <b>{fin}</b> you entered, but no student data was found in the system for this FIN code. If your FIN code is correct, please contact your group representative.",
        "notfound_title": "ATTENTION: Invalid or Not Found FINs",
        "notfound_col_date": "Date",
        "notfound_col_time": "Time",
        "notfound_col_name": "Full Name",
        "notfound_name_placeholder": "No data (Invalid FIN)",
        "notfound_note": "ℹ️ If your FIN code is on this list and deemed invalid, contact your group representative immediately.",
        "spec": "Specialty",
        "spec_sub": "Specialization",
        "level": "Education Level",
        "group": "Group",
        "course": "Course",
        "section": "Division",
        "payment": "Payment Basis",
        "fin": "FIN Code",
        "active_req": "⏳ Active Requests",
        "completed_req": "✅ Completed Requests",
        "req_date": "📅 Request Date",
        "doc_type": "📄 Document Type",
        "transcript_kind": "📑 Transcript Type",
        "submit_to": "🏢 To be submitted to",
        "pickup_info": "📍 <b>To pick up your document:</b> Please approach Room 505, Building 1 of BSU.",
        "no_req": "No requests found in the system.",
        "weekend": "Weekend",
        "upper_week": "Upper week",
        "lower_week": "Lower week",
        "waiting": "Waiting for handover",
        "given": "Handed Over",
        "given_at": "handed over at",
        "est_time_label": "Preparation time:",
        "est_transcript": "5-10 working days",
        "est_embassy": "10-15 working days",
        "est_normal": "7-10 working days",
        "cancel_btn": "❌ Cancel request",
        "cancel_ok": "✅ Your request has been cancelled.",
        "cancel_err": "❌ Could not cancel the request: {err}"
    },
    "RU": {
        "uni": "БАКИНСКИЙ ГОСУДАРСТВЕННЫЙ УНИВЕРСИТЕТ",
        "fac": "ФАКУЛЬТЕТ МЕЖДУНАРОДНЫХ ОТНОШЕНИЙ И ЭКОНОМИКИ",
        "portal_title": "ПОРТАЛ ОТСЛЕЖИВАНИЯ СТАТУСА ОБРАЩЕНИЙ",
        "info": "Пожалуйста, введите ваш FIN-код, чтобы узнать статус ваших запросов.",
        "fin_placeholder": "Введите ваш FIN-код",
        "search_btn": "🔍 Поиск",
        "error_note": "⚠️ <b>Примечание:</b> Если в ваших личных данных есть ошибка, сообщите об этом представителю группы.",
        "warn_empty": "⚠️ Пожалуйста, введите FIN-код.",
        "err_not_found": "❌ По введенному FIN-коду запросов не найдено.",
        "notfound_warning": "По введённому вами FIN-коду <b>{fin}</b> данные в системе не найдены. Если вы ввели свой FIN-код правильно, обратитесь к представителю группы.",
        "notfound_fin_exists_warning": "По введённому вами FIN-коду <b>{fin}</b> есть обращение, но данные студента по этому FIN-коду в базе не найдены. Если ваш FIN-код введён верно, обратитесь к представителю группы.",
        "notfound_title": "ВНИМАНИЕ: Ошибочные или ненайденные FIN-коды",
        "notfound_col_date": "Дата",
        "notfound_col_time": "Время",
        "notfound_col_name": "ФИО",
        "notfound_name_placeholder": "Нет данных (Неверный FIN)",
        "notfound_note": "ℹ️ Если ваш FIN-код находится в этом списке, немедленно обратитесь к представителю группы.",
        "spec": "Специальность",
        "spec_sub": "Специализация",
        "level": "Уровень образования",
        "group": "Группа",
        "course": "Курс",
        "section": "Отделение",
        "payment": "Форма оплаты",
        "fin": "FIN-код",
        "active_req": "⏳ Активные запросы",
        "completed_req": "✅ Завершенные запросы",
        "req_date": "📅 Дата запроса",
        "doc_type": "📄 Тип документа",
        "transcript_kind": "📑 Вид транскрипта",
        "submit_to": "🏢 Место представления",
        "pickup_info": "📍 <b>Чтобы забрать ваш документ:</b> Пожалуйста, подойдите в аудиторию 505 учебного корпуса №1 БГУ.",
        "no_req": "В системе не найдено ваших запросов.",
        "weekend": "Выходные",
        "upper_week": "Верхняя неделя",
        "lower_week": "Нижняя неделя",
        "waiting": "Ожидается выдача",
        "given": "Выдано",
        "given_at": "выдано в",
        "est_time_label": "Время подготовки:",
        "est_transcript": "5-10 рабочих дней",
        "est_embassy": "10-15 рабочих дней",
        "est_normal": "7-10 рабочих дней",
        "cancel_btn": "❌ Отменить заявку",
        "cancel_ok": "✅ Ваша заявка отменена.",
        "cancel_err": "❌ Не удалось отменить заявку: {err}"
    }
}

# ============================================================
# --- OYUN GUŞƏSİ / GAME CORNER / ИГРОВОЙ УГОЛОК ---
# ============================================================

GAME_TXT = {
    "AZE": {
        "corner_title": "🎮 Oyun Guşəsi",
        "corner_sub": "Növbəni gözləyərkən biliklərini sınaqdan keçir, xal topla və əylən! 🚀",
        "blocked_title": "🚫 Dərs Vaxtıdır",
        "blocked_bachelor": "Hörmətli tələbə, siz {kurs}-cü kurs tələbəsi olduğunuz üçün <b>{start}–{end}</b> saatları arası dərs vaxtınızdır. Bu müddətdə oyun oynamaq olmaz — dərsinizə diqqət yetirin! 📚",
        "blocked_magistr": "Hörmətli magistrant, <b>{start}–{end}</b> saatları arası sizin dərs vaxtınızdır. Bu müddətdə oyun oynamaq olmaz — dərsinizə diqqət yetirin! 📚",
        "blocked_footer": "⏰ Dərsdən sonra bura qayıdıb oynaya bilərsiniz!",
        "game1_title": "🌍 Ölkələrin Paytaxtları",
        "game1_desc": "Ölkəni gör, paytaxtını tap!",
        "game2_title": "➗ Riyazi Hesablama",
        "game2_desc": "Sürətli hesablama bacarığını sərgilə!",
        "game3_title": "💻 İnformatika",
        "game3_desc": "Kompüter elmləri biliyini yoxla!",
        "game4_title": "📈 İqtisadiyyat",
        "game4_desc": "İqtisadi anlayışları nə qədər bilirsən?",
        "start_btn": "▶️ Başla",
        "finish_btn": "🏁 Bitir",
        "next_btn": "➡️ Cavabla",
        "restart_btn": "🔄 Yenidən Oyna",
        "question_of": "Sual {cur}",
        "score_label": "Xal",
        "time_left_label": "⏱️ Qalan vaxt",
        "time_up_text": "⌛ Vaxt bitdi!",
        "seconds_short": "san.",
        "correct_txt": "✅ Düzgün cavab! (+{pts} xal)",
        "wrong_txt": "❌ Səhv! Düzgün cavab: <b>{correct}</b> ({pts} xal)",
        "result_title": "🏆 Nəticə",
        "points_suffix": "xal",
        "duration_label": "⏳ Neçə dəqiqəlik oynamaq istəyirsən?",
        "duration_30": "30 saniyə",
        "duration_60": "1 dəqiqə",
        "duration_120": "2 dəqiqə",
        "answered_label": "Cavablanan sual",
        "correct_count_label": "✅ Düzgün",
        "wrong_count_label": "❌ Səhv",
        "choose_game_title": "👇 Bir oyun seç:",
        "select_btn": "▶️ Seç",
        "back_to_menu_btn": "⬅️ Oyun Menyusuna Qayıt",
        "tier_excellent": [
            "🌟 Möhtəşəmsən! Sən əsl bilik ustasısan, təbriklər! 🎉",
            "🏆 Əla nəticə! Bu sürət və bilik səni gələcəkdə uğura aparacaq! 💪",
            "🔥 Vay! Nəticən inanılmazdır, davam et belə!"
        ],
        "tier_good": [
            "👏 Pis deyil! Bir az da çalışsan, tam mükəmməl olacaq!",
            "💡 Yaxşı nəticədir! Biliyini artırmaq üçün bir də sına!",
            "🙂 Yaxşısan, amma zirvəyə hələ bir addım var — hadi bir də!"
        ],
        "tier_low": [
            "😅 Heç problem deyil, bu dəfə şansın gətirmədi — amma zarafat gəldi, bəs sən? 😂",
            "🤔 Kitabları bir az da vərəqləmək lazımdır deyəsən... amma cəhd üçün alqış! 👏",
            "😂 Beyin bu gün qəhvə fasiləsindəymiş deyəsən! Yenidən sına, ustalaş!"
        ]
    },
    "EN": {
        "corner_title": "🎮 Game Corner",
        "corner_sub": "Test your knowledge while you wait, earn points and have fun! 🚀",
        "blocked_title": "🚫 It's Class Time",
        "blocked_bachelor": "Dear student, since you are a {kurs}th-year student, <b>{start}–{end}</b> is your class time. Games are not allowed during this period — please focus on your lesson! 📚",
        "blocked_magistr": "Dear graduate student, <b>{start}–{end}</b> is your class time. Games are not allowed during this period — please focus on your lesson! 📚",
        "blocked_footer": "⏰ Come back after class to play!",
        "game1_title": "🌍 Country Capitals",
        "game1_desc": "See the country, find its capital!",
        "game2_title": "➗ Math Calculation",
        "game2_desc": "Show off your quick math skills!",
        "game3_title": "💻 Computer Science",
        "game3_desc": "Test your informatics knowledge!",
        "game4_title": "📈 Economics",
        "game4_desc": "How well do you know economic concepts?",
        "start_btn": "▶️ Start",
        "finish_btn": "🏁 Finish",
        "next_btn": "➡️ Answer",
        "restart_btn": "🔄 Play Again",
        "question_of": "Question {cur}",
        "score_label": "Score",
        "time_left_label": "⏱️ Time left",
        "time_up_text": "⌛ Time's up!",
        "seconds_short": "sec",
        "correct_txt": "✅ Correct answer! (+{pts} pts)",
        "wrong_txt": "❌ Wrong! Correct answer: <b>{correct}</b> ({pts} pts)",
        "result_title": "🏆 Result",
        "points_suffix": "pts",
        "duration_label": "⏳ How long do you want to play?",
        "duration_30": "30 seconds",
        "duration_60": "1 minute",
        "duration_120": "2 minutes",
        "answered_label": "Questions answered",
        "correct_count_label": "✅ Correct",
        "wrong_count_label": "❌ Wrong",
        "choose_game_title": "👇 Choose a game:",
        "select_btn": "▶️ Select",
        "back_to_menu_btn": "⬅️ Back to Game Menu",
        "tier_excellent": [
            "🌟 Amazing! You're a true knowledge master, congratulations! 🎉",
            "🏆 Excellent result! This speed and knowledge will bring you success! 💪",
            "🔥 Wow! Your result is incredible, keep it up!"
        ],
        "tier_good": [
            "👏 Not bad! A little more practice and you'll be perfect!",
            "💡 Good result! Try again to boost your knowledge!",
            "🙂 You're good, but the top is still one step away — go again!"
        ],
        "tier_low": [
            "😅 No worries, luck wasn't on your side this time — but it made us smile, how about you? 😂",
            "🤔 Looks like it's time to hit the books a bit more... but bravo for trying! 👏",
            "😂 Seems your brain was on a coffee break today! Try again and level up!"
        ]
    },
    "RU": {
        "corner_title": "🎮 Игровой уголок",
        "corner_sub": "Проверь свои знания в ожидании очереди, набери очки и повеселись! 🚀",
        "blocked_title": "🚫 Сейчас время занятий",
        "blocked_bachelor": "Уважаемый студент, так как вы студент {kurs}-го курса, <b>{start}–{end}</b> — ваше время занятий. В этот период играть нельзя — сосредоточьтесь на учёбе! 📚",
        "blocked_magistr": "Уважаемый магистрант, <b>{start}–{end}</b> — ваше время занятий. В этот период играть нельзя — сосредоточьтесь на учёбе! 📚",
        "blocked_footer": "⏰ Возвращайтесь после занятий, чтобы поиграть!",
        "game1_title": "🌍 Столицы стран",
        "game1_desc": "Увидь страну, найди её столицу!",
        "game2_title": "➗ Математический счёт",
        "game2_desc": "Покажи свои навыки быстрого счёта!",
        "game3_title": "💻 Информатика",
        "game3_desc": "Проверь свои знания в информатике!",
        "game4_title": "📈 Экономика",
        "game4_desc": "Насколько хорошо ты знаешь экономику?",
        "start_btn": "▶️ Начать",
        "finish_btn": "🏁 Завершить",
        "next_btn": "➡️ Ответить",
        "restart_btn": "🔄 Играть снова",
        "question_of": "Вопрос {cur}",
        "score_label": "Очки",
        "time_left_label": "⏱️ Осталось времени",
        "time_up_text": "⌛ Время вышло!",
        "seconds_short": "сек",
        "correct_txt": "✅ Правильный ответ! (+{pts} очков)",
        "wrong_txt": "❌ Неверно! Правильный ответ: <b>{correct}</b> ({pts} очков)",
        "result_title": "🏆 Результат",
        "points_suffix": "очков",
        "duration_label": "⏳ Сколько времени хочешь играть?",
        "duration_30": "30 секунд",
        "duration_60": "1 минута",
        "duration_120": "2 минуты",
        "answered_label": "Отвечено вопросов",
        "correct_count_label": "✅ Верно",
        "wrong_count_label": "❌ Неверно",
        "choose_game_title": "👇 Выбери игру:",
        "select_btn": "▶️ Выбрать",
        "back_to_menu_btn": "⬅️ Вернуться в меню игр",
        "tier_excellent": [
            "🌟 Потрясающе! Ты настоящий мастер знаний, поздравляем! 🎉",
            "🏆 Отличный результат! Эта скорость и знания приведут тебя к успеху! 💪",
            "🔥 Ого! Твой результат невероятен, так держать!"
        ],
        "tier_good": [
            "👏 Неплохо! Ещё немного практики — и будет идеально!",
            "💡 Хороший результат! Попробуй ещё раз, чтобы прокачать знания!",
            "🙂 Ты молодец, но до вершины ещё один шаг — давай ещё раз!"
        ],
        "tier_low": [
            "😅 Не беда, удача сегодня не на твоей стороне — зато повеселил нас, а ты? 😂",
            "🤔 Похоже, книги снова зовут... но браво за попытку! 👏",
            "😂 Кажется, мозг сегодня был на кофе-паузе! Попробуй ещё раз и прокачайся!"
        ]
    }
}

# Ölkə-Paytaxt sualları (AZE / EN / RU) — geniş bank, təkrarlanmamaq üçün
CAPITALS_BANK = {
    "AZE": [
        ("Azərbaycan", "Bakı", ["Gəncə", "Naxçıvan", "Sumqayıt"]),
        ("Fransa", "Paris", ["London", "Berlin", "Roma"]),
        ("Almaniya", "Berlin", ["Münhen", "Hamburq", "Frankfurt"]),
        ("Yaponiya", "Tokio", ["Osaka", "Kioto", "Nagoya"]),
        ("Kanada", "Ottava", ["Toronto", "Vankuver", "Monreal"]),
        ("Misir", "Qahirə", ["İskəndəriyyə", "Lüksor", "Aswan"]),
        ("Türkiyə", "Ankara", ["İstanbul", "İzmir", "Antalya"]),
        ("Çin", "Pekin", ["Şanxay", "Honq-Konq", "Guançjou"]),
        ("Rusiya", "Moskva", ["Sankt-Peterburq", "Kazan", "Novosibirsk"]),
        ("İspaniya", "Madrid", ["Barselona", "Valensiya", "Sevilya"]),
        ("İtaliya", "Roma", ["Milan", "Neapol", "Venesiya"]),
        ("Braziliya", "Braziliya", ["Rio-de-Janeyro", "San-Paulu", "Salvador"]),
        ("Böyük Britaniya", "London", ["Mançester", "Liverpul", "Bristol"]),
        ("ABŞ", "Vaşinqton", ["Nyu-York", "Los-Anceles", "Çikaqo"]),
        ("Gürcüstan", "Tbilisi", ["Batumi", "Kutaisi", "Rustavi"]),
        ("Hindistan", "Yeni-Dehli", ["Mumbay", "Kəlkətə", "Banqalor"]),
        ("Cənubi Koreya", "Seul", ["Busan", "İnçxon", "Daegu"]),
        ("Meksika", "Mexiko", ["Qvadalaxara", "Monterrey", "Puebla"]),
        ("Argentina", "Buenos-Ayres", ["Kordoba", "Rosario", "Mendosa"]),
        ("Niderland", "Amsterdam", ["Rotterdam", "Haaqa", "Utrext"]),
        ("İsveç", "Stokholm", ["Qoteborq", "Malmö", "Uppsala"]),
        ("Norveç", "Oslo", ["Bergen", "Tronheym", "Stavanger"]),
        ("Polşa", "Varşava", ["Krakov", "Vrotslav", "Poznan"]),
        ("Ukrayna", "Kiyev", ["Xarkov", "Odessa", "Lvov"]),
        ("Qazaxıstan", "Astana", ["Almatı", "Şımkənt", "Karaqandı"]),
        ("İran", "Tehran", ["İsfahan", "Şiraz", "Təbriz"]),
        ("Səudiyyə Ərəbistanı", "Riyad", ["Cidda", "Məkkə", "Mədinə"]),
        ("BƏƏ", "Əbu-Dabi", ["Dubay", "Şarcə", "Əcman"]),
        ("İsveçrə", "Bern", ["Sürix", "Cenevrə", "Bazel"]),
        ("Yunanıstan", "Afina", ["Salonik", "Patra", "Heraklion"]),
        ("Portuqaliya", "Lissabon", ["Porto", "Braqa", "Faru"]),
        ("Belçika", "Brüssel", ["Antverpen", "Gent", "Brüj"]),
        ("Avstriya", "Vyana", ["Qraz", "Linz", "Zalsburq"]),
        ("Finlandiya", "Helsinki", ["Espo", "Tampere", "Turku"]),
        ("Malayziya", "Kuala-Lumpur", ["Penang", "Cohor-Bahru", "İpoh"]),
        ("İndoneziya", "Cakarta", ["Bali", "Surabaya", "Bandung"]),
        ("Pakistan", "İslamabad", ["Karaçi", "Lahor", "Faysalabad"]),
        ("Özbəkistan", "Daşkənd", ["Səmərqənd", "Buxara", "Namanqan"]),
        ("Belarus", "Minsk", ["Qomel", "Vitebsk", "Mogilyov"]),
        ("İsrail", "Yerusəlim", ["Tel-Əviv", "Hayfa", "Aşdod"]),
    ],
    "EN": [
        ("Azerbaijan", "Baku", ["Ganja", "Nakhchivan", "Sumgait"]),
        ("France", "Paris", ["London", "Berlin", "Rome"]),
        ("Germany", "Berlin", ["Munich", "Hamburg", "Frankfurt"]),
        ("Japan", "Tokyo", ["Osaka", "Kyoto", "Nagoya"]),
        ("Canada", "Ottawa", ["Toronto", "Vancouver", "Montreal"]),
        ("Egypt", "Cairo", ["Alexandria", "Luxor", "Aswan"]),
        ("Turkey", "Ankara", ["Istanbul", "Izmir", "Antalya"]),
        ("China", "Beijing", ["Shanghai", "Hong Kong", "Guangzhou"]),
        ("Russia", "Moscow", ["Saint Petersburg", "Kazan", "Novosibirsk"]),
        ("Spain", "Madrid", ["Barcelona", "Valencia", "Seville"]),
        ("Italy", "Rome", ["Milan", "Naples", "Venice"]),
        ("Brazil", "Brasília", ["Rio de Janeiro", "São Paulo", "Salvador"]),
        ("United Kingdom", "London", ["Manchester", "Liverpool", "Bristol"]),
        ("USA", "Washington D.C.", ["New York", "Los Angeles", "Chicago"]),
        ("Georgia", "Tbilisi", ["Batumi", "Kutaisi", "Rustavi"]),
        ("India", "New Delhi", ["Mumbai", "Kolkata", "Bangalore"]),
        ("South Korea", "Seoul", ["Busan", "Incheon", "Daegu"]),
        ("Mexico", "Mexico City", ["Guadalajara", "Monterrey", "Puebla"]),
        ("Argentina", "Buenos Aires", ["Cordoba", "Rosario", "Mendoza"]),
        ("Netherlands", "Amsterdam", ["Rotterdam", "The Hague", "Utrecht"]),
        ("Sweden", "Stockholm", ["Gothenburg", "Malmö", "Uppsala"]),
        ("Norway", "Oslo", ["Bergen", "Trondheim", "Stavanger"]),
        ("Poland", "Warsaw", ["Krakow", "Wroclaw", "Poznan"]),
        ("Ukraine", "Kyiv", ["Kharkiv", "Odesa", "Lviv"]),
        ("Kazakhstan", "Astana", ["Almaty", "Shymkent", "Karaganda"]),
        ("Iran", "Tehran", ["Isfahan", "Shiraz", "Tabriz"]),
        ("Saudi Arabia", "Riyadh", ["Jeddah", "Mecca", "Medina"]),
        ("UAE", "Abu Dhabi", ["Dubai", "Sharjah", "Ajman"]),
        ("Switzerland", "Bern", ["Zurich", "Geneva", "Basel"]),
        ("Greece", "Athens", ["Thessaloniki", "Patras", "Heraklion"]),
        ("Portugal", "Lisbon", ["Porto", "Braga", "Faro"]),
        ("Belgium", "Brussels", ["Antwerp", "Ghent", "Bruges"]),
        ("Austria", "Vienna", ["Graz", "Linz", "Salzburg"]),
        ("Finland", "Helsinki", ["Espoo", "Tampere", "Turku"]),
        ("Malaysia", "Kuala Lumpur", ["Penang", "Johor Bahru", "Ipoh"]),
        ("Indonesia", "Jakarta", ["Bali", "Surabaya", "Bandung"]),
        ("Pakistan", "Islamabad", ["Karachi", "Lahore", "Faisalabad"]),
        ("Uzbekistan", "Tashkent", ["Samarkand", "Bukhara", "Namangan"]),
        ("Belarus", "Minsk", ["Gomel", "Vitebsk", "Mogilev"]),
        ("Israel", "Jerusalem", ["Tel Aviv", "Haifa", "Ashdod"]),
    ],
    "RU": [
        ("Азербайджан", "Баку", ["Гянджа", "Нахчыван", "Сумгайыт"]),
        ("Франция", "Париж", ["Лондон", "Берлин", "Рим"]),
        ("Германия", "Берлин", ["Мюнхен", "Гамбург", "Франкфурт"]),
        ("Япония", "Токио", ["Осака", "Киото", "Нагоя"]),
        ("Канада", "Оттава", ["Торонто", "Ванкувер", "Монреаль"]),
        ("Египет", "Каир", ["Александрия", "Луксор", "Асуан"]),
        ("Турция", "Анкара", ["Стамбул", "Измир", "Анталья"]),
        ("Китай", "Пекин", ["Шанхай", "Гонконг", "Гуанчжоу"]),
        ("Россия", "Москва", ["Санкт-Петербург", "Казань", "Новосибирск"]),
        ("Испания", "Мадрид", ["Барселона", "Валенсия", "Севилья"]),
        ("Италия", "Рим", ["Милан", "Неаполь", "Венеция"]),
        ("Бразилия", "Бразилиа", ["Рио-де-Жанейро", "Сан-Паулу", "Сальвадор"]),
        ("Великобритания", "Лондон", ["Манчестер", "Ливерпуль", "Бристоль"]),
        ("США", "Вашингтон", ["Нью-Йорк", "Лос-Анджелес", "Чикаго"]),
        ("Грузия", "Тбилиси", ["Батуми", "Кутаиси", "Рустави"]),
        ("Индия", "Нью-Дели", ["Мумбаи", "Калькутта", "Бангалор"]),
        ("Южная Корея", "Сеул", ["Пусан", "Инчхон", "Тэгу"]),
        ("Мексика", "Мехико", ["Гвадалахара", "Монтеррей", "Пуэбла"]),
        ("Аргентина", "Буэнос-Айрес", ["Кордова", "Росарио", "Мендоса"]),
        ("Нидерланды", "Амстердам", ["Роттердам", "Гаага", "Утрехт"]),
        ("Швеция", "Стокгольм", ["Гётеборг", "Мальмё", "Уппсала"]),
        ("Норвегия", "Осло", ["Берген", "Тронхейм", "Ставангер"]),
        ("Польша", "Варшава", ["Краков", "Вроцлав", "Познань"]),
        ("Украина", "Киев", ["Харьков", "Одесса", "Львов"]),
        ("Казахстан", "Астана", ["Алматы", "Шымкент", "Караганда"]),
        ("Иран", "Тегеран", ["Исфахан", "Шираз", "Тебриз"]),
        ("Саудовская Аравия", "Эр-Рияд", ["Джидда", "Мекка", "Медина"]),
        ("ОАЭ", "Абу-Даби", ["Дубай", "Шарджа", "Аджман"]),
        ("Швейцария", "Берн", ["Цюрих", "Женева", "Базель"]),
        ("Греция", "Афины", ["Салоники", "Патры", "Ираклион"]),
        ("Португалия", "Лиссабон", ["Порту", "Брага", "Фару"]),
        ("Бельгия", "Брюссель", ["Антверпен", "Гент", "Брюгге"]),
        ("Австрия", "Вена", ["Грац", "Линц", "Зальцбург"]),
        ("Финляндия", "Хельсинки", ["Эспоо", "Тампере", "Турку"]),
        ("Малайзия", "Куала-Лумпур", ["Пенанг", "Джохор-Бару", "Ипох"]),
        ("Индонезия", "Джакарта", ["Бали", "Сурабая", "Бандунг"]),
        ("Пакистан", "Исламабад", ["Карачи", "Лахор", "Фейсалабад"]),
        ("Узбекистан", "Ташкент", ["Самарканд", "Бухара", "Наманган"]),
        ("Беларусь", "Минск", ["Гомель", "Витебск", "Могилёв"]),
        ("Израиль", "Иерусалим", ["Тель-Авив", "Хайфа", "Ашдод"]),
    ],
}

# İnformatika sualları — geniş bank
INFORMATICS_BANK = {
    "AZE": [
        ("HTML nəyin qısaldılmış formasıdır?", "HyperText Markup Language", ["High Text Machine Language", "Home Tool Markup Language", "Hyper Transfer Markup Link"]),
        ("Kompüterin \"beyni\" adlanan hissəsi hansıdır?", "CPU (Mərkəzi Prosessor)", ["RAM", "SSD", "GPU"]),
        ("Binar say sistemində hansı rəqəmlər istifadə olunur?", "0 və 1", ["0-9", "A-F", "1-10"]),
        ("Verilənlər bazasını idarə etmək üçün istifadə olunan dil hansıdır?", "SQL", ["HTML", "CSS", "Java"]),
        ("Əməliyyat sistemi (OS) nə deməkdir?", "Sistem və proqramları idarə edən proqram təminatı", ["Yalnız internet brauzeri", "Kompüter viruslarının növü", "Sərt disk"]),
        ("1 bayt neçə bitdən ibarətdir?", "8", ["4", "16", "10"]),
        ("Python hansı növ proqramlaşdırma dilidir?", "Yüksək səviyyəli", ["Aşağı səviyyəli", "Maşın dili", "Assembler"]),
        ("RAM yaddaşın əsas xüsusiyyəti nədir?", "Uçucudur (enerji kəsiləndə silinir)", ["Daimi saxlanılır", "Yalnız oxumaq üçündür", "Sərt diskdən sürətlidir"]),
        ("URL nəyin qısaldılmasıdır?", "Uniform Resource Locator", ["Universal Reading Link", "United Resource Link", "Unified Recall Location"]),
        ("CSS nə üçün istifadə olunur?", "Veb səhifələrin dizaynı üçün", ["Verilənlər bazası üçün", "Şəbəkə təhlükəsizliyi üçün", "Fayl sıxma üçün"]),
        ("\"Alqoritm\" nə deməkdir?", "Məsələni həll etmək üçün addım-addım təlimat", ["Kompüterin fiziki hissəsi", "Proqramlaşdırma dili", "Şəbəkə protokolu"]),
        ("Hansı qurğu daimi (uçucu olmayan) yaddaşa aiddir?", "SSD/HDD", ["RAM", "Cache", "Register"]),
        ("Wi-Fi nəyi ifadə edir?", "Simsiz şəbəkə texnologiyası", ["Kabel bağlantısı", "Proqramlaşdırma dili", "Verilənlər bazası"]),
        ("Firewall (Odluqoruyucu) nəyə xidmət edir?", "Şəbəkəni icazəsiz girişdən qorumaq", ["Faylları sıxmaq", "Şəkilləri redaktə etmək", "Sürəti artırmaq"]),
        ("Hansı bunlardan proqramlaşdırma dilidir?", "Java", ["HTTP", "USB", "Wi-Fi"]),
        ("\"Debugging\" prosesi nəyə aiddir?", "Proqramdakı xətaları aşkarlayıb düzəltmək", ["Yeni kod yazmaq", "Kompüteri söndürmək", "Fayl silmək"]),
        ("Bulud (Cloud) hesablama nə deməkdir?", "İnternet üzərindən resurslardan istifadə", ["Yalnız lokal yaddaş", "Kompüter virusu", "Printer növü"]),
        ("Hansı simvol proqramlaşdırmada şərh (comment) üçün Python-da istifadə olunur?", "#", ["//", "<!-- -->", "/* */"]),
        ("IP ünvanı nəyi ifadə edir?", "Şəbəkədəki qurğunun unikal ünvanı", ["Faylın adı", "Proqramın versiyası", "Şifrənin uzunluğu"]),
        ("\"Verilənlər strukturu\" olaraq hansı doğrudur?", "Massiv (Array)", ["Printer", "Monitor", "Klaviatura"]),
        ("Kompilyator nə edir?", "Mənbə kodunu maşın koduna çevirir", ["Fayl silir", "İnternetə qoşulur", "Şəkil çəkir"]),
        ("\"Sürücü\" (Driver) proqramı nə üçün lazımdır?", "Avadanlıqla əməliyyat sistemi arasında əlaqə yaratmaq", ["Musiqi çalmaq", "Mətn yazmaq", "E-poçt göndərmək"]),
        ("Hansı şəbəkə protokolu veb səhifələri yükləmək üçün istifadə olunur?", "HTTP/HTTPS", ["FTP", "SMTP", "POP3"]),
        ("\"Cache yaddaş\" nə üçündür?", "Tez-tez istifadə olunan məlumatları sürətli çıxarmaq üçün", ["Fayl arxivləşdirmək üçün", "Printerə göndərmək üçün", "Video izləmək üçün"]),
    ],
    "EN": [
        ("What does HTML stand for?", "HyperText Markup Language", ["High Text Machine Language", "Home Tool Markup Language", "Hyper Transfer Markup Link"]),
        ("Which part of a computer is called its \"brain\"?", "CPU (Central Processing Unit)", ["RAM", "SSD", "GPU"]),
        ("Which digits are used in the binary number system?", "0 and 1", ["0-9", "A-F", "1-10"]),
        ("Which language is used to manage databases?", "SQL", ["HTML", "CSS", "Java"]),
        ("What does an Operating System (OS) mean?", "Software that manages the system and programs", ["Only a web browser", "A type of computer virus", "A hard disk"]),
        ("How many bits are there in 1 byte?", "8", ["4", "16", "10"]),
        ("What kind of programming language is Python?", "High-level", ["Low-level", "Machine language", "Assembler"]),
        ("What is a key feature of RAM?", "It's volatile (data is lost when power is off)", ["It stores data permanently", "It's read-only", "It's faster than the CPU"]),
        ("What does URL stand for?", "Uniform Resource Locator", ["Universal Reading Link", "United Resource Link", "Unified Recall Location"]),
        ("What is CSS used for?", "Styling web pages", ["Managing databases", "Network security", "File compression"]),
        ("What does \"algorithm\" mean?", "Step-by-step instructions to solve a problem", ["A physical computer part", "A programming language", "A network protocol"]),
        ("Which of these is a non-volatile storage device?", "SSD/HDD", ["RAM", "Cache", "Register"]),
        ("What does Wi-Fi refer to?", "Wireless networking technology", ["A cable connection", "A programming language", "A database"]),
        ("What is a firewall used for?", "Protecting a network from unauthorized access", ["Compressing files", "Editing images", "Increasing speed"]),
        ("Which of these is a programming language?", "Java", ["HTTP", "USB", "Wi-Fi"]),
        ("What does \"debugging\" refer to?", "Finding and fixing errors in a program", ["Writing new code", "Turning off the computer", "Deleting a file"]),
        ("What does cloud computing mean?", "Using resources over the internet", ["Only local storage", "A computer virus", "A type of printer"]),
        ("Which symbol is used for comments in Python?", "#", ["//", "<!-- -->", "/* */"]),
        ("What does an IP address represent?", "A unique address of a device on a network", ["A file name", "A program version", "A password length"]),
        ("Which of these is a data structure?", "Array", ["Printer", "Monitor", "Keyboard"]),
        ("What does a compiler do?", "Converts source code into machine code", ["Deletes files", "Connects to the internet", "Takes photos"]),
        ("Why is a \"driver\" program needed?", "To let hardware communicate with the OS", ["To play music", "To write text", "To send email"]),
        ("Which network protocol is used to load web pages?", "HTTP/HTTPS", ["FTP", "SMTP", "POP3"]),
        ("What is cache memory used for?", "Quickly accessing frequently used data", ["Archiving files", "Sending to printer", "Watching video"]),
    ],
    "RU": [
        ("Что означает аббревиатура HTML?", "HyperText Markup Language", ["High Text Machine Language", "Home Tool Markup Language", "Hyper Transfer Markup Link"]),
        ("Какую часть компьютера называют его \"мозгом\"?", "CPU (Центральный процессор)", ["RAM", "SSD", "GPU"]),
        ("Какие цифры используются в двоичной системе счисления?", "0 и 1", ["0-9", "A-F", "1-10"]),
        ("Какой язык используется для управления базами данных?", "SQL", ["HTML", "CSS", "Java"]),
        ("Что означает операционная система (ОС)?", "Программное обеспечение, управляющее системой и программами", ["Только веб-браузер", "Вид компьютерного вируса", "Жёсткий диск"]),
        ("Сколько бит в 1 байте?", "8", ["4", "16", "10"]),
        ("Какой тип языка программирования — Python?", "Высокого уровня", ["Низкого уровня", "Машинный язык", "Ассемблер"]),
        ("Какая ключевая особенность оперативной памяти (RAM)?", "Она энергозависима (данные стираются при отключении питания)", ["Данные хранятся постоянно", "Только для чтения", "Быстрее процессора"]),
        ("Что означает URL?", "Uniform Resource Locator", ["Universal Reading Link", "United Resource Link", "Unified Recall Location"]),
        ("Для чего используется CSS?", "Для оформления веб-страниц", ["Для управления базами данных", "Для сетевой безопасности", "Для сжатия файлов"]),
        ("Что означает \"алгоритм\"?", "Пошаговая инструкция для решения задачи", ["Физическая часть компьютера", "Язык программирования", "Сетевой протокол"]),
        ("Что из перечисленного относится к энергонезависимой памяти?", "SSD/HDD", ["RAM", "Кэш", "Регистр"]),
        ("Что означает Wi-Fi?", "Технология беспроводной сети", ["Кабельное соединение", "Язык программирования", "База данных"]),
        ("Для чего нужен файрвол (брандмауэр)?", "Защита сети от несанкционированного доступа", ["Сжатие файлов", "Редактирование изображений", "Увеличение скорости"]),
        ("Что из перечисленного является языком программирования?", "Java", ["HTTP", "USB", "Wi-Fi"]),
        ("Что означает \"отладка\" (debugging)?", "Поиск и исправление ошибок в программе", ["Написание нового кода", "Выключение компьютера", "Удаление файла"]),
        ("Что означают облачные вычисления?", "Использование ресурсов через интернет", ["Только локальное хранилище", "Компьютерный вирус", "Вид принтера"]),
        ("Какой символ используется для комментариев в Python?", "#", ["//", "<!-- -->", "/* */"]),
        ("Что представляет собой IP-адрес?", "Уникальный адрес устройства в сети", ["Имя файла", "Версия программы", "Длина пароля"]),
        ("Что из перечисленного является структурой данных?", "Массив", ["Принтер", "Монитор", "Клавиатура"]),
        ("Что делает компилятор?", "Преобразует исходный код в машинный код", ["Удаляет файлы", "Подключается к интернету", "Делает фото"]),
        ("Зачем нужна программа-драйвер?", "Для связи оборудования с операционной системой", ["Для воспроизведения музыки", "Для написания текста", "Для отправки почты"]),
        ("Какой сетевой протокол используется для загрузки веб-страниц?", "HTTP/HTTPS", ["FTP", "SMTP", "POP3"]),
        ("Для чего используется кэш-память?", "Для быстрого доступа к часто используемым данным", ["Для архивирования файлов", "Для отправки на принтер", "Для просмотра видео"]),
    ],
}

# İqtisadiyyat sualları — geniş bank
ECONOMICS_BANK = {
    "AZE": [
        ("İnflyasiya nə deməkdir?", "Qiymətlərin ümumi səviyyəsinin artması", ["Qiymətlərin düşməsi", "Valyuta məzənnəsinin sabitliyi", "Əmək haqqının azalması"]),
        ("GDP (ÜDM) nəyi ifadə edir?", "Ölkədə istehsal olunan mal və xidmətlərin ümumi dəyəri", ["Dövlət büdcəsinin gəliri", "Xarici borcun məbləği", "Əhalinin sayı"]),
        ("Tələb və təklif qanununa görə, təklif artdıqda (tələb sabit qalarsa) qiymət necə dəyişir?", "Azalır", ["Artır", "Dəyişmir", "İkiqat artır"]),
        ("Monopoliya bazar növü nədir?", "Bazarda yalnız bir satıcının olması", ["Çoxlu satıcının olması", "Yalnız bir alıcının olması", "Dövlətin bazarı tam idarə etməsi"]),
        ("Mərkəzi Bank hansı əsas funksiyanı yerinə yetirir?", "Pul siyasətini tənzimləmək", ["Vergiləri toplamaq", "Şirkətlərə kredit vermək", "Əmək haqqı təyin etmək"]),
        ("\"Faiz dərəcəsi\" ən çox nə ilə əlaqədardır?", "Kreditlər və əmanətlər", ["İxrac həcmi", "İşsizlik səviyyəsi", "Əhalinin sayı"]),
        ("İxrac nə deməkdir?", "Malların xarici ölkələrə satılması", ["Malların xaricdən alınması", "Daxili istehsal", "Vergi ödənişi"]),
        ("\"Büdcə kəsiri\" nə deməkdir?", "Xərclərin gəlirdən çox olması", ["Gəlirin xərcdən çox olması", "Vergilərin ləğvi", "İxracın artması"]),
        ("Oliqopoliya bazarında neçə əsas satıcı olur?", "Bir neçə böyük satıcı", ["Yalnız bir satıcı", "Saysız-hesabsız satıcı", "Yalnız dövlət"]),
        ("\"Alıcılıq qabiliyyəti\" nəyə aiddir?", "Pulla nə qədər mal/xidmət ala bilmək", ["Bankın kredit siyasəti", "İxracın həcmi", "Vergi dərəcəsi"]),
        ("İşsizlik səviyyəsi necə ölçülür?", "İşsizlərin işçi qüvvəsinə nisbəti", ["Ölkənin əhalisinin sayı ilə", "Orta əmək haqqı ilə", "İxrac həcmi ilə"]),
        ("\"Sərmayə\" (investisiya) nə deməkdir?", "Gələcək mənfəət üçün pul və ya resurs qoyuluşu", ["Malların satılması", "Vergi ödənişi", "Əmək haqqının verilməsi"]),
        ("Bazar iqtisadiyyatında qiymətlər əsasən necə formalaşır?", "Tələb və təklif əsasında", ["Yalnız dövlət tərəfindən", "Təsadüfi olaraq", "Yalnız istehsalçı tərəfindən"]),
        ("\"Devalvasiya\" nə deməkdir?", "Milli valyutanın dəyərinin aşağı düşməsi", ["Valyutanın dəyərinin artması", "Vergilərin artırılması", "İdxalın qadağan edilməsi"]),
        ("Fiskal siyasət kim tərəfindən aparılır?", "Dövlət (hökumət)", ["Mərkəzi Bank", "Kommersiya bankları", "Xüsusi şirkətlər"]),
        ("\"Sərbəst bazar\" iqtisadiyyatının əsas xüsusiyyəti nədir?", "Minimal dövlət müdaxiləsi", ["Bütün qiymətləri dövlət təyin edir", "İxrac qadağandır", "Yalnız bir şirkət fəaliyyət göstərir"]),
    ],
    "EN": [
        ("What does inflation mean?", "A general rise in price levels", ["A fall in prices", "Currency exchange stability", "A decrease in wages"]),
        ("What does GDP represent?", "The total value of goods and services produced in a country", ["The state budget revenue", "The amount of foreign debt", "The population size"]),
        ("According to the law of supply and demand, if supply increases (demand constant), what happens to price?", "It decreases", ["It increases", "It stays the same", "It doubles"]),
        ("What is a monopoly market?", "A market with only one seller", ["A market with many sellers", "A market with only one buyer", "A market fully controlled by the state"]),
        ("What is the main function of a Central Bank?", "Regulating monetary policy", ["Collecting taxes", "Lending money to companies", "Setting wages"]),
        ("\"Interest rate\" is most closely related to what?", "Loans and deposits", ["Export volume", "Unemployment rate", "Population size"]),
        ("What does export mean?", "Selling goods to foreign countries", ["Buying goods from abroad", "Domestic production", "Paying taxes"]),
        ("What does \"budget deficit\" mean?", "Expenses exceeding revenue", ["Revenue exceeding expenses", "Abolishing taxes", "Increasing exports"]),
        ("How many major sellers are there in an oligopoly market?", "A few large sellers", ["Only one seller", "Countless sellers", "Only the state"]),
        ("What does \"purchasing power\" refer to?", "How much goods/services money can buy", ["A bank's credit policy", "Export volume", "Tax rate"]),
        ("How is the unemployment rate measured?", "The ratio of unemployed to the labor force", ["By the country's total population", "By average wages", "By export volume"]),
        ("What does \"investment\" mean?", "Putting money or resources for future profit", ["Selling goods", "Paying taxes", "Paying wages"]),
        ("How are prices mainly formed in a market economy?", "Based on supply and demand", ["Only by the state", "Randomly", "Only by producers"]),
        ("What does \"devaluation\" mean?", "A decrease in the value of the national currency", ["An increase in currency value", "Raising taxes", "Banning imports"]),
        ("Who conducts fiscal policy?", "The state (government)", ["The Central Bank", "Commercial banks", "Private companies"]),
        ("What is the key feature of a \"free market\" economy?", "Minimal state intervention", ["The state sets all prices", "Exports are banned", "Only one company operates"]),
    ],
    "RU": [
        ("Что означает инфляция?", "Общий рост уровня цен", ["Падение цен", "Стабильность валютного курса", "Снижение зарплаты"]),
        ("Что означает ВВП (GDP)?", "Общая стоимость товаров и услуг, произведённых в стране", ["Доход государственного бюджета", "Размер внешнего долга", "Численность населения"]),
        ("Согласно закону спроса и предложения, если предложение растёт (спрос постоянен), как меняется цена?", "Снижается", ["Растёт", "Не меняется", "Удваивается"]),
        ("Что такое монополия?", "Рынок только с одним продавцом", ["Рынок со многими продавцами", "Рынок только с одним покупателем", "Рынок, полностью управляемый государством"]),
        ("Какова основная функция Центрального банка?", "Регулирование денежно-кредитной политики", ["Сбор налогов", "Кредитование компаний", "Установление зарплат"]),
        ("С чем больше всего связана \"процентная ставка\"?", "Кредиты и вклады", ["Объём экспорта", "Уровень безработицы", "Численность населения"]),
        ("Что означает экспорт?", "Продажа товаров за рубеж", ["Покупка товаров за рубежом", "Внутреннее производство", "Уплата налогов"]),
        ("Что означает \"дефицит бюджета\"?", "Превышение расходов над доходами", ["Превышение доходов над расходами", "Отмена налогов", "Рост экспорта"]),
        ("Сколько крупных продавцов на рынке олигополии?", "Несколько крупных продавцов", ["Только один продавец", "Бесчисленное множество продавцов", "Только государство"]),
        ("Что означает \"покупательная способность\"?", "Сколько товаров/услуг можно купить на деньги", ["Кредитная политика банка", "Объём экспорта", "Налоговая ставка"]),
        ("Как измеряется уровень безработицы?", "Отношение безработных к рабочей силе", ["По численности населения страны", "По средней зарплате", "По объёму экспорта"]),
        ("Что означает \"инвестиция\"?", "Вложение денег или ресурсов ради будущей прибыли", ["Продажа товаров", "Уплата налогов", "Выплата зарплаты"]),
        ("Как в основном формируются цены в рыночной экономике?", "На основе спроса и предложения", ["Только государством", "Случайным образом", "Только производителями"]),
        ("Что означает \"девальвация\"?", "Снижение стоимости национальной валюты", ["Рост стоимости валюты", "Повышение налогов", "Запрет импорта"]),
        ("Кто проводит фискальную политику?", "Государство (правительство)", ["Центральный банк", "Коммерческие банки", "Частные компании"]),
        ("Какова ключевая особенность экономики \"свободного рынка\"?", "Минимальное вмешательство государства", ["Государство устанавливает все цены", "Экспорт запрещён", "Работает только одна компания"]),
    ],
}

MATH_QUESTION_TXT = {"AZE": "Neçə edir?", "EN": "What is the result?", "RU": "Чему равно?"}

def generate_math_questions(n, lang, seed=None):
    """Riyazi suallar sonsuz sayda, təkrarsız (praktiki olaraq) generasiya olunur."""
    rnd = random.Random(seed)
    q_text = MATH_QUESTION_TXT.get(lang, MATH_QUESTION_TXT["AZE"])
    questions = []
    ops = ["+", "-", "×", "÷"]
    for _ in range(n):
        op = rnd.choice(ops)
        if op == "+":
            a, b = rnd.randint(10, 99), rnd.randint(10, 99)
            correct = a + b
        elif op == "-":
            a, b = rnd.randint(20, 99), rnd.randint(1, 19)
            correct = a - b
        elif op == "×":
            a, b = rnd.randint(2, 12), rnd.randint(2, 12)
            correct = a * b
        else:
            b = rnd.randint(2, 12)
            correct = rnd.randint(2, 12)
            a = b * correct
        prompt = f"{a} {op} {b} = ? ({q_text})"
        wrong_set = set()
        while len(wrong_set) < 3:
            delta = rnd.choice([-7, -5, -3, -2, -1, 1, 2, 3, 5, 7])
            candidate = correct + delta
            if candidate != correct and candidate not in wrong_set and candidate >= 0:
                wrong_set.add(candidate)
        questions.append((prompt, str(correct), [str(w) for w in wrong_set]))
    return questions

def get_course_number(kurs_value):
    match = re.search(r"\d+", str(kurs_value))
    return int(match.group()) if match else None

# ============================================================
# --- DƏRS VAXTI QAYDALARI (hər kurs / magistr üçün ayrıca) ---
# ============================================================
CLASS_TIME_RULES = {
    1: (datetime.time(8, 30), datetime.time(13, 30)),
    2: (datetime.time(13, 50), datetime.time(18, 55)),
    3: (datetime.time(8, 30), datetime.time(13, 30)),
    4: (datetime.time(13, 50), datetime.time(18, 55)),
    "magistr": (datetime.time(17, 20), datetime.time(20, 40)),
}

def _now_baku():
    try:
        if ZoneInfo is not None:
            return datetime.datetime.now(ZoneInfo("Asia/Baku"))
    except Exception:
        pass
    return datetime.datetime.now()

def get_class_rule_key(kurs_value, is_magistr):
    return "magistr" if is_magistr else get_course_number(kurs_value)

def is_weekend_baku():
    """Şənbə və bazar günləri (Bakı vaxtı) — dərs vaxtı məhdudiyyəti tətbiq olunmur."""
    return _now_baku().weekday() >= 5

def get_active_class_window(kurs_value, is_magistr):
    """İndi dərs vaxtıdırsa (key, start, end) qaytarır, əks halda None."""
    if is_weekend_baku():
        return None
    key = get_class_rule_key(kurs_value, is_magistr)
    rule = CLASS_TIME_RULES.get(key)
    if not rule:
        return None
    start, end = rule
    now = _now_baku().time()
    if start <= now <= end:
        return key, start, end
    return None

def minutes_until_class(kurs_value, is_magistr):
    """Dərsin başlamasına neçə dəqiqə qalıb (dərs vaxtı bu gün hələ başlamayıbsa), yoxsa None."""
    if is_weekend_baku():
        return None
    rule = CLASS_TIME_RULES.get(get_class_rule_key(kurs_value, is_magistr))
    if not rule:
        return None
    now = _now_baku()
    start_dt = now.replace(hour=rule[0].hour, minute=rule[0].minute, second=0, microsecond=0)
    if now < start_dt:
        return int((start_dt - now).total_seconds() // 60)
    return None

def check_class_time_block(kurs_value, is_magistr, lang):
    """Dərs vaxtı yoxlaması: tələbənin kursuna görə oyun oynamağın qadağan olunduğu saatları müəyyən edir."""
    gt = GAME_TXT[lang]
    window = get_active_class_window(kurs_value, is_magistr)
    if not window:
        return None
    key, start, end = window
    s, e = start.strftime("%H:%M"), end.strftime("%H:%M")
    if key == "magistr":
        return gt["blocked_magistr"].format(start=s, end=e)
    return gt["blocked_bachelor"].format(kurs=key, start=s, end=e)

def render_game_timer_js(unique_key, seconds, label, time_up_text, sec_short):
    """Vaxt badge-i əsas səhifədə (parent document) göstərilir, JS də ora hədəflənir - beləliklə saniyələr
    doğru şəkildə geriyə sayılır (əvvəlki versiyada badge səhvən iframe daxilində qalırdı)."""
    badge_id = f"game-timer-target-{unique_key}"
    st.markdown(f'<div class="game-timer-badge {badge_id}">⏱️ --</div>', unsafe_allow_html=True)
    js = f"""
    <script>
    (function() {{
        const totalSeconds = {seconds};
        const startTs = Date.now();
        const doc = window.parent.document;
        function tick() {{
            const els = doc.getElementsByClassName("{badge_id}");
            if (!els || els.length === 0) return;
            const el = els[els.length - 1];
            const elapsed = Math.floor((Date.now() - startTs) / 1000);
            const remaining = totalSeconds - elapsed;
            if (remaining <= 0) {{
                el.innerText = "{time_up_text}";
                el.classList.add("game-timer-up");
                clearInterval(timerInterval);
                return;
            }}
            el.innerText = "{label}: " + remaining + " {sec_short}";
        }}
        const timerInterval = setInterval(tick, 1000);
        tick();
    }})();
    </script>
    """
    components.html(js, height=0, width=0)

def _get_next_question(game_key, lang, question_bank, dynamic_generator):
    """Sual bankından təkrarlanmadan növbəti sualı çıxarır (bank bitəndə yenidən qarışdırılıb davam edir).
    Riyaziyyat oyunu üçün hər dəfə yeni sual generasiya olunur (praktiki olaraq sonsuzdur)."""
    if dynamic_generator:
        return dynamic_generator(1, lang)[0]

    queue_key = f"gm_{game_key}_queue"
    last_key = f"gm_{game_key}_last_q"
    queue = st.session_state.get(queue_key) or []

    if not queue:
        pool = list(question_bank[lang])
        random.shuffle(pool)
        last_q = st.session_state.get(last_key)
        if last_q and len(pool) > 1 and pool[0][0] == last_q:
            pool[0], pool[1] = pool[1], pool[0]
        queue = pool

    q = queue.pop(0)
    st.session_state[queue_key] = queue
    st.session_state[last_key] = q[0]
    return q

def _reset_game_state(game_key):
    for suffix in ["started", "finished", "duration", "curq", "curopts", "round", "score",
                   "correctcnt", "wrongcnt", "starttime", "feedback", "queue", "last_q"]:
        st.session_state.pop(f"gm_{game_key}_{suffix}", None)

def render_quiz_game(game_key, icon_title, desc, question_bank, lang, gt, dynamic_generator=None, correct_pts=10, wrong_pts=-5):
    started_key = f"gm_{game_key}_started"
    finished_key = f"gm_{game_key}_finished"
    duration_key = f"gm_{game_key}_duration"
    curq_key = f"gm_{game_key}_curq"
    curopts_key = f"gm_{game_key}_curopts"
    round_key = f"gm_{game_key}_round"
    score_key = f"gm_{game_key}_score"
    correctcnt_key = f"gm_{game_key}_correctcnt"
    wrongcnt_key = f"gm_{game_key}_wrongcnt"
    starttime_key = f"gm_{game_key}_starttime"
    lastfeedback_key = f"gm_{game_key}_feedback"
    queue_key = f"gm_{game_key}_queue"
    lastq_key = f"gm_{game_key}_last_q"

    defaults = [
        (started_key, False), (finished_key, False), (duration_key, 60),
        (curq_key, None), (curopts_key, None), (round_key, 0),
        (score_key, 0), (correctcnt_key, 0), (wrongcnt_key, 0),
        (starttime_key, None), (lastfeedback_key, None), (queue_key, None), (lastq_key, None),
    ]
    for k, default in defaults:
        if k not in st.session_state:
            st.session_state[k] = default

    def load_new_question():
        q_text, correct, wrong_opts = _get_next_question(game_key, lang, question_bank, dynamic_generator)
        options = wrong_opts + [correct]
        rnd = random.Random(f"{game_key}_{st.session_state[round_key]}_{q_text}")
        rnd.shuffle(options)
        st.session_state[curq_key] = (q_text, correct)
        st.session_state[curopts_key] = options

    def start_game(duration_seconds):
        st.session_state[queue_key] = None
        st.session_state[lastq_key] = None
        st.session_state[duration_key] = duration_seconds
        st.session_state[score_key] = 0
        st.session_state[correctcnt_key] = 0
        st.session_state[wrongcnt_key] = 0
        st.session_state[round_key] = 0
        st.session_state[started_key] = True
        st.session_state[finished_key] = False
        st.session_state[lastfeedback_key] = None
        st.session_state[starttime_key] = datetime.datetime.now().timestamp()
        load_new_question()

    def finish_game():
        st.session_state[finished_key] = True
        st.session_state[started_key] = False

    def go_to_menu():
        st.session_state["gm_active_game"] = None
        _reset_game_state(game_key)

    st.markdown(f'<div class="game-card"><div class="game-card-title">{icon_title}</div><div class="game-card-desc">{desc}</div>', unsafe_allow_html=True)

    if not st.session_state[started_key] and not st.session_state[finished_key]:
        # --- VAXT SEÇİMİ ---
        st.markdown(f'<div class="game-duration-label">{gt["duration_label"]}</div>', unsafe_allow_html=True)
        d1, d2, d3 = st.columns(3)
        with d1:
            st.button(gt["duration_30"], key=f"btn_dur30_{game_key}", on_click=start_game, args=(30,), use_container_width=True)
        with d2:
            st.button(gt["duration_60"], key=f"btn_dur60_{game_key}", on_click=start_game, args=(60,), use_container_width=True)
        with d3:
            st.button(gt["duration_120"], key=f"btn_dur120_{game_key}", on_click=start_game, args=(120,), use_container_width=True)

    elif st.session_state[started_key] and not st.session_state[finished_key]:
        # --- OYUN GEDİR ---
        elapsed = datetime.datetime.now().timestamp() - st.session_state[starttime_key]
        remaining = st.session_state[duration_key] - elapsed

        if remaining <= 0:
            finish_game()
            st.rerun()
        else:
            render_game_timer_js(f"{game_key}_{st.session_state[round_key]}", remaining, gt["time_left_label"], gt["time_up_text"], gt["seconds_short"])

            score = st.session_state[score_key]
            q_text, correct = st.session_state[curq_key]
            options = st.session_state[curopts_key]
            round_num = st.session_state[round_key] + 1

            st.markdown(f'<div class="game-question-label">{gt["question_of"].format(cur=round_num)} &nbsp;|&nbsp; {gt["score_label"]}: {score} {gt["points_suffix"]} &nbsp;|&nbsp; {gt["correct_count_label"]}: {st.session_state[correctcnt_key]} &nbsp; {gt["wrong_count_label"]}: {st.session_state[wrongcnt_key]}</div>', unsafe_allow_html=True)
            st.markdown(f'<div class="game-question-text">❓ {q_text}</div>', unsafe_allow_html=True)

            choice = st.radio(" ", options, key=f"choice_{game_key}_{round_num}", label_visibility="collapsed")

            c1, c2 = st.columns([2, 1])
            with c1:
                if st.button(gt["next_btn"], key=f"btn_next_{game_key}_{round_num}", use_container_width=True):
                    now_ts = datetime.datetime.now().timestamp()
                    still_time = (now_ts - st.session_state[starttime_key]) < st.session_state[duration_key]
                    if choice == correct:
                        st.session_state[score_key] += correct_pts
                        st.session_state[correctcnt_key] += 1
                        st.session_state[lastfeedback_key] = ("ok", gt["correct_txt"].format(pts=f"+{correct_pts}"))
                    else:
                        st.session_state[score_key] += wrong_pts
                        st.session_state[wrongcnt_key] += 1
                        st.session_state[lastfeedback_key] = ("bad", gt["wrong_txt"].format(correct=correct, pts=wrong_pts))
                    st.session_state[round_key] += 1
                    if still_time:
                        load_new_question()
                        st.rerun()
                    else:
                        finish_game()
                        st.rerun()
            with c2:
                st.button(gt["finish_btn"], key=f"btn_finish_{game_key}_{round_num}", on_click=finish_game, use_container_width=True)

            if st.session_state[lastfeedback_key]:
                kind, msg = st.session_state[lastfeedback_key]
                css_cls = "game-feedback-ok" if kind == "ok" else "game-feedback-bad"
                st.markdown(f'<div class="{css_cls}">{msg}</div>', unsafe_allow_html=True)

    else:
        # --- NƏTİCƏ EKRANI ---
        score = st.session_state[score_key]
        correct_cnt = st.session_state[correctcnt_key]
        wrong_cnt = st.session_state[wrongcnt_key]
        answered = correct_cnt + wrong_cnt
        pct = (correct_cnt / answered * 100) if answered else 0

        if answered == 0:
            tier = gt["tier_good"]
        elif pct >= 80:
            tier = gt["tier_excellent"]
        elif pct >= 50:
            tier = gt["tier_good"]
        else:
            tier = gt["tier_low"]
        rnd = random.Random(f"{game_key}_{score}_{answered}_{correct_cnt}")
        message = rnd.choice(tier)

        st.markdown(f'''
        <div class="game-result-box">
            <div class="game-result-title">{gt["result_title"]}</div>
            <div class="game-result-score">{score} {gt["points_suffix"]}</div>
            <div class="game-result-stats">{gt["answered_label"]}: {answered} &nbsp;|&nbsp; {gt["correct_count_label"]}: {correct_cnt} &nbsp;|&nbsp; {gt["wrong_count_label"]}: {wrong_cnt}</div>
            <div class="game-result-msg">{message}</div>
        </div>
        ''', unsafe_allow_html=True)

        def restart():
            st.session_state[finished_key] = False
            st.session_state[started_key] = False
            st.session_state[curq_key] = None
            st.session_state[curopts_key] = None
            st.session_state[round_key] = 0
            st.session_state[score_key] = 0
            st.session_state[correctcnt_key] = 0
            st.session_state[wrongcnt_key] = 0
            st.session_state[lastfeedback_key] = None
            st.session_state[queue_key] = None
            st.session_state[lastq_key] = None

        r1, r2 = st.columns(2)
        with r1:
            st.button(gt["restart_btn"], key=f"btn_restart_{game_key}", on_click=restart, use_container_width=True)
        with r2:
            st.button(gt["back_to_menu_btn"], key=f"btn_backmenu_result_{game_key}", on_click=go_to_menu, use_container_width=True)

    st.markdown('</div>', unsafe_allow_html=True)

def render_game_corner(kurs_value, is_magistr, lang):
    gt = GAME_TXT.get(lang, GAME_TXT["AZE"])

    st.markdown(f'''
    <div class="game-corner-header">
        <div class="game-corner-title">{gt["corner_title"]}</div>
        <div class="game-corner-sub">{gt["corner_sub"]}</div>
    </div>
    ''', unsafe_allow_html=True)

    block_msg = check_class_time_block(kurs_value, is_magistr, lang)
    if block_msg:
        st.markdown(f'''
        <div class="game-blocked-box">
            <div class="game-blocked-icon">🚫</div>
            <div class="game-blocked-text">
                <b>{gt["blocked_title"]}</b><br>{block_msg}<br>
                <span class="game-blocked-footer">{gt["blocked_footer"]}</span>
            </div>
        </div>
        ''', unsafe_allow_html=True)
        return

    if "gm_active_game" not in st.session_state:
        st.session_state["gm_active_game"] = None

    games_meta = [
        ("capitals", gt["game1_title"], gt["game1_desc"], CAPITALS_BANK, None),
        ("math", gt["game2_title"], gt["game2_desc"], None, (lambda n, l: generate_math_questions(n, l))),
        ("informatics", gt["game3_title"], gt["game3_desc"], INFORMATICS_BANK, None),
        ("economics", gt["game4_title"], gt["game4_desc"], ECONOMICS_BANK, None),
    ]

    active = st.session_state["gm_active_game"]

    if active is None:
        # --- KOMPAKT OYUN SEÇİM MENYUSU ---
        st.markdown(f'<div class="game-duration-label">{gt["choose_game_title"]}</div>', unsafe_allow_html=True)
        cols = st.columns(2)
        for i, (key, title, desc, bank, gen) in enumerate(games_meta):
            with cols[i % 2]:
                st.markdown(f'<div class="game-menu-card"><div class="game-menu-card-title">{title}</div><div class="game-menu-card-desc">{desc}</div></div>', unsafe_allow_html=True)
                if st.button(gt["select_btn"], key=f"select_game_{key}", use_container_width=True):
                    st.session_state["gm_active_game"] = key
                    st.rerun()
    else:
        # --- SEÇİLMİŞ OYUNUN EKRANI (yalnız 1 oyun render olunur -> kompakt) ---
        meta = next(m for m in games_meta if m[0] == active)
        key, title, desc, bank, gen = meta
        st.markdown('<div class="game-back-row">', unsafe_allow_html=True)
        if st.button(gt["back_to_menu_btn"], key="btn_back_menu_header", use_container_width=True):
            _reset_game_state(key)
            st.session_state["gm_active_game"] = None
            st.rerun()
        st.markdown('</div>', unsafe_allow_html=True)
        render_quiz_game(key, title, desc, bank, lang, gt, dynamic_generator=gen)

# ============================================================
# --- MAGİSTR HAZIRLIĞI: SUAL BANKLARI ---
# Format: (sual, düzgün cavab, [4 yanlış variant], qısa izah)
# Yeni sual əlavə etmək üçün müvafiq siyahıya eyni formatda sətir yazmaq kifayətdir.
# ============================================================
# (sual, düzgün cavab, [4 yanlış variant], qısa izah)
MP_ENGLISH_BANK = [
    # ---- TENSES ----
    ("By the time we arrived, the film ______.", "had already started", ["already started", "has already started", "was already starting", "would already start"], "By the time + Past Simple → əvvəl baş vermiş hadisə Past Perfect ilə bildirilir."),
    ("She ______ in London since 2019.", "has lived", ["lived", "is living", "had lived", "lives"], "since + zaman nöqtəsi → Present Perfect."),
    ("Look! It ______ heavily.", "is raining", ["rains", "rained", "has rained", "was raining"], "Look! → hazırda davam edən hadisə: Present Continuous."),
    ("I can't get in because I ______ my keys.", "have lost", ["lose", "will lose", "was losing", "am losing"], "İndiki nəticəsi olan keçmiş hadisə → Present Perfect."),
    ("By 2030, scientists ______ a cure for the disease.", "will have found", ["will find", "found", "are finding", "have found"], "By + gələcək zaman → Future Perfect."),
    ("While I ______ TV, the phone rang.", "was watching", ["watched", "have watched", "had watched", "watch"], "While + davam edən hərəkət → Past Continuous."),
    ("He ______ for two hours when she finally called.", "had been waiting", ["has been waiting", "waited", "would wait", "is waiting"], "Başqa keçmiş hadisədən əvvəl başlayıb davam edən iş → Past Perfect Continuous."),
    ("I usually ______ up at 7, but yesterday I ______ up at 9.", "get / got", ["get / get", "got / got", "am getting / got", "get / have got"], "usually → Present Simple, yesterday → Past Simple."),
    ("How long ______ English?", "have you been learning", ["did you learn", "do you learn", "were you learning", "will you learn"], "How long + hələ davam edən proses → Present Perfect Continuous."),
    ("I ______ him since we left school.", "haven't seen", ["didn't see", "don't see", "hadn't seen", "wasn't seeing"], "since + Past Simple → əsas cümlədə Present Perfect."),
    ("Water ______ at 100°C.", "boils", ["is boiling", "boiled", "has boiled", "will be boiling"], "Elmi həqiqətlər Present Simple ilə ifadə olunur."),
    ("Ever since he moved here, he ______ a lot of friends.", "has made", ["made", "had made", "was making", "makes"], "Ever since → Present Perfect."),
    # ---- CONDITIONALS / WISH ----
    ("If I ______ you, I would apologize.", "were", ["am", "will be", "had been", "would be"], "Type 2: If + Past Simple, would + V (be → were)."),
    ("If she had studied harder, she ______ the exam.", "would have passed", ["would pass", "will pass", "had passed", "passed"], "Type 3: If + Past Perfect, would have + V3."),
    ("Unless you ______ now, you'll miss the bus.", "leave", ["will leave", "don't leave", "left", "would leave"], "Unless = if not; özü mənfi məna daşıdığı üçün feil müsbət olur."),
    ("I wish I ______ more free time.", "had", ["have", "would have", "had had", "will have"], "İndiki zamana aid təəssüf: wish + Past Simple."),
    ("Had I known about the traffic, I ______ earlier.", "would have left", ["would leave", "will leave", "had left", "left"], "Had I known = If I had known (Type 3 inversiya)."),
    ("I'd rather you ______ smoke here.", "didn't", ["don't", "won't", "haven't", "wouldn't"], "would rather + subject + Past Simple."),
    ("Supposing you ______ the lottery, what would you do?", "won", ["win", "will win", "would win", "have won"], "Supposing + Past Simple ~ Type 2 şərt."),
    ("If it ______ tomorrow, we will cancel the picnic.", "rains", ["will rain", "rained", "would rain", "is raining"], "Type 1: if-hissədə gələcək məna Present Simple ilə verilir."),
    # ---- PASSIVE ----
    ("The bridge ______ in 1998.", "was built", ["built", "is built", "has built", "was building"], "Keçmiş zaman məlum vaxt + passiv → was/were + V3."),
    ("The report ______ by the end of this week.", "will have been finished", ["will finish", "will be finishing", "has finished", "is finishing"], "By the end of + gələcək + passiv → will have been + V3."),
    ("The house ______ at the moment.", "is being painted", ["is painted", "paints", "has painted", "is painting"], "at the moment + passiv → is being + V3."),
    ("She hates ______ what to do.", "being told", ["telling", "to tell", "told", "to be telling"], "hate + gerund; passiv gerund: being + V3."),
    ("The windows ______ yesterday.", "were cleaned", ["cleaned", "have cleaned", "are cleaned", "were cleaning"], "yesterday + passiv → were + V3."),
    ("English ______ all over the world.", "is spoken", ["speaks", "is speaking", "spoke", "has spoken"], "Ümumi fakt + passiv → is/are + V3."),
    # ---- MODALS ----
    ("You ______ smoke here. It's forbidden.", "mustn't", ["don't have to", "needn't", "shouldn't have", "may not to"], "mustn't = qadağandır; don't have to = məcburi deyil."),
    ("He ______ be at home; his car isn't outside.", "can't", ["must", "should", "would", "might"], "Mənfi mühakimə (mümkün deyil) → can't be."),
    ("You ______ have told me earlier! Now it's too late.", "should", ["can", "may", "need", "will"], "should have + V3 → keçmişə irad/təəssüf."),
    ("She ______ speak three languages when she was five.", "could", ["can", "must", "may", "should"], "Keçmişdə bacarıq → could."),
    ("You look pale. You ______ see a doctor.", "had better", ["would better", "have better", "had better to", "better to"], "had better + V (to-suz)."),
    ("We ______ hurry; there is plenty of time.", "needn't", ["mustn't", "can't", "shan't", "oughtn't"], "needn't = lazım deyil."),
    # ---- REPORTED SPEECH ----
    ("He said, \"I am tired.\" → He said that he ______ tired.", "was", ["is", "has been", "will be", "had been"], "Backshift: am/is → was."),
    ("She asked me, \"Where do you live?\" → She asked me where I ______.", "lived", ["live", "do live", "did live", "was living"], "Sual dolayı nitqdə düz söz sırası və backshift: live → lived."),
    ("\"Don't touch it,\" he said to me. → He told me ______ it.", "not to touch", ["don't touch", "didn't touch", "not touching", "to touch not"], "Əmr dolayı nitqdə: told + obyekt + (not) to + V."),
    ("\"I will call you tomorrow,\" she said. → She said she ______ me the next day.", "would call", ["will call", "called", "calls", "had called"], "will → would, tomorrow → the next day."),
    ("\"Have you seen the film?\" he asked. → He asked ______ the film.", "if I had seen", ["that I had seen", "did I see", "have I seen", "if have I seen"], "Yes/No sualı: asked + if/whether + düz söz sırası."),
    # ---- ARTICLES / QUANTIFIERS / AGREEMENT ----
    ("She is ______ honest person.", "an", ["a", "the", "some", "no article"], "honest səsli (h oxunmur) ilə başlayır → an."),
    ("______ Amazon is the largest river in South America.", "The", ["A", "An", "Some", "No article"], "Çay adlarından əvvəl the işlənir."),
    ("I don't have ______ money left.", "much", ["many", "a few", "few", "several"], "money hesabolunmaz isimdir → much."),
    ("There are ______ students in the class than last year.", "fewer", ["less", "little", "a little", "lesser"], "Hesabolunan isim → fewer."),
    ("______ of the two brothers is a doctor.", "Neither", ["None", "No", "All", "Every"], "İki nəfər arasında mənfi → neither."),
    ("He plays ______ guitar very well.", "the", ["a", "an", "some", "no article"], "Musiqi alətlərinin adından əvvəl the."),
    ("Neither Ali nor his friends ______ present.", "were", ["was", "is", "has been", "be"], "Neither...nor: fel yaxın olan subyektə uyğunlaşır (friends → were)."),
    ("Each of the students ______ a certificate.", "received", ["receive", "were receiving", "have received", "are receiving"], "Each of + cəm isim → feil təkdədir."),
    ("The number of students ______ increasing.", "is", ["are", "were", "have", "been"], "The number of → təkdə feil; a number of → cəmdə."),
    # ---- PREPOSITIONS ----
    ("She is afraid ______ spiders.", "of", ["from", "at", "with", "about"], "afraid of."),
    ("He is good ______ mathematics.", "at", ["in", "on", "for", "with"], "good at."),
    ("I look forward ______ you soon.", "to seeing", ["to see", "for seeing", "at seeing", "on see"], "look forward to + gerund."),
    ("The meeting is ______ Monday morning.", "on", ["in", "at", "by", "to"], "Gün adları ilə on."),
    ("He has been working here ______ 2015.", "since", ["for", "from", "during", "in"], "since + zaman nöqtəsi."),
    ("She is interested ______ history.", "in", ["on", "at", "about", "for"], "interested in."),
    ("Baku is famous ______ its Old City.", "for", ["of", "with", "by", "as"], "famous for."),
    ("He apologized ______ being late.", "for", ["of", "about", "to", "at"], "apologize for."),
    ("We arrived ______ the airport at noon.", "at", ["in", "to", "on", "into"], "arrive at (kiçik məkan) / arrive in (şəhər)."),
    # ---- PHRASAL VERBS ----
    ("Please ______ your shoes before entering.", "take off", ["take out", "take up", "take in", "take over"], "take off = çıxarmaq (paltar, ayaqqabı)."),
    ("The company decided to ______ new employees.", "take on", ["take off", "take out", "take up", "take in"], "take on = işə götürmək."),
    ("We ran ______ milk, so I went shopping.", "out of", ["off", "away from", "down", "over"], "run out of = tükənmək."),
    ("She takes ______ her mother; they look alike.", "after", ["over", "up", "on", "in"], "take after = oxşamaq (ailə üzvünə)."),
    ("Could you ______ the music? It's too loud.", "turn down", ["turn up", "turn on", "turn over", "turn in"], "turn down = səsi azaltmaq."),
    ("I can't ______ this noise any longer.", "put up with", ["put up for", "put off with", "put out with", "get up with"], "put up with = dözmək."),
    ("The meeting was ______ because of the storm.", "called off", ["called up", "called in", "called for", "called on"], "call off = ləğv etmək."),
    ("He finally ______ smoking after twenty years.", "gave up", ["gave in", "gave away", "gave out", "gave off"], "give up = tərk etmək."),
    # ---- GERUND / INFINITIVE ----
    ("I enjoy ______ to music.", "listening", ["to listen", "listen", "listened", "to listening"], "enjoy + gerund."),
    ("She decided ______ abroad.", "to study", ["studying", "study", "studied", "to studying"], "decide + infinitive."),
    ("He suggested ______ to the cinema.", "going", ["to go", "go", "went", "to be going"], "suggest + gerund."),
    ("I remember ______ the letter yesterday. (I posted it.)", "posting", ["to post", "post", "to have post", "posted"], "remember + gerund = artıq etdiyini xatırlamaq."),
    ("Don't forget ______ the lights when you leave.", "to turn off", ["turning off", "turn off", "turned off", "to turning off"], "forget + infinitive = etməyi unutmaq."),
    ("It's no use ______ over spilt milk.", "crying", ["to cry", "cry", "cried", "to be crying"], "It's no use + gerund."),
    ("She's too tired ______ anything.", "to do", ["doing", "do", "done", "for doing"], "too + adj + to + V."),
    # ---- RELATIVES / LINKERS ----
    ("The man ______ car was stolen called the police.", "whose", ["who", "which", "whom", "that"], "Mənsubiyyət → whose."),
    ("This is the house ______ I was born.", "where", ["which", "that", "whose", "who"], "Yer bildirən nisbi əvəzlik → where."),
    ("______ he was ill, he went to work.", "Although", ["Because", "Since", "So", "Unless"], "Ziddiyyət → although."),
    ("He was late ______ the heavy traffic.", "because of", ["because", "although", "despite of", "in spite"], "because of + isim."),
    ("She works hard ______ she can buy a house.", "so that", ["so", "in order", "because", "although"], "Məqsəd → so that + clause."),
    ("______ the rain, we went for a walk.", "Despite", ["Although", "Because", "However", "In spite"], "Despite + isim (of yoxdur)."),
    ("She couldn't come. ______, she sent a message.", "However", ["Because", "Although", "Since", "Unless"], "Ziddiyyət bildirən bağlayıcı söz → however."),
    # ---- COMPARISON / INVERSION ----
    ("The more you practise, ______ you become.", "the better", ["better", "the best", "best", "more better"], "The + comparative..., the + comparative."),
    ("He is not as clever ______ his brother.", "as", ["than", "like", "that", "then"], "not as ... as."),
    ("Hardly ______ arrived when it started to rain.", "had she", ["she had", "did she", "has she", "she has"], "Hardly + inversiya + Past Perfect."),
    ("Not only ______ late, but he also forgot the documents.", "was he", ["he was", "did he", "he is", "had he"], "Not only + inversiya."),
    # ---- VOCABULARY ----
    ("Choose the synonym of \"reluctant\": The manager was reluctant to accept the offer.", "unwilling", ["eager", "happy", "ready", "glad"], "reluctant = unwilling (könülsüz)."),
    ("Choose the synonym of \"abundant\".", "plentiful", ["scarce", "rare", "tiny", "limited"], "abundant = bol, çoxlu."),
    ("Choose the synonym of \"postpone\".", "delay", ["cancel", "start", "finish", "repeat"], "postpone = təxirə salmaq."),
    ("Choose the synonym of \"meticulous\".", "careful", ["careless", "lazy", "quick", "noisy"], "meticulous = çox diqqətli."),
    ("Choose the OPPOSITE of \"ancient\".", "modern", ["old", "historic", "antique", "past"], "ancient (qədim) ↔ modern (müasir)."),
    ("Choose the OPPOSITE of \"generous\".", "stingy", ["kind", "polite", "rich", "brave"], "generous (səxavətli) ↔ stingy (xəsis)."),
    ("She always ______ her homework on time.", "does", ["makes", "takes", "gives", "has"], "do homework."),
    ("Everyone can ______ a mistake.", "make", ["do", "take", "get", "have"], "make a mistake."),
    ("There was ______ traffic on the highway.", "heavy", ["strong", "big", "thick", "high"], "heavy traffic (kollokasiya)."),
    ("She spoke very ______ about her achievements. (MODEST)", "modestly", ["modest", "modesty", "modestness", "modestful"], "Feili təyin edən zərf lazımdır: modestly."),
    ("The ______ of the new law surprised everyone. (ANNOUNCE)", "announcement", ["announcer", "announced", "announcing", "announcable"], "The + isim: announcement."),
    ("It is ______ to drive without a seat belt. (LEGAL)", "illegal", ["unlegal", "nonlegal", "dislegal", "inlegal"], "legal → illegal (il- prefiksi)."),
    ("The film was so ______ that I fell asleep. (BORE)", "boring", ["bored", "bore", "boredom", "bores"], "-ing sifəti hadisənin xüsusiyyətini bildirir."),
    ("\"It's raining cats and dogs\" means:", "it is raining very heavily", ["animals are falling", "it is raining lightly", "it is about to stop", "it is snowing"], "İdiom: çox güclü yağış."),
    ("\"Break the ice\" means:", "to start a conversation in a social situation", ["to break something frozen", "to end a friendship", "to stop an argument", "to cool a drink"], "İdiom: ünsiyyəti başlatmaq."),
    ("\"A piece of cake\" means:", "something very easy", ["a dessert", "something expensive", "something hard to share", "something small"], "İdiom: çox asan iş."),
    ("\"Once in a blue moon\" means:", "very rarely", ["every month", "at night", "never", "very often"], "İdiom: çox nadir hallarda."),
    # ---- READING (P1: sleep) ----
    ("Sleep is essential for good health. Adults need seven to nine hours per night, yet many people sleep much less because of work, stress or screen time. Lack of sleep weakens memory and concentration and can raise the risk of serious illnesses such as heart disease. Experts advise going to bed at the same time every day and avoiding phones an hour before sleep.\n\nAccording to the passage, why do many adults sleep too little?", "Because of work, stress or screen time", ["They do not need sleep", "They prefer exercising at night", "Doctors advise them to", "Because of illness only"], "Mətnin 1-ci cümləsinin ardınca səbəblər sadalanır."),
    ("Sleep is essential for good health. Adults need seven to nine hours per night, yet many people sleep much less because of work, stress or screen time. Lack of sleep weakens memory and concentration and can raise the risk of serious illnesses such as heart disease. Experts advise going to bed at the same time every day and avoiding phones an hour before sleep.\n\nWhat do experts recommend?", "A regular bedtime and no phones before sleep", ["Sleeping less than seven hours", "Using phones before bed", "Sleeping only at weekends", "Drinking coffee at night"], "Son cümlə: eyni saatda yatmaq, yuxudan əvvəl telefondan qaçmaq."),
    ("Sleep is essential for good health. Adults need seven to nine hours per night, yet many people sleep much less because of work, stress or screen time. Lack of sleep weakens memory and concentration and can raise the risk of serious illnesses such as heart disease. Experts advise going to bed at the same time every day and avoiding phones an hour before sleep.\n\nThe word \"essential\" is closest in meaning to:", "necessary", ["harmful", "optional", "unusual", "dangerous"], "essential = vacib, zəruri."),
    # ---- READING (P2: Old City) ----
    ("Baku's Old City, known as Icherisheher, was the first site in Azerbaijan to be included in the UNESCO World Heritage List, in 2000. Its narrow streets, ancient walls, the Maiden Tower and the Palace of the Shirvanshahs attract thousands of visitors every year.\n\nWhen was the Old City added to the UNESCO list?", "In 2000", ["In 1991", "In 2007", "In 2012", "In 1918"], "Mətndə açıq göstərilir: in 2000."),
    ("Baku's Old City, known as Icherisheher, was the first site in Azerbaijan to be included in the UNESCO World Heritage List, in 2000. Its narrow streets, ancient walls, the Maiden Tower and the Palace of the Shirvanshahs attract thousands of visitors every year.\n\nWhat can be understood from the passage?", "The Old City is a popular tourist destination", ["The Old City is closed to visitors", "Icherisheher is a modern district", "UNESCO built the Maiden Tower", "The Old City has no walls"], "Hər il minlərlə ziyarətçi cəlb edir."),
    # ---- READING (P3: remote work) ----
    ("Remote work has become common in recent years. Employees save time on commuting and can often organise their day more flexibly. However, some workers feel isolated and find it difficult to separate work from private life. As a result, many companies now prefer a hybrid model, in which staff work from home on some days and from the office on others.\n\nWhat is a hybrid model?", "Working partly from home and partly from the office", ["Working only from the office", "Working only at night", "Working without a manager", "Working in two companies"], "Mətndə hybrid model izah olunur."),
    ("Remote work has become common in recent years. Employees save time on commuting and can often organise their day more flexibly. However, some workers feel isolated and find it difficult to separate work from private life. As a result, many companies now prefer a hybrid model, in which staff work from home on some days and from the office on others.\n\nWhich disadvantage of remote work is mentioned?", "Feeling isolated", ["Longer commuting", "Lower salaries", "Less flexibility", "Noisy offices"], "However ilə başlayan cümlə çatışmazlığı bildirir."),
    ("Remote work has become common in recent years. Employees save time on commuting and can often organise their day more flexibly. However, some workers feel isolated and find it difficult to separate work from private life. As a result, many companies now prefer a hybrid model, in which staff work from home on some days and from the office on others.\n\nThe word \"commuting\" refers to:", "travelling to and from work", ["working overtime", "taking a vacation", "learning online", "sending emails"], "commute = iş yerinə gedib-gəlmək."),
]

MP_INFO_BANK = [
    # ---- aparat təminatı ----
    ("1 KB neçə baytdır (ikilik say sistemi ilə)?", "1024", ["1000", "1020", "512", "2048"], "1 KB = 2¹⁰ = 1024 bayt."),
    ("1 GB neçə MB-dır (ikilik say sistemi ilə)?", "1024", ["512", "2048", "100", "4096"], "1 GB = 1024 MB."),
    ("3 MB neçə KB-dır?", "3072", ["300", "1024", "6144", "3096"], "3 · 1024 = 3072."),
    ("1 bayt neçə bitdir?", "8", ["4", "16", "2", "10"], "1 bayt = 8 bit."),
    ("Kompüterin əsas uçucu yaddaşı hansıdır?", "RAM", ["HDD", "SSD", "ROM", "USB flash"], "RAM enerji kəsiləndə məlumatı itirir."),
    ("Hansı qurğu giriş qurğusudur?", "Skaner", ["Monitor", "Printer", "Proyektor", "Dinamik"], "Skaner məlumatı kompüterə daxil edir."),
    ("Hansı qurğu çıxış qurğusudur?", "Printer", ["Klaviatura", "Siçan", "Skaner", "Mikrofon"], "Printer məlumatı kağıza çıxarır."),
    ("Mərkəzi prosessorun (CPU) tərkibinə hansı əsas qurğular daxildir?", "Arifmetik-məntiq qurğusu və idarəetmə qurğusu", ["Monitor və klaviatura", "RAM və ROM", "HDD və SSD", "Printer və skaner"], "CPU = ALU + idarəetmə qurğusu (+ registrlər)."),
    ("Prosessorun takt tezliyi hansı vahidlə ölçülür?", "Hers (GHz)", ["Bayt", "Vatt", "Piksel", "DPI"], "Takt tezliyi Hers (MHz, GHz) ilə ölçülür."),
    ("BIOS nədir?", "Kompüter işə düşərkən avadanlığı yoxlayan və yükləməni başladan əsas proqram", ["Antivirus proqramı", "Veb brauzer", "Mətn redaktoru", "Verilənlər bazası"], "BIOS/UEFI — ilk yüklənən sistem proqramı."),
    ("Sistem proqram təminatına hansı aiddir?", "Əməliyyat sistemi", ["Word", "Photoshop", "Excel", "Kompüter oyunu"], "Əməliyyat sistemi aparat resurslarını idarə edir."),
    ("Hansı əməliyyat sistemidir?", "Linux", ["Oracle", "Python", "Firefox", "Excel"], "Linux, Windows, macOS — əməliyyat sistemləridir."),
    ("Kompilyator nədir?", "Proqramı maşın koduna çevirən proqram", ["Virusları silən proqram", "Şəkil redaktoru", "Şəbəkə kabeli", "Yaddaş növü"], "Kompilyator mənbə kodunu tərcümə edir."),
    # ---- say sistemləri ----
    ("İkilik say sistemində 1010 ədədi onluq sistemdə neçəyə bərabərdir?", "10", ["8", "12", "5", "20"], "8 + 2 = 10."),
    ("Onluq 25 ədədinin ikilik sistemdə yazılışı hansıdır?", "11001", ["10101", "11010", "10011", "11100"], "25 = 16 + 8 + 1."),
    ("İkilik 1101 + 11 = ? (nəticə ikilik sistemdə)", "10000", ["1111", "10001", "11000", "1110"], "13 + 3 = 16 = 10000₂."),
    ("Onluq 255 ədədinin onaltılıq (HEX) yazılışı hansıdır?", "FF", ["EF", "FE", "100", "F0"], "255 = 15·16 + 15."),
    ("Onaltılıq A5 ədədi onluq sistemdə neçədir?", "165", ["155", "160", "175", "105"], "10·16 + 5 = 165."),
    ("Səkkizlik 17 ədədi onluq sistemdə neçədir?", "15", ["17", "14", "16", "7"], "1·8 + 7 = 15."),
    ("4 bitlə neçə müxtəlif kombinasiya yazmaq olar?", "16", ["8", "4", "32", "64"], "2⁴ = 16."),
    ("Genişlənmiş ASCII cədvəlində bir simvol neçə bayt yer tutur?", "1 bayt", ["2 bayt", "4 bayt", "16 bayt", "1 bit"], "Genişlənmiş ASCII 8 bitdir (1 bayt)."),
    # ---- fayl və OS ----
    (".docx uzantılı fayl hansı proqrama aiddir?", "Word", ["Excel", "PowerPoint", "Access", "Paint"], ".docx Microsoft Word formatıdır."),
    (".xlsx uzantılı fayl hansı proqrama aiddir?", "Excel", ["Word", "PowerPoint", "Access", "Paint"], ".xlsx elektron cədvəl formatıdır."),
    (".pptx uzantılı fayl hansı proqrama aiddir?", "PowerPoint", ["Word", "Excel", "Access", "Notepad"], ".pptx təqdimat formatıdır."),
    (".jpg formatı nədir?", "Şəkil (qrafik) faylı", ["Səs faylı", "Video faylı", "Mətn faylı", "Arxiv faylı"], "JPG/JPEG — rastr təsvir formatıdır."),
    (".zip uzantılı fayl nədir?", "Sıxılmış arxiv faylı", ["Şəkil faylı", "Video faylı", "Mətn redaktoru", "Proqramlaşdırma dili"], "ZIP faylları sıxılmış şəkildə saxlayır."),
    (".mp3 formatı nəyi bildirir?", "Səs (audio) faylı", ["Şəkil faylı", "Mətn faylı", "Verilənlər bazası", "Proqram faylı"], "MP3 audio formatıdır."),
    ("Windows-da fayl adında hansı simvoldan istifadə etmək olmaz?", "*", ["-", "_", "(", "#"], "\\ / : * ? \" < > | simvollarına icazə verilmir."),
    ("Ctrl + C qısayolu nə edir?", "Seçilmiş obyekti kopyalayır", ["Kəsir", "Yapışdırır", "Çap edir", "Yadda saxlayır"], "Ctrl+C = Copy, Ctrl+X = Cut, Ctrl+V = Paste."),
    ("Ctrl + Z qısayolu nə edir?", "Son əməliyyatı ləğv edir", ["Bütün mətni seçir", "Faylı açır", "Yadda saxlayır", "Çap edir"], "Ctrl+Z = Undo."),
    ("Ctrl + A qısayolu nə edir?", "Hamısını seçir", ["Faylı açır", "Yeni fayl yaradır", "Axtarış edir", "Faylı yadda saxlayır"], "Ctrl+A = Select All."),
    ("Alt + F4 qısayolu nə edir?", "Aktiv pəncərəni bağlayır", ["Faylı yadda saxlayır", "Yeni pəncərə açır", "Ekran şəkli çəkir", "Səbəti boşaldır"], "Alt+F4 aktiv proqramı bağlayır."),
    ("Windows-da silinmiş fayllar əvvəlcə hara düşür?", "Səbət (Recycle Bin)", ["Sənədlər", "Masaüstü", "Yükləmələr", "Control Panel"], "Səbət fayllara bərpa imkanı verir."),
    # ---- Word / Excel / PowerPoint ----
    ("Excel-də xanaların cəmini hesablayan funksiya hansıdır?", "SUM", ["COUNT", "AVERAGE", "MAX", "IF"], "SUM cəmləyir."),
    ("Excel-də formula hansı simvolla başlayır?", "=", ["#", "@", "$", "%"], "Hər formula bərabərlik işarəsi ilə başlayır."),
    ("=AVERAGE(2;4;9) formulunun nəticəsi neçədir?", "5", ["4", "6", "9", "15"], "(2 + 4 + 9) / 3 = 5."),
    ("=MAX(3;8;5)-MIN(3;8;5) formulunun nəticəsi neçədir?", "5", ["3", "8", "11", "0"], "8 − 3 = 5."),
    ("=2+3*4 formulunun nəticəsi neçədir?", "14", ["20", "24", "9", "12"], "Əvvəlcə vurma: 3·4 = 12; 12 + 2 = 14."),
    ("Excel-də A1:A5 diapazonunda neçə xana var?", "5", ["4", "6", "1", "10"], "A1, A2, A3, A4, A5."),
    ("COUNT funksiyası nəyi sayır?", "Ədəd olan xanaları", ["Bütün xanaları", "Mətn olan xanaları", "Boş xanaları", "Yalnız cüt ədədləri"], "COUNT yalnız ədədi dəyərləri sayır."),
    ("=IF(A1>10;\"Bəli\";\"Xeyr\") formulunda A1 = 7 olarsa nəticə nə olar?", "Xeyr", ["Bəli", "7", "10", "Səhv (xəta)"], "7 > 10 yalandır → ikinci nəticə."),
    ("Excel-də mütləq (absolute) xana ünvanı necə yazılır?", "$A$1", ["A1", "#A#1", "@A@1", "&A&1"], "$ işarəsi sütun və sətri kilidləyir."),
    ("=ROUND(3,14159;2) formulunun nəticəsi nədir?", "3,14", ["3,1", "3,142", "3", "3,15"], "2 onluq işarəyə yuvarlaqlaşdırılır."),
    ("A1:A5 xanalarında 1, 4, 3, 7, 5 ədədləri var. =COUNTIF(A1:A5;\">3\") nəticəsi neçədir?", "3", ["2", "4", "5", "1"], "3-dən böyük olanlar: 4, 7, 5."),
    ("Word-də mətni qalın (bold) etmək üçün qısayol hansıdır?", "Ctrl + B", ["Ctrl + I", "Ctrl + U", "Ctrl + K", "Ctrl + L"], "Ctrl+B = Bold; I — maili; U — altdan xətt."),
    ("Word-də sənədi yadda saxlamaq üçün qısayol hansıdır?", "Ctrl + S", ["Ctrl + P", "Ctrl + O", "Ctrl + N", "Ctrl + X"], "Ctrl+S = Save."),
    ("PowerPoint-də slaydlar arasında keçid effektləri hansı bölmədə tənzimlənir?", "Transitions (Keçidlər)", ["Animations", "Design", "Review", "View"], "Slayddan slayda keçid effektləri Transitions bölməsindədir."),
    # ---- internet və şəbəkə ----
    ("URL nədir?", "Veb resursun ünvanı", ["Kompüter virusu", "Şəbəkə kartı", "Proqramlaşdırma dili", "Elektron poçt növü"], "Uniform Resource Locator."),
    ("HTTP protokolu nə üçün istifadə olunur?", "Veb səhifələrin ötürülməsi üçün", ["Fayl sıxmaq üçün", "Şəkil redaktəsi üçün", "Verilənlər bazası yaratmaq üçün", "Səs yazmaq üçün"], "HyperText Transfer Protocol."),
    ("HTTPS-də \"S\" hərfi nəyi bildirir?", "Secure (təhlükəsiz)", ["Server", "Speed", "System", "Service"], "HTTPS şifrələnmiş əlaqədir."),
    ("IPv4 ünvanı neçə bitdən ibarətdir?", "32", ["16", "64", "128", "8"], "IPv4 = 32 bit, IPv6 = 128 bit."),
    ("DNS-in əsas vəzifəsi nədir?", "Domen adlarını IP ünvanlarına çevirmək", ["Virusları silmək", "Faylları sıxmaq", "Şəkilləri yükləmək", "E-poçtu şifrələmək"], "DNS = Domain Name System."),
    ("LAN nədir?", "Lokal şəbəkə", ["Qlobal şəbəkə", "Şəhər miqyaslı şəbəkə", "Kabel növü", "Proqramlaşdırma dili"], "Local Area Network."),
    ("WAN nədir?", "Geniş əhatəli (qlobal) şəbəkə", ["Lokal şəbəkə", "Simsiz klaviatura", "Antivirus proqramı", "Elektron cədvəl"], "Wide Area Network."),
    ("Elektron poçt ünvanında mütləq olan simvol hansıdır?", "@", ["#", "$", "%", "&"], "istifadəçi@domen formatı."),
    ("Hansı proqram veb brauzerdir?", "Firefox", ["Windows", "Excel", "Linux", "Oracle"], "Chrome, Firefox, Edge, Safari — brauzerlərdir."),
    ("Cookie (kuki) nədir?", "Veb saytın brauzerdə saxladığı kiçik məlumat faylı", ["Virus növü", "Şəbəkə kabeli", "Proqramlaşdırma dili", "Antivirus"], "Cookie istifadəçi haqqında məlumat saxlayır."),
    # ---- təhlükəsizlik ----
    ("Phishing (fişinq) nədir?", "Saxta sayt və mesajlarla məlumatları oğurlamaq cəhdi", ["Kompüterin təmizlənməsi", "Şəbəkə sürətinin artırılması", "Proqram yeniləməsi", "Fayl sıxma üsulu"], "Fişinq — aldatma yolu ilə şəxsi məlumatların əldə edilməsidir."),
    ("Güclü şifrənin əlaməti hansıdır?", "Uzun olması və hərf, rəqəm, simvol qarışığı", ["Doğum tarixi olması", "123456 olması", "Yalnız ad olması", "Bütün hesablarda eyni olması"], "Uzun və təkrarsız şifrə daha təhlükəsizdir."),
    ("Firewall (brandmauer) nə üçün istifadə olunur?", "Şəbəkə trafikini filtrləyərək icazəsiz girişdən qorumaq", ["Faylları sıxmaq", "Şəkil redaktəsi", "Elektron cədvəl hazırlamaq", "Səsi yazmaq"], "Firewall gələn-gedən trafiki nəzarətdə saxlayır."),
    ("Şifrələmə (encryption) nədir?", "Məlumatı icazəsiz şəxslərin oxuya bilməyəcəyi formaya çevirmək", ["Faylı silmək", "Faylı sıxmaq", "Şəkli böyütmək", "Proqramı yeniləmək"], "Yalnız açarı olan şəxs məlumatı aça bilər."),
    ("Ransomware nədir?", "Faylları şifrələyib fidyə tələb edən zərərli proqram", ["Sürətləndirici proqram", "Verilənlər bazası növü", "Pulsuz antivirus", "Veb dizayn aləti"], "Ransom = fidyə."),
    ("İki faktorlu autentifikasiya (2FA) nədir?", "Girişdə iki müxtəlif təsdiqləmə üsulunun tələb olunması", ["İki şifrənin eyni olması", "İki kompüterdən eyni vaxtda giriş", "Hesabın iki dəfə yaradılması", "İki antivirusun quraşdırılması"], "Məsələn: şifrə + SMS kodu."),
    # ---- verilənlər bazası ----
    ("SQL-də cədvəldən məlumat seçmək üçün hansı komanda istifadə olunur?", "SELECT", ["INSERT", "DELETE", "DROP", "ALTER"], "SELECT — sorğu komandasıdır."),
    ("Verilənlər bazası cədvəlində bir sətir necə adlanır?", "Qeyd (record)", ["Sahə", "Cədvəl", "Sorğu", "Hesabat"], "Sətir = qeyd, sütun = sahə."),
    ("Əsas açar (primary key) nə üçündür?", "Hər qeydi unikal təyin etmək üçün", ["Cədvəli silmək üçün", "Təkrarlanan dəyərlər üçün", "Yalnız mətn saxlamaq üçün", "Şəkil əlavə etmək üçün"], "Primary key təkrarlana və boş ola bilməz."),
    ("SELECT COUNT(*) FROM tələbələr; sorğusu nəyi qaytarır?", "Sətirlərin (qeydlərin) sayını", ["Sütunların sayını", "Ən böyük dəyəri", "Ədədlərin cəmini", "Orta qiyməti"], "COUNT(*) qeydlərin sayını verir."),
    ("Microsoft Access proqramı nə üçün istifadə olunur?", "Verilənlər bazasının idarə edilməsi üçün", ["Mətn yazmaq üçün", "Video montaj üçün", "Şəbəkə qurmaq üçün", "Antivirus üçün"], "Access — VBİS (DBMS) proqramıdır."),
    # ---- alqoritm və proqramlaşdırma ----
    ("Alqoritm nədir?", "Məsələnin həlli üçün addımların dəqiq ardıcıllığı", ["Kompüter növü", "Proqramlaşdırma dilinin adı", "Yaddaş qurğusu", "Şəbəkə protokolu"], "Alqoritm sonlu addımlar ardıcıllığıdır."),
    ("Blok-sxemdə qərar (şərt) bloku hansı fiqurla göstərilir?", "Romb", ["Düzbucaqlı", "Oval", "Paraleloqram", "Dairə"], "Romb — şərt; düzbucaqlı — əməliyyat; paraleloqram — giriş/çıxış."),
    ("Blok-sxemdə başlanğıc və son bloku hansı fiqurla göstərilir?", "Oval", ["Romb", "Düzbucaqlı", "Üçbucaq", "Paraleloqram"], "Başlanğıc/son — oval."),
    ("Python-da print(7 // 2) nəyi çap edəcək?", "3", ["3.5", "4", "2", "3.0"], "// tam bölmədir."),
    ("Python-da print(2 ** 3) nəyi çap edəcək?", "8", ["6", "5", "9", "23"], "** qüvvətə yüksəltmədir."),
    ("Python-da print(10 % 4) nəyi çap edəcək?", "2", ["2.5", "1", "4", "0"], "% qalığı verir: 10 = 4·2 + 2."),
    ("Python-da len(\"salam\") nəyi qaytarır?", "5", ["4", "6", "3", "salam"], "Sətrin uzunluğu 5 simvoldur."),
    ("x = 5; x += 3; print(x) nəyi çap edəcək?", "8", ["5", "3", "15", "53"], "x += 3 → x = x + 3."),
    ("Python-da range(1, 6) neçə ədəd yaradır?", "5", ["6", "4", "7", "1"], "1, 2, 3, 4, 5 (6 daxil deyil)."),
    ("Hansı dil işarələmə (markup) dilidir?", "HTML", ["Python", "Java", "C++", "Pascal"], "HTML veb səhifələrin strukturunu təsvir edir."),
    ("HTML-də ən böyük başlıq teqi hansıdır?", "<h1>", ["<h6>", "<head>", "<title>", "<p>"], "<h1> ən böyük, <h6> ən kiçik başlıqdır."),
    ("HTML-də hiperhavalə (link) yaratmaq üçün hansı teq istifadə olunur?", "<a>", ["<img>", "<p>", "<br>", "<li>"], "<a href=...> — link teqidir."),
    ("CSS nə üçün istifadə olunur?", "Veb səhifələrin xarici görünüşünü tənzimləmək üçün", ["Verilənlər bazası üçün", "Şəbəkə təhlükəsizliyi üçün", "Fayl sıxmaq üçün", "Səs yazmaq üçün"], "Cascading Style Sheets."),
    ("TRUE AND FALSE ifadəsinin nəticəsi nədir?", "FALSE", ["TRUE", "1", "Xəta", "Qeyri-müəyyən"], "AND yalnız hər iki tərəf doğru olduqda doğrudur."),
    ("NOT (TRUE OR FALSE) ifadəsinin nəticəsi nədir?", "FALSE", ["TRUE", "1", "Xəta", "Qeyri-müəyyən"], "TRUE OR FALSE = TRUE; NOT TRUE = FALSE."),
    ("1 XOR 1 nəticəsi nədir?", "0", ["1", "2", "10", "−1"], "XOR eyni girişlərdə 0 verir."),
    ("Yalnız hər iki girişdə 1 olduqda çıxışda 1 verən məntiqi element hansıdır?", "AND", ["OR", "XOR", "NOT", "NOR"], "AND — məntiqi vurmadır."),
    ("Yığın (stack) məlumat strukturu hansı prinsiplə işləyir?", "LIFO (axırıncı girən birinci çıxır)", ["FIFO", "Təsadüfi çıxış", "Prioritet üzrə", "Əlifba sırası ilə"], "Stack: LIFO."),
    ("Növbə (queue) məlumat strukturu hansı prinsiplə işləyir?", "FIFO (birinci girən birinci çıxır)", ["LIFO", "Təsadüfi çıxış", "Yalnız sonuncu element", "Əlifba sırası ilə"], "Queue: FIFO."),
    ("Rekursiya nədir?", "Funksiyanın özünü çağırması", ["Dövrün sonsuz olması", "Verilənlərin sıxılması", "Faylın silinməsi", "Şəbəkə protokolu"], "Rekursiv funksiya öz daxilində özünü çağırır."),
    ("Massiv (array) nədir?", "Eyni tipli elementlərin indekslə saxlandığı məlumat strukturu", ["Yalnız mətn saxlayan fayl", "Şəbəkə cihazı", "Əməliyyat sistemi", "Antivirus növü"], "Massiv elementlərinə indeks vasitəsilə müraciət edilir."),
    ("Hansı sıralama alqoritmidir?", "Bubble sort (qabarcıq üsulu)", ["Firewall", "Cookie", "Router", "Pixel"], "Bubble sort qonşu elementləri müqayisə edərək sıralayır."),
    # ---- multimedia, müasir texnologiyalar ----
    ("RGB rəng modeli hansı rənglərə əsaslanır?", "Qırmızı, yaşıl, mavi", ["Sarı, qara, ağ", "Qırmızı, sarı, mavi", "Bənövşəyi, narıncı, boz", "Yaşıl, sarı, qara"], "Red-Green-Blue — ekran rəng modelidir."),
    ("CMYK rəng modeli əsasən harada istifadə olunur?", "Çap işlərində", ["Şəbəkə qurmada", "Proqramlaşdırmada", "Fayl sıxmada", "Səs yazmada"], "CMYK çap üçündür, RGB ekran üçün."),
    ("Piksel nədir?", "Rastr təsvirin ən kiçik elementi", ["Səs vahidi", "Yaddaş növü", "Şəbəkə protokolu", "Proqramlaşdırma dili"], "Rastr şəkil piksellərdən ibarətdir."),
    ("Vektor qrafikasının əsas üstünlüyü nədir?", "Keyfiyyət itirmədən ölçüsünün dəyişdirilə bilməsi", ["Fotoşəkillər üçün ən yaxşı olması", "Faylın həmişə çox böyük olması", "Yalnız qara-ağ olması", "Piksellərdən ibarət olması"], "Vektor təsvirlər riyazi düsturlarla təsvir olunur."),
    ("Bulud hesablamaları (cloud computing) nədir?", "İnternet üzərindən uzaq serverlərin resurslarından istifadə", ["Yalnız lokal diskdə işləmək", "Hava proqnozu proqramı", "Kabel növü", "Printer növü"], "Google Drive, OneDrive — bulud xidmətləridir."),
    ("Süni intellekt (AI) nədir?", "Maşınların öyrənmə və qərar vermə kimi insana xas bacarıqları yerinə yetirməsi", ["Yalnız kompüter oyunları", "Şəbəkə kabelləri", "Yaddaş qurğusu", "Antivirus növü"], "AI — öyrənən və qərar verən sistemlərin ümumi adıdır."),
    ("IoT (Internet of Things) nə deməkdir?", "Əşyaların interneti", ["İnternet protokolu", "İnformasiya texnologiyaları", "Yaddaş növü", "Elektron poçt xidməti"], "Şəbəkəyə qoşulmuş cihazlar toplusu."),
    ("Blockchain nədir?", "Blok zənciri şəklində saxlanılan paylanmış verilənlər bazası", ["Şəkil formatı", "Yaddaş kartı", "Poçt protokolu", "Mətn redaktoru"], "Blockchain — kriptovalyutaların texnoloji əsasıdır."),
    ("PDF nədir?", "Portativ sənəd formatı", ["Verilənlər bazası", "Şəbəkə protokolu", "Proqramlaşdırma dili", "Əməliyyat sistemi"], "Portable Document Format."),
    ("Bit nədir?", "Məlumatın ən kiçik vahidi", ["8 bayt", "1 KB", "Proqram növü", "Şəbəkə cihazı"], "Bit — 0 və ya 1."),
]

MP_LOGIC_BANK = [
    # ---- ədədi və hərfi silsilələr ----
    ("2, 6, 12, 20, 30, ? — silsilənin növbəti həddi hansıdır?", "42", ["40", "44", "36", "38"], "Fərqlər 4, 6, 8, 10, 12 → 30 + 12 = 42."),
    ("1, 1, 2, 3, 5, 8, ? — növbəti hədd hansıdır?", "13", ["11", "12", "14", "15"], "Fibonaççi: hər hədd əvvəlki ikisinin cəmidir (5 + 8 = 13)."),
    ("3, 9, 27, 81, ? — növbəti hədd hansıdır?", "243", ["162", "207", "324", "216"], "Hər hədd 3 dəfə artır: 81 · 3 = 243."),
    ("2, 3, 5, 7, 11, ? — növbəti hədd hansıdır?", "13", ["12", "14", "15", "9"], "Sadə ədədlər ardıcıllığı."),
    ("1, 4, 9, 16, 25, ? — növbəti hədd hansıdır?", "36", ["30", "35", "42", "49"], "Natural ədədlərin kvadratları: 6² = 36."),
    ("A, C, E, G, ? — növbəti hərf hansıdır?", "I", ["H", "J", "K", "F"], "Hər dəfə bir hərf atlanır: G → H atlanır → I."),
    ("Z, X, V, T, ? — növbəti hərf hansıdır?", "R", ["S", "Q", "P", "U"], "Əlifba tərsinə, bir hərf atlanaraq gedir: T → S atlanır → R."),
    ("1, 2, 6, 24, 120, ? — növbəti hədd hansıdır?", "720", ["600", "840", "480", "360"], "Faktoriallar: 6! = 720."),
    ("4, 7, 12, 19, 28, ? — növbəti hədd hansıdır?", "39", ["37", "38", "40", "41"], "Fərqlər 3, 5, 7, 9, 11 → 28 + 11 = 39."),
    ("2, 5, 10, 17, 26, ? — növbəti hədd hansıdır?", "37", ["35", "36", "38", "39"], "n² + 1 qanunu: 6² + 1 = 37."),
    ("2 → 4 → 8;  3 → 9 → 27;  4 → ? → 64. Sual işarəsinin yerinə hansı ədəd gəlməlidir?", "16", ["12", "8", "32", "20"], "Hər sətirdə a, a², a³: 4, 16, 64."),
    # ---- faiz, nisbət, tənlik ----
    ("Bir malın qiyməti əvvəlcə 20% artırıldı, sonra 20% endirildi. Son qiymət ilkin qiymətin neçə faizidir?", "96%", ["100%", "104%", "98%", "92%"], "1,2 · 0,8 = 0,96."),
    ("Ədədin 40%-i 60-a bərabərdirsə, həmin ədəd neçədir?", "150", ["24", "100", "120", "200"], "60 : 0,4 = 150."),
    ("Bir ədəd 25% artırıldıqda 80 alınır. Həmin ədəd neçədir?", "64", ["60", "100", "56", "72"], "80 : 1,25 = 64."),
    ("50-nin 20%-nin 50%-i neçədir?", "5", ["2", "10", "25", "1"], "50 · 0,2 = 10; 10 · 0,5 = 5."),
    ("80 manatlıq geyim 25% endirimlə neçə manata satılır?", "60", ["55", "65", "20", "70"], "80 · 0,75 = 60."),
    ("20% duz olan 50 q məhlulda neçə qram duz var?", "10", ["5", "20", "25", "40"], "50 · 0,2 = 10."),
    ("1000 manat illik 5% sadə faizlə 2 ilə nə qədər gəlir gətirər?", "100", ["50", "105", "110", "150"], "1000 · 0,05 · 2 = 100."),
    ("İki ədədin nisbəti 3 : 5, cəmi isə 64-dür. Kiçik ədəd neçədir?", "24", ["16", "20", "32", "40"], "64 : 8 = 8; 3 · 8 = 24."),
    ("2x + 5 = 17 olarsa, x neçədir?", "6", ["5", "7", "11", "12"], "2x = 12, x = 6."),
    ("x² = 49 və x > 0 olarsa, 2x + 1 neçədir?", "15", ["14", "13", "99", "16"], "x = 7 → 2 · 7 + 1 = 15."),
    ("Bir ədədin 3 mislinin 5 artığı 20-dir. Ədəd neçədir?", "5", ["3", "4", "7", "15"], "3x + 5 = 20 → x = 5."),
    ("İki ardıcıl tək ədədin cəmi 24-dür. Kiçik ədəd neçədir?", "11", ["9", "10", "12", "13"], "11 + 13 = 24."),
    ("Ardıcıl üç natural ədədin cəmi 66-dır. Ən böyük ədəd hansıdır?", "23", ["21", "22", "24", "25"], "21 + 22 + 23 = 66."),
    ("Dəftər qələmdən 2 manat bahadır. 3 dəftər və 2 qələm 16 manatdır. Qələm neçə manatdır?", "2", ["1", "3", "4", "5"], "q: 3(q + 2) + 2q = 16 → 5q = 10 → q = 2."),
    ("Həyətdə toyuq və dovşanlar var: cəmi 10 baş, 28 ayaq. Neçə dovşan var?", "4", ["3", "5", "6", "7"], "4d + 2(10 − d) = 28 → 2d = 8 → d = 4."),
    # ---- hərəkət, iş, orta ----
    ("Avtomobil 3 saata 240 km yol gedir. Eyni sürətlə 5 saata neçə km gedər?", "400", ["360", "380", "420", "450"], "Sürət 80 km/s; 80 · 5 = 400."),
    ("Sürəti 60 km/saat olan qatar 90 dəqiqədə neçə km yol gedər?", "90", ["80", "100", "120", "60"], "90 dəq = 1,5 saat; 60 · 1,5 = 90."),
    ("İki qatar bir-birinə doğru 60 km/s və 40 km/s sürətlə hərəkət edir. Aralarında 300 km var. Neçə saatdan sonra görüşərlər?", "3", ["2", "4", "5", "6"], "Yaxınlaşma sürəti 100 km/s → 300 : 100 = 3."),
    ("Avtomobil A-dan B-yə 60 km/s, geri 40 km/s sürətlə gedir. Orta sürət nə qədərdir?", "48 km/s", ["50 km/s", "45 km/s", "52 km/s", "46 km/s"], "Orta sürət = 2·60·40 / (60 + 40) = 48."),
    ("Bir usta işi 12 günə, ikinci usta 6 günə görür. Birgə işləsələr neçə günə bitirərlər?", "4", ["3", "5", "6", "9"], "1/12 + 1/6 = 1/4 → 4 gün."),
    ("A borusu hovuzu 10 saata, B borusu 15 saata doldurur. Birlikdə neçə saata dolduracaqlar?", "6", ["5", "7", "8", "12"], "1/10 + 1/15 = 1/6."),
    ("6 fəhlə işi 10 günə görür. Eyni işi 12 fəhlə neçə günə görər?", "5", ["4", "6", "8", "20"], "Tərs mütənasiblik: 6 · 10 : 12 = 5."),
    ("5 ədədin ədədi ortası 12-dir. Ədədlərin cəmi neçədir?", "60", ["17", "48", "72", "55"], "5 · 12 = 60."),
    ("Üç ədədin ədədi ortası 20-dir. İkisi 15 və 25-dirsə, üçüncü ədəd neçədir?", "20", ["10", "15", "25", "30"], "Cəm 60; 60 − 40 = 20."),
    ("Atanın yaşı oğlunun yaşından 4 dəfə çoxdur. 5 il sonra yaşlarının cəmi 60 olacaq. Oğul indi neçə yaşdadır?", "10", ["8", "12", "9", "15"], "5s + 10 = 60 → s = 10."),
    # ---- çoxluqlar, kombinatorika, ehtimal ----
    ("30 tələbənin 18-i ingilis, 15-i alman dilini öyrənir; hər tələbə ən azı bir dil öyrənir. Hər iki dili neçə nəfər öyrənir?", "3", ["2", "5", "7", "10"], "18 + 15 − 30 = 3."),
    ("5 nəfər sıraya neçə müxtəlif üsulla düzülə bilər?", "120", ["24", "60", "25", "720"], "5! = 120."),
    ("4 fərqli kitabdan 2-ni seçmək neçə üsulla mümkündür?", "6", ["4", "8", "12", "16"], "C(4,2) = 6."),
    ("Qutuda 3 qırmızı, 5 mavi kürə var. Təsadüfən çıxarılan kürənin qırmızı olma ehtimalı nədir?", "3/8", ["3/5", "5/8", "1/3", "1/2"], "Əlverişli hal 3, ümumi hal 8."),
    ("Zər bir dəfə atılır. Cüt ədəd düşmə ehtimalı nədir?", "1/2", ["1/3", "1/6", "2/3", "1/4"], "Cüt üzlər 2, 4, 6 → 3/6 = 1/2."),
    # ---- həndəsə və ədədlər ----
    ("Kvadratın perimetri 36 sm-dir. Sahəsi neçə sm²-dir?", "81", ["36", "72", "144", "64"], "Tərəf 9 → sahə 81."),
    ("Düzbucaqlının uzunluğu 8 sm, eni 5 sm-dir. Perimetri neçə sm-dir?", "26", ["13", "40", "30", "52"], "2 · (8 + 5) = 26."),
    ("Üçbucağın iki bucağı 50° və 60°-dir. Üçüncü bucaq neçə dərəcədir?", "70", ["60", "80", "90", "100"], "180 − 110 = 70."),
    ("Kvadratın tərəfi 2 dəfə artırılarsa, sahəsi neçə dəfə artar?", "4 dəfə", ["2 dəfə", "3 dəfə", "6 dəfə", "8 dəfə"], "Sahə tərəfin kvadratı ilə mütənasibdir: 2² = 4."),
    ("12 və 18 ədədlərinin ƏKOB-u (ən kiçik ortaq bölünən) neçədir?", "36", ["6", "24", "72", "54"], "ƏKOB(12, 18) = 36."),
    ("24 və 36 ədədlərinin ƏBOB-u (ən böyük ortaq bölən) neçədir?", "12", ["6", "8", "24", "72"], "ƏBOB(24, 36) = 12."),
    ("Hansı ədəd həm 3-ə, həm də 4-ə qalıqsız bölünür?", "36", ["9", "14", "22", "32"], "36 = 3 · 12 = 4 · 9."),
    ("1 + 2 + 3 + … + 20 cəmi neçədir?", "210", ["200", "190", "220", "420"], "n(n + 1)/2 = 20 · 21 / 2 = 210."),
    ("Hansı ədəd 5-ə bölünəndə qalıq 3, 4-ə bölünəndə qalıq 1 verir?", "13", ["8", "18", "23", "28"], "13 = 5·2 + 3 = 4·3 + 1."),
    ("Latın əlifbasında A = 1, B = 2, C = 3 və s. olarsa, DAY sözündəki hərflərin rəqəm cəmi neçədir?", "30", ["28", "29", "31", "32"], "D = 4, A = 1, Y = 25 → 30."),
    # ---- verbal və deduktiv məntiq ----
    ("Bütün A-lar B-dir. Heç bir B C deyil. Deməli:", "Heç bir A C deyil", ["Bəzi A-lar C-dir", "Bütün A-lar C-dir", "Bütün C-lər A-dır", "Bəzi C-lər A-dır"], "A çoxluğu B-nin içindədir, B isə C ilə kəsişmir."),
    ("Bütün riyaziyyatçılar məntiqlidir. Kamran riyaziyyatçıdır. Nəticə hansıdır?", "Kamran məntiqlidir", ["Kamran məntiqli deyil", "Bütün məntiqlilər riyaziyyatçıdır", "Kamran müəllimdir", "Heç bir nəticə çıxmır"], "Sadə kateqorik silloqizm."),
    ("Aynur Səbinədən hündürdür, Səbinə Leyladan hündürdür. Ən alçaq boylu kimdir?", "Leyla", ["Aynur", "Səbinə", "Aynur və Leyla eynidir", "Müəyyən etmək olmur"], "Aynur > Səbinə > Leyla."),
    ("Yarışda Murad Nərgizdən, Nərgiz Elnurdan, Elnur Səbinədən, Səbinə isə Kamrandan əvvəl finişə çatıb. Ortada (3-cü) kim gəlib?", "Elnur", ["Murad", "Nərgiz", "Səbinə", "Kamran"], "Sıra: Murad, Nərgiz, Elnur, Səbinə, Kamran."),
    ("Ayxan deyir: \"Mən yalançıyam.\" Bu ifadə haqqında nə demək olar?", "Ziddiyyət (paradoks) yaradır", ["Həmişə doğrudur", "Həmişə yalandır", "Ayxan yalnız doğru danışır", "Sadəcə şəxsi rəydir"], "Doğru olsa yalan olur, yalan olsa doğru olur."),
    ("Rəşidin atasının yeganə qardaşının oğlu Rəşidə kim olur?", "Əmisi oğlu", ["Qardaşı", "Dayısı oğlu", "Əmisi", "Bibisi oğlu"], "Ata qardaşı = əmi; onun oğlu = əmioğlu."),
    ("Aynurun anası Səbinənin qızıdır. Səbinə Aynura kim olur?", "Nənəsi", ["Anası", "Bibisi", "Xalası", "Qızı"], "Ananın anası = nənə."),
    ("Vüqar şimala 5 km, sonra şərqə 4 km, sonra cənuba 5 km gedir. Başlanğıc nöqtədən neçə km uzaqdadır?", "4 km", ["5 km", "9 km", "14 km", "3 km"], "Şimal-cənub hərəkətləri bir-birini ləğv edir, qalır şərqə 4 km."),
    ("Saat 3:00-da əqrəblər arasındakı bucaq neçə dərəcədir?", "90°", ["60°", "120°", "180°", "45°"], "Hər saat bölgüsü 30°; 3 · 30 = 90°."),
    ("Bu gün çərşənbədir. 10 gün sonra həftənin hansı günü olacaq?", "Şənbə", ["Cümə", "Bazar", "Cümə axşamı", "Bazar ertəsi"], "10 = 7 + 3; çərşənbədən 3 gün sonra şənbədir."),
    ("Hansı söz digərlərindən fərqlənir? Alma, armud, badımcan, heyva, gilas", "Badımcan", ["Alma", "Armud", "Heyva", "Gilas"], "Badımcan tərəvəzdir, qalanları meyvədir."),
    ("Həkim : xəstəxana = müəllim : ?", "məktəb", ["kitab", "şagird", "sinif", "dərs"], "İşçi və iş yeri əlaqəsi."),
    ("Sürücü : avtomobil = pilot : ?", "təyyarə", ["hava limanı", "səma", "uçuş", "bilet"], "İdarə edən və idarə olunan nəqliyyat vasitəsi."),
    ("İsti : soyuq = geniş : ?", "dar", ["uzun", "böyük", "yüksək", "dərin"], "Antonim əlaqəsi."),
    ("Əgər KİTAB sözü 12345 kimi kodlanırsa, TAKİB sözü necə kodlanar?", "34125", ["34152", "31425", "43125", "34215"], "K=1, İ=2, T=3, A=4, B=5 → T A K İ B = 3 4 1 2 5."),
    ("Üç qutu var: \"Alma\", \"Armud\", \"Alma+Armud\". Bütün etiketlər yanlışdır. \"Alma+Armud\" qutusundan bir alma çıxarılıb. Bu qutuda nə var?", "Yalnız alma", ["Yalnız armud", "Alma və armud qarışıq", "Boşdur", "Müəyyən etmək olmur"], "Etiket yanlış olduğu üçün qarışıq ola bilməz; alma çıxdığına görə yalnız almadır."),
]

# ------------------------------------------------------------------
# Dinamik (təkrarsız) məntiq/riyazi tapşırıq generatorları
# Hər biri (sual, düzgün, [4 yanlış], izah) qaytarır.
# ------------------------------------------------------------------
def _mp_uniq_wrongs(rnd, correct, deltas, minimum=0):
    wrongs = []
    pool = list(deltas)
    rnd.shuffle(pool)
    for d in pool:
        cand = correct + d
        if cand != correct and cand >= minimum and cand not in wrongs:
            wrongs.append(cand)
        if len(wrongs) == 4:
            break
    k = 1
    while len(wrongs) < 4:
        cand = correct + 10 + k
        if cand not in wrongs:
            wrongs.append(cand)
        k += 1
    return wrongs

def _mp_fmt_num(x):
    return str(int(x)) if float(x).is_integer() else str(x).replace(".", ",")

def _mp_pack(rnd, q, correct, deltas, expl, minimum=0, suffix=""):
    w = _mp_uniq_wrongs(rnd, correct, deltas, minimum)
    return (q, _mp_fmt_num(correct) + suffix, [_mp_fmt_num(x) + suffix for x in w], expl)

def _mp_gen_arith_series(rnd):
    a, d = rnd.randint(2, 15), rnd.randint(3, 9)
    seq = [a + d * i for i in range(5)]
    nxt = a + d * 5
    return _mp_pack(rnd, f"{', '.join(map(str, seq))}, ? — növbəti hədd hansıdır?", nxt,
                 [-d, d, -2, 2, -1, 1, 3, -3, 2 * d], f"Fərq sabitdir: d = {d}. {seq[-1]} + {d} = {nxt}.")

def _mp_gen_geo_series(rnd):
    a, r = rnd.randint(1, 5), rnd.randint(2, 4)
    seq = [a * r ** i for i in range(4)]
    nxt = a * r ** 4
    return _mp_pack(rnd, f"{', '.join(map(str, seq))}, ? — növbəti hədd hansıdır?", nxt,
                 [-r, r, -a, a, nxt // 4, -nxt // 5 or -1, 2, -2], f"Hər hədd {r} dəfə artır: {seq[-1]} · {r} = {nxt}.")

def _mp_gen_quad_series(rnd):
    a, d0, dd = rnd.randint(1, 9), rnd.randint(2, 5), rnd.randint(1, 3)
    seq, cur, d = [a], a, d0
    for _ in range(4):
        cur += d; seq.append(cur); d += dd
    nxt = cur + d
    diffs = [seq[i + 1] - seq[i] for i in range(4)] + [d]
    return _mp_pack(rnd, f"{', '.join(map(str, seq))}, ? — növbəti hədd hansıdır?", nxt,
                 [-dd, dd, -1, 1, 2, -2, 3, -3], f"Fərqlər: {', '.join(map(str, diffs[:-1]))} → növbəti fərq {d}; {cur} + {d} = {nxt}.")

def _mp_gen_percent_of(rnd):
    p = rnd.choice([5, 10, 15, 20, 25, 30, 40, 60, 75])
    base = rnd.choice([b for b in range(40, 400, 20) if (b * p) % 100 == 0])
    ans = base * p // 100
    return _mp_pack(rnd, f"{base} ədədinin {p}%-i neçədir?", ans, [-10, 10, -5, 5, p, -p, 20, -20], f"{base} · {p}/100 = {ans}.", minimum=1)

def _mp_gen_percent_reverse(rnd):
    p = rnd.choice([20, 25, 40, 50, 60, 75])
    x = rnd.choice([n for n in range(20, 400, 5) if (n * p) % 100 == 0])
    part = x * p // 100
    return _mp_pack(rnd, f"Ədədin {p}%-i {part}-ə bərabərdirsə, həmin ədəd neçədir?", x, [-20, 20, -10, 10, part, 40, -40], f"{part} : {_mp_fmt_num(p / 100)} = {x}.", minimum=1)

def _mp_gen_successive_percent(rnd):
    up, down = rnd.choice([10, 20, 25, 50]), rnd.choice([10, 20, 25, 50])
    val = round(100 * (1 + up / 100) * (1 - down / 100), 2)
    correct = val
    wrongs = set()
    for c in [100, 100 + up - down, 100 - (down - up), 100 + up, 100 - down, val + 2, val - 2, val + 5, val - 5]:
        c = round(c, 2)
        if c != correct and c > 0:
            wrongs.add(c)
    wrongs = list(wrongs)[:4]
    k = 1
    while len(wrongs) < 4:
        wrongs.append(round(correct + 7 * k, 2)); k += 1
    return (f"Bir malın qiyməti əvvəlcə {up}% artırıldı, sonra {down}% endirildi. Son qiymət ilkin qiymətin neçə faizidir?",
            _mp_fmt_num(correct) + "%", [_mp_fmt_num(w) + "%" for w in wrongs],
            f"(1 + {_mp_fmt_num(up / 100)}) · (1 − {_mp_fmt_num(down / 100)}) = {_mp_fmt_num(round(correct / 100, 4))}.")

def _mp_gen_speed(rnd):
    v, t = rnd.choice([40, 45, 50, 60, 72, 80, 90]), rnd.randint(2, 6)
    s = v * t
    return _mp_pack(rnd, f"Avtomobil {v} km/saat sürətlə {t} saat hərəkət edir. Neçə km yol gedər?", s, [-v, v, -10, 10, -2 * t, t * 10, 20], f"S = v · t = {v} · {t} = {s}.", minimum=1)

def _mp_gen_meeting(rnd):
    v1, v2, t = rnd.choice([40, 50, 60, 70]), rnd.choice([30, 40, 50, 80]), rnd.randint(2, 5)
    dist = (v1 + v2) * t
    return _mp_pack(rnd, f"İki nəqliyyat vasitəsi bir-birinə doğru {v1} km/s və {v2} km/s sürətlə hərəkət edir. Aralarındakı məsafə {dist} km-dir. Neçə saatdan sonra görüşərlər?",
                 t, [-1, 1, 2, -2, 3, 4, 5], f"Yaxınlaşma sürəti {v1 + v2} km/s → {dist} : {v1 + v2} = {t}.", minimum=1)

def _mp_gen_work_together(rnd):
    a, b = rnd.choice([(6, 3), (12, 6), (10, 15), (12, 4), (20, 30), (6, 12), (8, 24), (15, 30), (30, 60)])
    from fractions import Fraction
    total = 1 / (Fraction(1, a) + Fraction(1, b))
    if total.denominator != 1:
        a, b, total = 12, 6, Fraction(4)
    t = int(total)
    return _mp_pack(rnd, f"Birinci usta işi {a} günə, ikinci usta {b} günə görür. Birgə işləsələr, iş neçə günə bitər?", t, [-1, 1, 2, -2, 3, a, b], f"1/{a} + 1/{b} = 1/{t} → {t} gün.", minimum=1)

def _mp_gen_average_missing(rnd):
    n = rnd.choice([3, 4, 5])
    avg = rnd.randint(10, 30)
    nums = [avg + rnd.randint(-6, 6) for _ in range(n - 1)]
    miss = avg * n - sum(nums)
    if miss <= 0:
        nums = [avg] * (n - 1); miss = avg
    return _mp_pack(rnd, f"{n} ədədin ədədi ortası {avg}-dir. Onlardan {n-1}-i {', '.join(map(str, nums))}-dir. Sonuncu ədəd neçədir?", miss, [-2, 2, -5, 5, -1, 1, 10], f"Cəm = {n} · {avg} = {avg*n}; {avg*n} − {sum(nums)} = {miss}.", minimum=1)

def _mp_gen_ratio(rnd):
    a, b, k = rnd.choice([(2, 3), (3, 4), (3, 5), (4, 5), (2, 5), (1, 4)]), None, None
    a, b = a
    k = rnd.randint(3, 12)
    total = (a + b) * k
    ans = min(a, b) * k
    return _mp_pack(rnd, f"İki ədədin nisbəti {a} : {b}, cəmi isə {total}-dir. Kiçik ədəd neçədir?", ans, [-k, k, -2, 2, b * k, -3, 3], f"{total} : {a + b} = {k}; kiçik ədəd {min(a,b)} · {k} = {ans}.", minimum=1)

def _mp_gen_age(rnd):
    s, m = rnd.randint(6, 16), rnd.randint(2, 4)
    y = rnd.randint(2, 9)
    total = (m + 1) * s + 2 * y
    return _mp_pack(rnd, f"Atanın yaşı oğlunun yaşından {m} dəfə çoxdur. {y} il sonra yaşlarının cəmi {total} olacaq. Oğul indi neçə yaşdadır?", s,
                 [-1, 1, 2, -2, 3, -3, 5], f"Oğul s, ata {m}s yaşındadır: {m + 1}s + 2 · {y} = {total} → {m + 1}s = {total - 2 * y} → s = {s}.", minimum=1)

def _mp_gen_rectangle(rnd):
    a, b = rnd.randint(4, 15), rnd.randint(2, 9)
    if rnd.random() < 0.5:
        return _mp_pack(rnd, f"Düzbucaqlının uzunluğu {a} sm, eni {b} sm-dir. Sahəsi neçə sm²-dir?", a * b, [-a, a, -b, b, 2 * (a + b), -2, 2], f"S = a · b = {a} · {b} = {a*b}.", minimum=1)
    return _mp_pack(rnd, f"Düzbucaqlının uzunluğu {a} sm, eni {b} sm-dir. Perimetri neçə sm-dir?", 2 * (a + b), [-a, a, -b, b, a * b, -2, 2], f"P = 2(a + b) = 2 · ({a} + {b}) = {2*(a+b)}.", minimum=1)

def _mp_gen_equation(rnd):
    x, a, b = rnd.randint(2, 15), rnd.randint(2, 9), rnd.randint(1, 20)
    c = a * x + b
    return _mp_pack(rnd, f"{a}x + {b} = {c} olarsa, x neçədir?", x, [-1, 1, 2, -2, 3, -3, a], f"{a}x = {c - b} → x = {x}.", minimum=0)

def _mp_gen_combinations(rnd):
    from math import comb, factorial
    if rnd.random() < 0.5:
        n = rnd.randint(4, 8)
        return _mp_pack(rnd, f"{n} fərqli kitabdan 2-ni seçmək neçə üsulla mümkündür?", comb(n, 2), [-n, n, -2, 2, 1, -1, n * 2], f"C({n},2) = {comb(n,2)}.", minimum=1)
    n = rnd.randint(3, 6)
    return _mp_pack(rnd, f"{n} nəfər sıraya neçə müxtəlif üsulla düzülə bilər?", factorial(n), [-n, n, -2, 2, n * n, 10, -10], f"{n}! = {factorial(n)}.", minimum=1)

def _mp_gen_sets(rnd):
    both = rnd.randint(2, 9)
    a, b = both + rnd.randint(5, 15), both + rnd.randint(4, 14)
    total = a + b - both
    return _mp_pack(rnd, f"{total} tələbənin {a}-i ingilis, {b}-i alman dilini öyrənir; hər tələbə ən azı bir dil öyrənir. Hər iki dili neçə nəfər öyrənir?", both, [-1, 1, 2, -2, 3, 4], f"{a} + {b} − {total} = {both}.", minimum=0)

def _mp_gen_consecutive(rnd):
    n = rnd.randint(3, 6)
    start = rnd.randint(4, 30)
    total = sum(range(start, start + n))
    return _mp_pack(rnd, f"Ardıcıl {n} natural ədədin cəmi {total}-dir. Ən böyük ədəd hansıdır?", start + n - 1, [-1, 1, 2, -2, 3, -3, n], f"Ədədlər {start}, …, {start + n - 1}; cəmi {total}.", minimum=1)

def _mp_gen_discount(rnd):
    p = rnd.choice([10, 20, 25, 30, 40, 50])
    price = rnd.choice([b for b in range(40, 400, 20) if (b * p) % 100 == 0])
    ans = price - price * p // 100
    return _mp_pack(rnd, f"{price} manatlıq məhsul {p}% endirimlə neçə manata satılır?", ans, [-10, 10, -5, 5, price * p // 100, 20, -20], f"{price} · (1 − {_mp_fmt_num(p / 100)}) = {ans}.", minimum=1)

MP_LOGIC_GENERATORS = [
    _mp_gen_arith_series, _mp_gen_geo_series, _mp_gen_quad_series, _mp_gen_percent_of, _mp_gen_percent_reverse,
    _mp_gen_successive_percent, _mp_gen_speed, _mp_gen_meeting, _mp_gen_work_together, _mp_gen_average_missing,
    _mp_gen_ratio, _mp_gen_age, _mp_gen_rectangle, _mp_gen_equation, _mp_gen_combinations, _mp_gen_sets,
    _mp_gen_consecutive, _mp_gen_discount,
]


# ============================================================
# --- MAGİSTR HAZIRLIĞI (yalnız 4-cü kurs üçün) ---
# Magistraturaya qəbul imtahanının (DİM) strukturuna uyğun sınaq bölməsi:
# Məntiqi təfəkkür (50) · İnformatika (25) · Xarici dil / İngilis dili (20)
# Kurslara görə dərs vaxtı məhdudiyyəti CLASS_TIME_RULES ilə idarə olunur.
# ============================================================
import html as html_lib
import json

MASTERS_PREP_COURSES = (4,)      # Magistr hazırlığı bölməsi hansı kurslarda göstərilsin
MP_EXAM_MINUTES = 180            # rəsmi imtahan: test hissəsi üçün 3 saat
MP_EXAM_QUESTIONS = 95           # 50 + 25 + 20
MP_MIXED_WEIGHTS = {"english": 20, "info": 25, "logic": 50}   # rəsmi imtahandakı ardıcıllıq və say
MP_SIZES = {"english": (10, 20, 30), "logic": (10, 20, 30), "info": (10, 20, 30), "mixed": (19, 38, 95)}

MP_TXT = {
    "AZE": {
        "title": "🎓 Magistr Hazırlığı",
        "sub": "Magistraturaya qəbul imtahanına hazırlaş: İngilis dili · Məntiq · İnformatika 📚",
        "blocked_title": "🚫 Dərs Vaxtıdır",
        "blocked_bachelor": "Hörmətli tələbə, siz {kurs}-cü kurs tələbəsi olduğunuz üçün <b>{start}–{end}</b> saatları arası dərs vaxtınızdır. Bu müddətdə hazırlıq testlərini həll etmək olmaz — dərsinizə diqqət yetirin! 📚",
        "blocked_footer": "⏰ Dərsdən sonra bura qayıdıb hazırlığı davam etdirə bilərsiniz!",
        "exam_note": "ℹ️ <b>İmtahan formatı (DİM):</b> Məntiqi təfəkkür — 50, İnformatika — 25, Xarici dil — 20 test tapşırığı (+ esse); test hissəsi üçün 3 saat. Hər düzgün cavab 1 bal, səhv cavab balı azaltmır. Buradakı suallar imtahanın rəsmi strukturuna və son illərdə tez-tez rast gəlinən mövzu/tapşırıq tiplərinə uyğun hazırlanmış <b>təlim suallarıdır</b> (rəsmi DİM sualları deyil).",
        "choose_subject": "👇 Fənni seç:",
        "subj_english": ("🇬🇧 İngilis dili", "Qrammatika, lüğət, oxu-anlama"),
        "subj_logic": ("🧠 Məntiqi təfəkkür", "Silsilələr, məsələlər, verbal məntiq"),
        "subj_info": ("💻 İnformatika", "Aparat, Excel, şəbəkə, alqoritm, SQL"),
        "subj_mixed": ("📝 Ümumi sınaq", "3 fənn — rəsmi imtahan nisbətində"),
        "select_btn": "▶️ Seç",
        "choose_size": "⏳ Sual sayı və vaxt limiti:",
        "pace_note": "Vaxt limiti rəsmi imtahan tempinə uyğundur (3 saat / 95 sual ≈ 1 dəq 54 san).",
        "size_btn": "{n} sual • {m} dəq",
        "class_left": "⏰ Dərsinizə <b>{m} dəq</b> qalıb — dərs vaxtına keçən testlər deaktiv edilib.",
        "back_subjects": "⬅️ Fənn seçiminə qayıt",
        "question_no": "Sual {cur} / {total}",
        "subject_label": "Fənn",
        "correct_short": "Düzgün",
        "answer_btn": "✅ Cavabla",
        "next_btn": "➡️ Növbəti sual",
        "see_result_btn": "📊 Nəticəyə bax",
        "finish_btn": "🏁 Testi bitir",
        "select_warn": "⚠️ Zəhmət olmasa cavab variantını seçin.",
        "correct_txt": "✅ Düzgün cavab! (+1 bal)",
        "wrong_txt": "❌ Səhv. Düzgün cavab: <b>{correct}</b>",
        "explain_label": "💡 İzah:",
        "time_left": "⏱️ Qalan vaxt",
        "time_up": "⌛ Vaxt bitdi!",
        "result_title": "📊 Test Nəticəsi",
        "score_line": "{c} / {n} düzgün cavab",
        "stats_line": "Düzgün: {c} &nbsp;|&nbsp; Səhv: {w} &nbsp;|&nbsp; Cavablanmayan: {s} &nbsp;|&nbsp; Sərf olunan vaxt: {t}",
        "est_score": "Rəsmi imtahan miqyası ilə təxmini bal: ~{s} / 100",
        "by_subject": "📌 Fənlər üzrə nəticə",
        "weak_hint": "🎯 Ən çox diqqət tələb edən fənn: <b>{name}</b>. Növbəti testi bu fəndən seçin.",
        "review_title": "❌ Səhv və cavablanmamış suallar ({k})",
        "your_answer": "Sizin cavabınız",
        "no_answer": "cavablanmayıb",
        "right_answer": "Düzgün cavab",
        "no_review": "🎉 Bütün suallara düzgün cavab verdiniz!",
        "new_test_btn": "🔄 Yeni test",
        "tier_top": "🌟 Əla nəticə! Bu səviyyə magistratura imtahanında yüksək bal üçün yaxşı zəmindir. Fərqli suallarla təkrar edərək səviyyəni qoruyun.",
        "tier_good": "👍 Yaxşı hazırlıq. Səhv etdiyiniz mövzuların izahlarını oxuyub yeni test həll edin.",
        "tier_mid": "📘 Orta nəticə. Səhv sualların izahlarını diqqətlə oxuyun, zəif mövzular üzrə təkrarı artırın.",
        "tier_low": "📚 Hazırlığa daha çox vaxt ayırmaq lazımdır. Tək fənn üzrə qısa testlərlə başlayın və izahları öyrənin.",
        "names": {"english": "İngilis dili", "logic": "Məntiqi təfəkkür", "info": "İnformatika"},
    },
    "EN": {
        "title": "🎓 Master's Exam Prep",
        "sub": "Prepare for the Master's entrance exam: English · Logic · Informatics 📚",
        "blocked_title": "🚫 It's Class Time",
        "blocked_bachelor": "Dear student, since you are a {kurs}th-year student, <b>{start}–{end}</b> is your class time. Practice tests are not available during this period — please focus on your lesson! 📚",
        "blocked_footer": "⏰ Come back after class to continue your preparation!",
        "exam_note": "ℹ️ <b>Exam format (SEC):</b> Logical reasoning — 50, Informatics — 25, Foreign language — 20 test items (+ essay); 3 hours for the test part. Each correct answer is worth 1 point and wrong answers do not reduce the score. The questions here are <b>practice items</b> built around the official structure and the task types and topics that appear frequently in recent years (they are not official exam questions). Note: questions are in Azerbaijani, English questions are in English.",
        "choose_subject": "👇 Choose a subject:",
        "subj_english": ("🇬🇧 English", "Grammar, vocabulary, reading"),
        "subj_logic": ("🧠 Logical Reasoning", "Sequences, word problems, verbal logic"),
        "subj_info": ("💻 Informatics", "Hardware, Excel, networks, algorithms, SQL"),
        "subj_mixed": ("📝 Full Mock Exam", "All 3 subjects in official proportion"),
        "select_btn": "▶️ Select",
        "choose_size": "⏳ Number of questions and time limit:",
        "pace_note": "The time limit follows the official exam pace (3 hours / 95 questions ≈ 1 min 54 sec).",
        "size_btn": "{n} questions • {m} min",
        "class_left": "⏰ Your class starts in <b>{m} min</b> — tests that would run into class time are disabled.",
        "back_subjects": "⬅️ Back to subjects",
        "question_no": "Question {cur} / {total}",
        "subject_label": "Subject",
        "correct_short": "Correct",
        "answer_btn": "✅ Answer",
        "next_btn": "➡️ Next question",
        "see_result_btn": "📊 See result",
        "finish_btn": "🏁 Finish test",
        "select_warn": "⚠️ Please select an answer.",
        "correct_txt": "✅ Correct! (+1 point)",
        "wrong_txt": "❌ Wrong. Correct answer: <b>{correct}</b>",
        "explain_label": "💡 Explanation:",
        "time_left": "⏱️ Time left",
        "time_up": "⌛ Time's up!",
        "result_title": "📊 Test Result",
        "score_line": "{c} / {n} correct answers",
        "stats_line": "Correct: {c} &nbsp;|&nbsp; Wrong: {w} &nbsp;|&nbsp; Unanswered: {s} &nbsp;|&nbsp; Time used: {t}",
        "est_score": "Estimated score on the official 100-point scale: ~{s} / 100",
        "by_subject": "📌 Results by subject",
        "weak_hint": "🎯 The subject that needs most attention: <b>{name}</b>. Choose it for your next test.",
        "review_title": "❌ Wrong and unanswered questions ({k})",
        "your_answer": "Your answer",
        "no_answer": "not answered",
        "right_answer": "Correct answer",
        "no_review": "🎉 You answered every question correctly!",
        "new_test_btn": "🔄 New test",
        "tier_top": "🌟 Excellent! This level is a solid base for a high score in the Master's exam. Keep it up with fresh questions.",
        "tier_good": "👍 Good preparation. Read the explanations for your mistakes and take another test.",
        "tier_mid": "📘 Average result. Read the explanations carefully and revise the weaker topics.",
        "tier_low": "📚 More preparation is needed. Start with short single-subject tests and study the explanations.",
        "names": {"english": "English", "logic": "Logical Reasoning", "info": "Informatics"},
    },
    "RU": {
        "title": "🎓 Подготовка к магистратуре",
        "sub": "Готовься к вступительному экзамену в магистратуру: английский · логика · информатика 📚",
        "blocked_title": "🚫 Время занятий",
        "blocked_bachelor": "Уважаемый студент, так как вы студент {kurs}-го курса, с <b>{start}</b> до <b>{end}</b> у вас занятия. В это время решать тренировочные тесты нельзя — сосредоточьтесь на занятии! 📚",
        "blocked_footer": "⏰ Возвращайтесь после занятий и продолжайте подготовку!",
        "exam_note": "ℹ️ <b>Формат экзамена (ГЭЦ):</b> логическое мышление — 50, информатика — 25, иностранный язык — 20 тестовых заданий (+ эссе); на тестовую часть отводится 3 часа. Каждый верный ответ — 1 балл, неверные ответы баллы не снижают. Здесь представлены <b>тренировочные задания</b>, составленные по официальной структуре и по типам заданий и темам, часто встречающимся в последние годы (это не официальные вопросы экзамена). Вопросы по логике и информатике даны на азербайджанском, по английскому — на английском.",
        "choose_subject": "👇 Выбери предмет:",
        "subj_english": ("🇬🇧 Английский язык", "Грамматика, лексика, чтение"),
        "subj_logic": ("🧠 Логическое мышление", "Последовательности, задачи, вербальная логика"),
        "subj_info": ("💻 Информатика", "Железо, Excel, сети, алгоритмы, SQL"),
        "subj_mixed": ("📝 Полный пробный экзамен", "3 предмета в пропорции официального экзамена"),
        "select_btn": "▶️ Выбрать",
        "choose_size": "⏳ Количество вопросов и лимит времени:",
        "pace_note": "Лимит времени соответствует темпу официального экзамена (3 часа / 95 вопросов ≈ 1 мин 54 сек).",
        "size_btn": "{n} вопр. • {m} мин",
        "class_left": "⏰ До начала ваших занятий <b>{m} мин</b> — тесты, которые заходят на время занятий, отключены.",
        "back_subjects": "⬅️ Назад к выбору предмета",
        "question_no": "Вопрос {cur} / {total}",
        "subject_label": "Предмет",
        "correct_short": "Верно",
        "answer_btn": "✅ Ответить",
        "next_btn": "➡️ Следующий вопрос",
        "see_result_btn": "📊 Посмотреть результат",
        "finish_btn": "🏁 Завершить тест",
        "select_warn": "⚠️ Пожалуйста, выберите вариант ответа.",
        "correct_txt": "✅ Верно! (+1 балл)",
        "wrong_txt": "❌ Неверно. Правильный ответ: <b>{correct}</b>",
        "explain_label": "💡 Пояснение:",
        "time_left": "⏱️ Осталось",
        "time_up": "⌛ Время вышло!",
        "result_title": "📊 Результат теста",
        "score_line": "{c} / {n} верных ответов",
        "stats_line": "Верно: {c} &nbsp;|&nbsp; Неверно: {w} &nbsp;|&nbsp; Без ответа: {s} &nbsp;|&nbsp; Затрачено времени: {t}",
        "est_score": "Ориентировочный балл по официальной 100-балльной шкале: ~{s} / 100",
        "by_subject": "📌 Результаты по предметам",
        "weak_hint": "🎯 Предмет, требующий больше внимания: <b>{name}</b>. Выберите его для следующего теста.",
        "review_title": "❌ Неверные и неотвеченные вопросы ({k})",
        "your_answer": "Ваш ответ",
        "no_answer": "нет ответа",
        "right_answer": "Правильный ответ",
        "no_review": "🎉 Вы ответили верно на все вопросы!",
        "new_test_btn": "🔄 Новый тест",
        "tier_top": "🌟 Отличный результат! Это хорошая основа для высокого балла на экзамене. Закрепляйте на новых вопросах.",
        "tier_good": "👍 Хорошая подготовка. Прочитайте пояснения к ошибкам и пройдите новый тест.",
        "tier_mid": "📘 Средний результат. Внимательно изучите пояснения и повторите слабые темы.",
        "tier_low": "📚 Нужно больше подготовки. Начните с коротких тестов по одному предмету и изучайте пояснения.",
        "names": {"english": "Английский язык", "logic": "Логическое мышление", "info": "Информатика"},
    },
}

# ---------- kiçik köməkçilər ----------
def _mp_html(text):
    """Sualın mətnini HTML blokunda təhlükəsiz göstərmək üçün (markdown simvolları və < > neytrallaşdırılır)."""
    s = html_lib.escape(str(text), quote=True)
    for ch, ent in (("$", "&#36;"), ("*", "&#42;"), ("_", "&#95;"), ("`", "&#96;"), ("\\", "&#92;"), ("~", "&#126;")):
        s = s.replace(ch, ent)
    return s.replace("\n\n", "<br><br>").replace("\n", "<br>")

def _mp_md_label(text):
    """Radio variantları markdown kimi göstərilir: xüsusi simvolları qaçırırıq ($, *, _, <, > və s.)."""
    return re.sub(r"([\\`*_{}\[\]()#+\-.!|<>~$])", r"\\\1", str(text))

def _mp_minutes_for(n):
    return int(round(n * MP_EXAM_MINUTES / MP_EXAM_QUESTIONS))

def _mp_fmt_time(seconds):
    seconds = max(0, int(seconds))
    return f"{seconds // 60:02d}:{seconds % 60:02d}"

def _mp_split_counts(n, weights):
    total = sum(weights.values())
    raw = {k: n * w / total for k, w in weights.items()}
    base = {k: int(v) for k, v in raw.items()}
    remaining = n - sum(base.values())
    for k in sorted(raw, key=lambda x: raw[x] - base[x], reverse=True)[:remaining]:
        base[k] += 1
    return base

def _mp_pick_static(subject, bank, k):
    """Bankdan k sual seçir; əvvəl hələ görülməmişləri (təkrarsız), tükənəndə sıfırlayıb davam edir."""
    seen = st.session_state.setdefault("mp_seen", {}).setdefault(subject, set())
    pool = [q for q in bank if q[0] not in seen]
    random.shuffle(pool)
    chosen = pool[:k]
    if len(chosen) < k:
        seen.clear()
        rest = [q for q in bank if q not in chosen]
        random.shuffle(rest)
        chosen += rest[: k - len(chosen)]
    for q in chosen:
        seen.add(q[0])
    return chosen

def _mp_gen_logic_dynamic(k, exclude=()):
    gens = list(MP_LOGIC_GENERATORS)
    random.shuffle(gens)
    out, texts, attempts = [], set(exclude), 0
    while len(out) < k and attempts < k * 30:
        g = gens[attempts % len(gens)]
        attempts += 1
        q = g(random.Random(random.getrandbits(32)))
        if q[0] in texts:
            continue
        texts.add(q[0])
        out.append(q)
    return out

def _mp_questions_for(subject, k):
    if k <= 0:
        return []
    if subject == "english":
        raw = _mp_pick_static("english", MP_ENGLISH_BANK, k)
    elif subject == "info":
        raw = _mp_pick_static("info", MP_INFO_BANK, k)
    else:  # logic: statik bank + dinamik (hər dəfə yeni ədədlərlə) tapşırıqlar
        n_dyn = int(round(k * 0.4))
        static_part = _mp_pick_static("logic", MP_LOGIC_BANK, k - n_dyn)
        raw = static_part + _mp_gen_logic_dynamic(n_dyn, exclude={q[0] for q in static_part})
        random.shuffle(raw)
    result = []
    for q_text, correct, wrongs, expl in raw:
        opts = [correct] + list(wrongs)
        random.shuffle(opts)
        result.append({"subj": subject, "q": q_text, "correct": correct, "opts": opts, "expl": expl})
    return result

def _mp_build_questions(subject, n):
    if subject == "mixed":
        counts = _mp_split_counts(n, MP_MIXED_WEIGHTS)
        out = []
        for subj in ("english", "info", "logic"):     # rəsmi imtahandakı ardıcıllıq
            out += _mp_questions_for(subj, counts.get(subj, 0))
        return out
    return _mp_questions_for(subject, n)

# ---------- vəziyyət idarəsi ----------
_MP_STATE_KEYS = ["mp_stage", "mp_pending", "mp_subject", "mp_qs", "mp_idx", "mp_answers", "mp_phase",
                  "mp_start", "mp_limit", "mp_end", "mp_warn"]

def _mp_reset_all():
    for k in _MP_STATE_KEYS:
        st.session_state.pop(k, None)

def _mp_pick_subject(subject):
    st.session_state["mp_pending"] = subject

def _mp_back_to_subjects():
    st.session_state["mp_pending"] = None

def _mp_start_test(subject, n):
    ss = st.session_state
    ss["mp_test_id"] = ss.get("mp_test_id", 0) + 1
    ss["mp_qs"] = _mp_build_questions(subject, n)
    ss["mp_subject"] = subject
    ss["mp_idx"] = 0
    ss["mp_answers"] = []
    ss["mp_phase"] = "question"
    ss["mp_warn"] = False
    ss["mp_start"] = datetime.datetime.now().timestamp()
    ss["mp_limit"] = _mp_minutes_for(n) * 60
    ss["mp_stage"] = "running"

def _mp_finish():
    ss = st.session_state
    now = datetime.datetime.now().timestamp()
    ss["mp_end"] = min(now, ss.get("mp_start", now) + ss.get("mp_limit", 0))
    ss["mp_stage"] = "result"

def _mp_submit(idx):
    ss = st.session_state
    choice = ss.get(f"mp_choice_{ss.get('mp_test_id')}_{idx}")
    if choice is None:
        ss["mp_warn"] = True
        return
    ss["mp_warn"] = False
    now = datetime.datetime.now().timestamp()
    if now - ss["mp_start"] >= ss["mp_limit"]:      # vaxt bitibsə cavab qəbul edilmir
        _mp_finish()
        return
    q = ss["mp_qs"][idx]
    ss["mp_answers"].append({
        "idx": idx, "subj": q["subj"], "q": q["q"], "chosen": choice,
        "correct": q["correct"], "ok": choice == q["correct"], "expl": q["expl"],
    })
    ss["mp_phase"] = "feedback"

def _mp_next():
    ss = st.session_state
    ss["mp_idx"] += 1
    ss["mp_phase"] = "question"
    ss["mp_warn"] = False
    if ss["mp_idx"] >= len(ss["mp_qs"]):
        _mp_finish()

# ---------- vaxt sayğacı ----------
def _mp_render_timer(unique_key, seconds, label, time_up_text, finish_label):
    badge_id = f"mp-timer-target-{unique_key}"
    st.markdown(f'<div class="game-timer-badge {badge_id}">⏱️ --:--</div>', unsafe_allow_html=True)
    js = f"""
    <script>
    (function() {{
        const total = {int(seconds)};
        const startTs = Date.now();
        const doc = window.parent.document;
        const label = {json.dumps(label)};
        const upText = {json.dumps(time_up_text)};
        const finishLabel = {json.dumps(finish_label)};
        function fmt(s) {{
            const m = Math.floor(s / 60), r = s % 60;
            return String(m).padStart(2, '0') + ':' + String(r).padStart(2, '0');
        }}
        function tick() {{
            const els = doc.getElementsByClassName("{badge_id}");
            if (!els || els.length === 0) return;
            const el = els[els.length - 1];
            const remaining = total - Math.floor((Date.now() - startTs) / 1000);
            if (remaining <= 0) {{
                el.innerText = upText;
                el.classList.add("game-timer-up");
                clearInterval(iv);
                const btns = Array.from(doc.querySelectorAll('button'));
                const b = btns.find(x => x.innerText && x.innerText.indexOf(finishLabel) !== -1);
                if (b) b.click();
                return;
            }}
            el.innerText = label + ": " + fmt(remaining);
        }}
        const iv = setInterval(tick, 1000);
        tick();
    }})();
    </script>
    """
    components.html(js, height=0, width=0)

# ---------- ekranlar ----------
def _mp_render_menu(gt, kurs_value):
    ss = st.session_state
    pending = ss.get("mp_pending")
    subj_meta = [("english", gt["subj_english"]), ("logic", gt["subj_logic"]),
                 ("info", gt["subj_info"]), ("mixed", gt["subj_mixed"])]

    if not pending:
        st.markdown(f'<div class="game-duration-label">{gt["choose_subject"]}</div>', unsafe_allow_html=True)
        cols = st.columns(2)
        for i, (key, (title, desc)) in enumerate(subj_meta):
            with cols[i % 2]:
                st.markdown(f'<div class="game-menu-card"><div class="game-menu-card-title">{title}</div><div class="game-menu-card-desc">{desc}</div></div>', unsafe_allow_html=True)
                st.button(gt["select_btn"], key=f"mp_select_{key}", on_click=_mp_pick_subject, args=(key,), use_container_width=True)
        return

    title, desc = dict(subj_meta)[pending]
    st.markdown(f'<div class="game-menu-card"><div class="game-menu-card-title">{title}</div><div class="game-menu-card-desc">{desc}</div></div>', unsafe_allow_html=True)
    st.markdown(f'<div class="game-duration-label">{gt["choose_size"]}</div>', unsafe_allow_html=True)

    left = minutes_until_class(kurs_value, False)
    if left is not None:
        st.markdown(f'<div class="mp-note">{gt["class_left"].format(m=left)}</div>', unsafe_allow_html=True)

    sizes = MP_SIZES[pending]
    cols = st.columns(len(sizes))
    for col, n in zip(cols, sizes):
        minutes = _mp_minutes_for(n)
        too_long = left is not None and minutes > left
        with col:
            st.button(gt["size_btn"].format(n=n, m=minutes), key=f"mp_size_{pending}_{n}",
                      on_click=_mp_start_test, args=(pending, n), disabled=too_long, use_container_width=True)
    st.markdown(f'<div class="mp-note">{gt["pace_note"]}</div>', unsafe_allow_html=True)
    st.button(gt["back_subjects"], key="mp_back_subjects", on_click=_mp_back_to_subjects, use_container_width=True)

def _mp_render_running(gt):
    ss = st.session_state
    qs, idx = ss["mp_qs"], ss["mp_idx"]
    n = len(qs)
    now = datetime.datetime.now().timestamp()
    remaining = ss["mp_limit"] - (now - ss["mp_start"])
    if remaining <= 0 or idx >= n:
        _mp_finish()
        st.rerun()
        return

    q = qs[idx]
    phase = ss.get("mp_phase", "question")
    correct_cnt = sum(1 for a in ss["mp_answers"] if a["ok"])
    subj_name = gt["names"].get(q["subj"], "")

    _mp_render_timer(f"{ss.get('mp_test_id')}_{idx}_{phase}", remaining, gt["time_left"], gt["time_up"], gt["finish_btn"])
    st.progress(min(1.0, idx / n))
    st.markdown(
        f'<div class="mp-meta">{gt["question_no"].format(cur=idx + 1, total=n)} &nbsp;|&nbsp; {gt["subject_label"]}: {subj_name} &nbsp;|&nbsp; {gt["correct_short"]}: {correct_cnt}</div>',
        unsafe_allow_html=True)
    st.markdown(f'<div class="mp-qcard">❓ {_mp_html(q["q"])}</div>', unsafe_allow_html=True)

    if phase == "question":
        letters = "ABCDE"
        labels = {opt: f"{letters[i]}) {_mp_md_label(opt)}" for i, opt in enumerate(q["opts"])}
        radio_key = f"mp_choice_{ss.get('mp_test_id')}_{idx}"
        try:
            st.radio(" ", q["opts"], index=None, key=radio_key, format_func=lambda o: labels[o], label_visibility="collapsed")
        except TypeError:   # köhnə Streamlit versiyası (index=None dəstəklənmir)
            st.radio(" ", q["opts"], key=radio_key, format_func=lambda o: labels[o], label_visibility="collapsed")
        if ss.get("mp_warn"):
            st.markdown(f'<div class="game-feedback-bad">{gt["select_warn"]}</div>', unsafe_allow_html=True)
        c1, c2 = st.columns([2, 1])
        with c1:
            st.button(gt["answer_btn"], key=f"mp_answer_{ss.get('mp_test_id')}_{idx}", on_click=_mp_submit, args=(idx,), use_container_width=True)
        with c2:
            st.button(gt["finish_btn"], key=f"mp_finish_{ss.get('mp_test_id')}_{idx}_q", on_click=_mp_finish, use_container_width=True)
    else:
        last = ss["mp_answers"][-1]
        if last["ok"]:
            st.markdown(f'<div class="game-feedback-ok">{gt["correct_txt"]}</div>', unsafe_allow_html=True)
        else:
            st.markdown(f'<div class="game-feedback-bad">{gt["wrong_txt"].format(correct=_mp_html(last["correct"]))}</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="mp-explain"><b>{gt["explain_label"]}</b> {_mp_html(last["expl"])}</div>', unsafe_allow_html=True)
        c1, c2 = st.columns([2, 1])
        with c1:
            nxt_label = gt["see_result_btn"] if idx + 1 >= n else gt["next_btn"]
            st.button(nxt_label, key=f"mp_next_{ss.get('mp_test_id')}_{idx}", on_click=_mp_next, use_container_width=True)
        with c2:
            st.button(gt["finish_btn"], key=f"mp_finish_{ss.get('mp_test_id')}_{idx}_f", on_click=_mp_finish, use_container_width=True)

def _mp_render_result(gt):
    ss = st.session_state
    qs, answers = ss["mp_qs"], ss["mp_answers"]
    n = len(qs)
    correct = sum(1 for a in answers if a["ok"])
    wrong = len(answers) - correct
    skipped = n - len(answers)
    pct = correct / n * 100 if n else 0
    used = ss.get("mp_end", ss["mp_start"]) - ss["mp_start"]

    if pct >= 85:
        tier = gt["tier_top"]
    elif pct >= 65:
        tier = gt["tier_good"]
    elif pct >= 40:
        tier = gt["tier_mid"]
    else:
        tier = gt["tier_low"]

    est_html = ""
    if ss.get("mp_subject") == "mixed":
        est_html = f'<div class="game-result-stats">{gt["est_score"].format(s=round(pct))}</div>'
    st.markdown(f'''
    <div class="game-result-box">
        <div class="game-result-title">{gt["result_title"]}</div>
        <div class="game-result-score">{gt["score_line"].format(c=correct, n=n)} ({pct:.0f}%)</div>
        <div class="game-result-stats">{gt["stats_line"].format(c=correct, w=wrong, s=skipped, t=_mp_fmt_time(used))}</div>
        {est_html}
        <div class="game-result-msg">{tier}</div>
    </div>
    ''', unsafe_allow_html=True)

    # fənlər üzrə bölgü
    per = {}
    for i, q in enumerate(qs):
        d = per.setdefault(q["subj"], {"total": 0, "ok": 0})
        d["total"] += 1
    for a in answers:
        if a["ok"]:
            per[a["subj"]]["ok"] += 1
    if len(per) > 1:
        st.markdown(f'<div class="game-duration-label">{gt["by_subject"]}</div>', unsafe_allow_html=True)
        for subj in ("english", "info", "logic"):
            if subj in per:
                d = per[subj]
                p = d["ok"] / d["total"] * 100
                st.markdown(f'<div class="mp-subj-row"><span>{gt["names"][subj]}</span><span>{d["ok"]} / {d["total"]} ({p:.0f}%)</span></div>', unsafe_allow_html=True)
        weakest = min(per, key=lambda s: per[s]["ok"] / per[s]["total"])
        if per[weakest]["ok"] < per[weakest]["total"]:
            st.markdown(f'<div class="mp-note">{gt["weak_hint"].format(name=gt["names"][weakest])}</div>', unsafe_allow_html=True)

    # səhv və cavablanmayan suallar
    answered_map = {a["idx"]: a for a in answers}
    review = []
    for i, q in enumerate(qs):
        a = answered_map.get(i)
        if a is None or not a["ok"]:
            review.append((i, q, a))
    if review:
        with st.expander(gt["review_title"].format(k=len(review)), expanded=False):
            for i, q, a in review:
                chosen = _mp_html(a["chosen"]) if a else f'<i>{gt["no_answer"]}</i>'
                st.markdown(f'''
                <div class="mp-review-item">
                    <div class="mp-review-q"><b>{i + 1}.</b> {_mp_html(q["q"])}</div>
                    <div class="mp-review-line">❌ {gt["your_answer"]}: {chosen}</div>
                    <div class="mp-review-line">✅ {gt["right_answer"]}: <b>{_mp_html(q["correct"])}</b></div>
                    <div class="mp-review-line">💡 {_mp_html(q["expl"])}</div>
                </div>
                ''', unsafe_allow_html=True)
    else:
        st.markdown(f'<div class="game-feedback-ok">{gt["no_review"]}</div>', unsafe_allow_html=True)

    r1, r2 = st.columns(2)
    with r1:
        st.button(gt["new_test_btn"], key="mp_new_test", on_click=_mp_reset_all, use_container_width=True)
    with r2:
        st.button(gt["back_subjects"], key="mp_back_after_result", on_click=_mp_reset_all, use_container_width=True)

def render_masters_prep(kurs_value, lang):
    """4-cü kurs tələbələri üçün Magistr hazırlığı bölməsi (oyun guşəsinin əvəzinə)."""
    gt = MP_TXT.get(lang, MP_TXT["AZE"])

    st.markdown(f'''
    <div class="game-corner-header">
        <div class="game-corner-title">{gt["title"]}</div>
        <div class="game-corner-sub">{gt["sub"]}</div>
    </div>
    ''', unsafe_allow_html=True)

    window = get_active_class_window(kurs_value, False)
    if window:
        key, start, end = window
        msg = gt["blocked_bachelor"].format(kurs=key, start=start.strftime("%H:%M"), end=end.strftime("%H:%M"))
        st.markdown(f'''
        <div class="game-blocked-box">
            <div class="game-blocked-icon">🚫</div>
            <div class="game-blocked-text">
                <b>{gt["blocked_title"]}</b><br>{msg}<br>
                <span class="game-blocked-footer">{gt["blocked_footer"]}</span>
            </div>
        </div>
        ''', unsafe_allow_html=True)
        return

    stage = st.session_state.get("mp_stage", "menu")
    if stage == "running":
        _mp_render_running(gt)
        return
    if stage == "result":
        _mp_render_result(gt)
        return

    st.markdown(f'<div class="mp-note">{gt["exam_note"]}</div>', unsafe_allow_html=True)
    _mp_render_menu(gt, kurs_value)

# --- KÖMƏKÇİ FUNKSİYALAR ---
def normalize_text(value):
    if value is None: return ""
    return "".join(str(value).strip().lower().replace("-", "").replace(":", "").replace(".", "").split())

import functools

@functools.lru_cache(maxsize=64)
def _norm_index_cached(columns_tuple):
    """Sütun adlarının normallaşdırılmış xəritəsi bir dəfə hesablanır (hər sətir üçün təkrar yox)."""
    return {normalize_text(column): column for column in columns_tuple}

def get_column_value(row, candidates, default="—"):
    normalized_index = _norm_index_cached(tuple(row.index))
    for candidate in candidates:
        normalized_candidate = normalize_text(candidate)
        if normalized_candidate in normalized_index:
            col_name = normalized_index[normalized_candidate]
            val = row[col_name]
            return val if pd.notna(val) and str(val).strip() else default
    return default

def find_fin_column(df):
    normalized_candidates = {normalize_text(v) for v in ["fin kod", "finkod", "fin kodu", "fin", "finkodu", "fin kod:"]}
    for col in df.columns:
        if normalize_text(col) in normalized_candidates: return col
    for col in df.columns:
        if "fin" in normalize_text(col) and "kod" in normalize_text(col): return col
    return None

DATA_TTL_SECONDS = 8         # Google Sheets-dən neçə saniyədən bir təzə məlumat götürülsün
LIVE_REFRESH_SECONDS = 6     # tələbə / tyutor ekranı neçə saniyədən bir özü yenilənsin

@st.cache_resource
def _data_store():
    """Bütün sessiyalar üçün ortaq cədvəl yaddaşı: son uğurlu nüsxə + yenilənmə vəziyyəti."""
    import threading
    return {"df": None, "ts": 0.0, "lock": threading.Lock(), "refreshing": False, "force": False, "nf": None}

def _fetch_sheet_df(url):
    """Google Sheets-i CSV kimi çəkir (timeout ilə — asılıb qalmır)."""
    import io
    import requests
    match = re.search(r"/spreadsheets/d/([^/]+)/", url)
    base = f"https://docs.google.com/spreadsheets/d/{match.group(1)}/export?format=csv" if match else url
    # cache-buster: Google-un / aralıq keşlərin köhnə CSV qaytarmasının qarşısını alır
    sep = "&" if "?" in base else "?"
    r = requests.get(f"{base}{sep}cb={int(time.time())}", timeout=(5, 20))
    r.raise_for_status()
    return pd.read_csv(io.BytesIO(r.content), skiprows=3)

def _refresh_store(url, store):
    try:
        df = _fetch_sheet_df(url)
        with store["lock"]:
            store["df"], store["ts"] = df, time.time()
        return True
    except Exception as e:
        store["last_error"] = str(e)
        return False
    finally:
        with store["lock"]:
            store["refreshing"] = False

def load_data(url):
    """Sürətli oxuma: təzə nüsxə varsa dərhal verir; köhnəlibsə köhnəni DƏRHAL verir və yenisini arxa planda gətirir.
    İstifadəçi heç vaxt Google-un cavabını gözləmir (yalnız ilk açılışda bir dəfə)."""
    import threading
    store = _data_store()
    with store["lock"]:
        df, ts = store["df"], store["ts"]
        force = store["force"]
        store["force"] = False
        stale = df is not None and (time.time() - ts) >= DATA_TTL_SECONDS
        start_bg = stale and not store["refreshing"] and not force
        if start_bg:
            store["refreshing"] = True

    if df is not None and not force:
        if start_bg:
            threading.Thread(target=_refresh_store, args=(url, store), daemon=True).start()
        return df.copy(deep=False)   # dayaz nüsxə: sütun əlavə etmək ümumi yaddaşı pozmur

    # ilk açılış və ya məcburi yenilənmə (ləğvdən sonra, admin 'Yenilə' düyməsi): bir dəfə gözlə
    with store["lock"]:
        store["refreshing"] = True
    ok = _refresh_store(url, store)
    with store["lock"]:
        df = store["df"]
    if df is not None:
        return df.copy(deep=False)
    st.error(f"Cədvəl oxunarkən xəta: {store.get('last_error', 'naməlum xəta')}")
    return None

def _load_data_clear():
    """Məcburi təzələmə: növbəti oxunuşda cədvəl yenidən çəkilir (ləğvdən sonra, 'Yenilə' düymələri)."""
    store = _data_store()
    with store["lock"]:
        store["force"] = True

def _load_data_mark_stale():
    """Yazma uğurlu olandan sonra: cədvəl ARXA PLANDA təzələnir, səhifə gözləmir (donma/gecikmə hiss olunmur)."""
    store = _data_store()
    with store["lock"]:
        if store.get("df") is not None:
            store["ts"] = 0

def _load_data_refresh_async(url):
    """Axtarış düyməsi: ekranı dondurmadan arxa planda yeniləməni başladır."""
    import threading
    store = _data_store()
    with store["lock"]:
        if store["refreshing"] or time.time() - store["ts"] < 5 or store["df"] is None:
            return
        store["refreshing"] = True
    threading.Thread(target=_refresh_store, args=(url, store), daemon=True).start()

load_data.clear = _load_data_clear
load_data.refresh_async = _load_data_refresh_async

def normalize_az(value):
    s = str(value).lower()
    mapping = {'ə': 'e', 'ı': 'i', 'ö': 'o', 'ü': 'u', 'ç': 'c', 'ş': 's', 'ğ': 'g'}
    for k, v in mapping.items():
        s = s.replace(k, v)
    s = unicodedata.normalize('NFKD', s)
    s = ''.join(ch for ch in s if not unicodedata.combining(ch))
    s = re.sub(r'[^a-z0-9]+', ' ', s)
    return re.sub(r'\s+', ' ', s).strip()

def is_fin_invalid_placeholder(name_value):
    s = normalize_az(name_value)
    if "fin kod" not in s and "fin kodu" not in s:
        return False
    if "daxil edil" in s: return True
    if "melumat" in s and "yoxdur" in s: return True
    return False

def get_notfound_rows(df, limit=20):
    """Nəticə cədvəl nüsxəsi dəyişənə qədər yaddaşda saxlanır (hər səhifə yenilənməsində 1000+ sətri gəzmir)."""
    store = _data_store()
    key = (store["ts"], limit, 0 if df is None else len(df))
    c = store.get("nf")
    if c and c[0] == key:
        return c[1]
    rows = _compute_notfound_rows(df, limit)
    store["nf"] = (key, rows)
    return rows

def _compute_notfound_rows(df, limit=20):
    if df is None or df.empty: return []
    fin_column = find_fin_column(df)
    if fin_column is None: return []
    rows = []
    for _, row in df.iterrows():
        name_val = get_column_value(row, ["Tələbənin S.A.A", "Tam ad", "Ad"])
        if not is_fin_invalid_placeholder(name_val):
            continue
        tarix_raw = str(get_column_value(row, ["Müraciət qeydiyyat tarixi:", "Müraciət qeydiyyat tarixi", "Zaman damgası"]))
        tarix_clean = tarix_raw.replace("Müraciətin qeydə alındığı tarix və saat:", "").strip()
        dt = pd.to_datetime(tarix_clean, dayfirst=True, errors='coerce')
        tarix_part = dt.strftime("%d.%m.%Y") if pd.notna(dt) else (tarix_clean if tarix_clean else "—")
        saat_part = dt.strftime("%H:%M:%S") if pd.notna(dt) else "—"
        fin_val = row[fin_column] if fin_column in row.index and pd.notna(row[fin_column]) else "—"
        rows.append({"dt": dt, "tarix": tarix_part, "saat": saat_part, "fin": str(fin_val).strip()})

    rows.sort(key=lambda r: r["dt"] if pd.notna(r["dt"]) else pd.Timestamp.min, reverse=True)
    return rows[:limit]

def render_notfound_table(df, t):
    rows = get_notfound_rows(df)
    if not rows: return
    rows_html = ""
    for r in rows:
        rows_html += f'<tr><td>{r["tarix"]}</td><td>{r["saat"]}</td><td style="font-weight:bold; letter-spacing:1px;">{r["fin"]}</td><td class="notfound-name-cell">{t["notfound_name_placeholder"]}</td></tr>'
    st.markdown(f'''
    <div class="tone-blink-red-box">
        <h4 class="notfound-title">🔴 {t["notfound_title"]}</h4>
        <div class="notfound-table-wrap">
        <table class="notfound-table">
            <thead><tr><th>{t["notfound_col_date"]}</th><th>{t["notfound_col_time"]}</th><th>{t["fin"]}</th><th>{t["notfound_col_name"]}</th></tr></thead>
            <tbody>{rows_html}</tbody>
        </table>
        </div>
        <div class="notfound-note">{t["notfound_note"]}</div>
    </div>
    ''', unsafe_allow_html=True)

def render_alert_box(message_html, icon="⚠️", tone="warning"):
    st.markdown(f'''
    <div class="notice-alert-box tone-{tone}">
        <div class="notice-alert-icon">{icon}</div>
        <div class="notice-alert-text">{message_html}</div>
    </div>
    ''', unsafe_allow_html=True)

# --- MÜRACİƏTİN LƏĞVİ (GOOGLE SHEETS-Ə YAZMA) ---
CANCELLED_STATUS_TEXT = "Müraciətinizi ləğv etdiniz."
# Google Apps Script veb-tətbiqinin URL-i və gizli açar (Apps Script-dəki TOKEN ilə eyni olmalıdır)
CANCEL_WEBHOOK_URL = "https://script.google.com/macros/s/AKfycbxu0Z5pQpXCa4HRo-xQuNqw9ilkrSS45aa7dpjuCUrq6npadPwmUdR186O8G9CZMqGY/exec"
CANCEL_TOKEN = "bdu-legv-2026"

def is_accepted_status(status_text):
    """Yalnız 'Müraciətiniz qəbul edildi.' statusu üçün True qaytarır."""
    return "qəbul edildi" in str(status_text).lower()

def cancel_request_in_sheet(fin, tarix_raw, tip):
    """Google Apps Script veb-tətbiqinə sorğu göndərir; script cədvəldə statusu dəyişir. (ok, error) qaytarır."""
    if not CANCEL_WEBHOOK_URL:
        return False, "ləğv skripti qoşulmayıb"
    try:
        import requests
        payload = {
            "token": CANCEL_TOKEN,
            "fin": str(fin).strip().upper(),
            "date": str(tarix_raw).replace("Müraciətin qeydə alındığı tarix və saat:", "").strip(),
            "type": str(tip).strip(),
            "status": CANCELLED_STATUS_TEXT,
        }
        r = requests.post(CANCEL_WEBHOOK_URL, json=payload, timeout=25)
        data = r.json()
        return (True, "") if data.get("ok") else (False, data.get("error", "naməlum xəta"))
    except Exception as e:
        return False, str(e)

def build_cancel_link_html(fin, tarix_raw, tip, label):
    """Kartın daxilində görünən səliqəli 'Müraciəti ləğv et' düyməsi (link)."""
    q = urllib.parse.urlencode({
        "cancel": "1", "fin": fin, "d": tarix_raw, "t": tip, "lang": st.session_state.lang
    })
    return (
        '<div style="margin-top:14px; padding-top:12px; border-top:1px dashed rgba(150,150,150,0.3); text-align:right;">'
        f'<a href="?{q}" target="_self" style="display:inline-block; padding:7px 16px; border-radius:10px; '
        'font-size:13px; font-weight:700; text-decoration:none; color:#DC2626; '
        'background:rgba(239,68,68,0.08); border:1px solid rgba(239,68,68,0.35);">'
        f'{label}</a></div>'
    )

def get_status_badge_html(status_text, lang=None):
    # Tələbə portalında (lang verilir) iki ləğv növü bir-birindən fərqli mətn və rənglə göstərilir
    if lang:
        if is_cancelled_by_admin(status_text):
            return f'<span class="status-badge badge-legv-admin">🚫 {CANCEL_STATUS_TXT.get(lang, CANCEL_STATUS_TXT["AZE"])["admin"]}</span>'
        if is_cancelled_by_student(status_text):
            return f'<span class="status-badge badge-legv-self">↩️ {CANCEL_STATUS_TXT.get(lang, CANCEL_STATUS_TXT["AZE"])["student"]}</span>'
    s = str(status_text).lower()
    if any(x in s for x in ["qəbul", "принят", "accepted"]): return f'<span class="status-badge badge-qebul">🌟 {status_text}</span>'
    if any(x in s for x in ["viza", "виза", "visa", "yoxlanışdadır", "yoxlanisdadir"]): return f'<span class="status-badge badge-viza">🔎 {status_text}</span>'
    if any(x in s for x in ["möhür", "печать", "seal", "möhürdə"]): return f'<span class="status-badge badge-mohur">🔖 {status_text}</span>'
    if any(x in s for x in ["hazır", "готов", "ready", "hazırdı"]): return f'<span class="status-badge badge-hazir">✨ {status_text}</span>'
    return f'<span class="status-badge badge-default">➡️ {status_text}</span>'

# --- CSS DİZAYNI ---
st.markdown("""
    <style>
    /* LOGO və ANIMASİYALAR */
    @keyframes logo-pulsate {
        0%, 100% { transform: scale(1); filter: drop-shadow(0 0 5px rgba(255,255,255,0.4)); opacity: 1; }
        50% { transform: scale(1.15); filter: drop-shadow(0 0 25px rgba(255,255,255,1)); opacity: 0.8; }
    }
    @keyframes blink-red-anim {
        0%, 100% { background-color: rgba(239, 68, 68, 0.05); border: 2px solid rgba(239, 68, 68, 0.4); box-shadow: 0 0 8px rgba(239, 68, 68, 0.2); }
        50% { background-color: rgba(239, 68, 68, 0.2); border: 2px solid rgba(239, 68, 68, 0.8); box-shadow: 0 0 25px rgba(239, 68, 68, 0.8); }
    }
    @keyframes blink-waiting {
        0%, 100% { background-color: rgba(245, 158, 11, 0.1); box-shadow: 0 0 5px rgba(245, 158, 11, 0.2); }
        50% { background-color: rgba(245, 158, 11, 0.4); box-shadow: 0 0 15px rgba(245, 158, 11, 0.8); }
    }

    .bdu-logo-container { background: linear-gradient(135deg, #064E3B 0%, #16A34A 100%); padding: 45px 20px; border-radius: 20px; text-align: center; box-shadow: 0 15px 30px rgba(22, 163, 74, 0.25); margin-bottom: 20px; }
    .bdu-logo-icon { font-size: 55px; margin-bottom: 12px; animation: logo-pulsate 1.8s infinite ease-in-out; display: inline-block; }
    .bdu-logo-title { color: #FFFFFF !important; font-size: 30px; font-weight: 900; letter-spacing: 1.5px; margin: 0 0 8px 0; font-family: 'Arial Black', sans-serif; }
    .bdu-logo-subtitle { color: #D1FAE5 !important; font-size: 18px; font-weight: 600; margin: 0 0 15px 0; letter-spacing: 0.5px; }
    .bdu-logo-line { border-top: 2px solid rgba(255,255,255,0.2); width: 80px; margin: 0 auto 15px auto; }
    .bdu-portal-title { color: #FBBF24 !important; font-size: 20px; font-weight: 800; margin: 0; letter-spacing: 1px; text-shadow: 0px 2px 4px rgba(0,0,0,0.2); }
    .bdu-logo-container > * { position: relative; z-index: 1; }   /* mətn fon qatının (::before/::after) üstündə qalsın */
    
    .week-info-badge { margin-top: 15px; font-size: 15px; font-weight: bold; letter-spacing: 1px; background: rgba(0, 0, 0, 0.2); padding: 10px 22px; border-radius: 30px; display: inline-block; border: 1px solid rgba(255,255,255,0.2); backdrop-filter: blur(5px); color: #FFF; box-shadow: 0 4px 10px rgba(0,0,0,0.2); font-family: monospace; }
    
    /* Yanıb Sönən Qırmızı Cədvəl Box-u */
    .tone-blink-red-box { animation: blink-red-anim 1.2s infinite; border-radius: 12px; padding: 20px; margin-bottom: 25px; color: #7F1D1D; }
    .notfound-title { color: #991B1B !important; font-weight: 800; margin-top: 0; text-align: center; }
    .notfound-table-wrap { overflow-x: auto; margin-top: 15px; border-radius: 8px; border: 1px solid rgba(239, 68, 68, 0.3); }
    .notfound-table { width: 100%; text-align: left; border-collapse: collapse; background-color: rgba(255,255,255,0.6); }
    .notfound-table th, .notfound-table td { padding: 10px; border-bottom: 1px solid rgba(239,68,68,0.2); color: #7F1D1D; font-size: 14.5px; }
    .notfound-table th { background-color: rgba(239, 68, 68, 0.15); font-weight: bold; text-transform: uppercase; font-size: 13px; letter-spacing: 0.5px; }
    .notfound-name-cell { font-style: italic; opacity: 0.8; }
    .notfound-note { margin-top: 15px; font-size: 14px; font-weight: 600; text-align: center; color: #991B1B; }

    /* Alert Boxes */
    .notice-alert-box { display: flex; align-items: center; padding: 16px 20px; border-radius: 12px; margin-bottom: 20px; }
    .notice-alert-icon { font-size: 24px; margin-right: 15px; }
    .notice-alert-text { font-size: 15px; line-height: 1.5; }
    .tone-blink-red { animation: blink-red-anim 1s infinite; color: #991B1B; font-weight: bold; }
    .tone-danger { background-color: #FEF2F2; border: 1px solid #F87171; color: #991B1B; }

    /* Ləğv edilmiş müraciət: yanıb-sönən qırmızı kart */
    @keyframes blink-cancel {
        0%, 100% { background-color: rgba(239, 68, 68, 0.08); box-shadow: 0 0 6px rgba(239, 68, 68, 0.25); }
        50% { background-color: rgba(239, 68, 68, 0.28); box-shadow: 0 0 26px rgba(239, 68, 68, 0.85); }
    }
    .request-card.cancelled-blink { border: 2px solid #EF4444; border-left: 6px solid #DC2626; animation: blink-cancel 1.1s infinite ease-in-out; }
    .cancel-reason-box { margin-top: 14px; padding: 10px 14px; border-radius: 10px; background: rgba(239,68,68,0.12); border: 1px solid rgba(239,68,68,0.45); color: #DC2626; font-size: 14.5px; line-height: 1.5; }
    .cancel-reason-box b { color: #DC2626; }
    .badge-legv-admin { background-color: rgba(239, 68, 68, 0.15); color: #DC2626 !important; border: 1px solid rgba(239, 68, 68, 0.45); }
    .badge-legv-self { background-color: rgba(107, 114, 128, 0.15); color: #4B5563 !important; border: 1px solid rgba(107, 114, 128, 0.4); }
    .request-card.cancelled-self { border-left: 6px solid #9CA3AF; }

    /* Müraciət kartları yuxarıdan yumşaq şəkildə gəlir (yanıb-sönən ləğv kartı öz animasiyasını saxlayır) */
    @keyframes card-soft-in { from { opacity: 0; transform: translateY(-14px); } to { opacity: 1; transform: translateY(0); } }
    .request-card:not(.cancelled-blink) { animation: card-soft-in .55s ease-out both; }
    @media (prefers-reduced-motion: reduce) { .request-card:not(.cancelled-blink) { animation: none !important; } }

    /* Yeni müraciət — 'yaxında aktiv olacaq' bölməsi */
    @keyframes soon-float { 0%, 100% { transform: translateY(0); } 50% { transform: translateY(-6px); } }
    .soon-card { text-align: center; padding: 38px 24px 30px; margin: 10px 0 18px; border-radius: 20px;
        border: 1px solid rgba(16, 185, 129, 0.35);
        background: linear-gradient(145deg, rgba(16,185,129,0.10), rgba(59,130,246,0.08));
        box-shadow: 0 8px 28px rgba(16, 185, 129, 0.12); }
    .soon-card .soon-icon { font-size: 54px; display: inline-block; animation: soon-float 2.6s ease-in-out infinite; }
    .soon-card .soon-title { font-size: 22px; font-weight: 800; margin: 12px 0 8px; }
    .soon-card .soon-badge { display: inline-block; padding: 5px 16px; border-radius: 999px; font-size: 13px; font-weight: 700;
        letter-spacing: .4px; color: #047857; background: rgba(16,185,129,0.16); border: 1px solid rgba(16,185,129,0.45); }
    .soon-card .soon-text { margin-top: 14px; font-size: 15px; line-height: 1.6; opacity: .85; }

    /* GitHub / Fork / menyu / Streamlit nişanlarını gizlət.
       DİQQƏT: stToolbar-ın özü gizlədilmir — yan paneli (sidebar) yenidən açan düymə onun daxilindədir */
    #MainMenu, footer, [data-testid="stToolbarActions"], [data-testid="stMainMenu"], [data-testid="stDecoration"],
    [data-testid="stAppDeployButton"], .stAppDeployButton, .stDeployButton, [data-testid="stStatusWidget"],
    [data-testid="manage-app-button"], [data-testid*="manage-app"], [class*="_terminalButton_"], [class*="terminalButton"], [class*="manageApp"], [class*="_container_gzau3"], [class*="viewerBadge"], [class*="_profileContainer"], [class*="_profilePreview"],
    [data-testid="stToolbar"] a[href*="github.com"] { display: none !important; visibility: hidden !important; }

    /* Yan paneli açan / bağlayan düymələr həmişə görünsün */
    [data-testid="stExpandSidebarButton"], [data-testid="stSidebarCollapsedControl"], [data-testid="collapsedControl"],
    [data-testid="stSidebarCollapseButton"] { display: flex !important; visibility: visible !important; opacity: 1 !important; }

    /* Yeni Müasir Tələbə Kartı Dizaynı */
    .student-card { background: linear-gradient(135deg, #1e293b 0%, #0f172a 100%); padding: 25px; border-radius: 20px; box-shadow: 0 15px 35px rgba(0,0,0,0.25); color: #f8fafc; position: relative; overflow: hidden; display: flex; align-items: center; gap: 25px; border: 1px solid rgba(255,255,255,0.1); margin-bottom: 35px; }
    .student-card::before { content: 'TƏLƏBƏ'; position: absolute; top: 15px; right: 20px; font-size: 11px; font-weight: 800; opacity: 0.3; letter-spacing: 2px; color: #fff; }
    .student-card-avatar { font-size: 65px; background: linear-gradient(135deg, rgba(255,255,255,0.1) 0%, rgba(255,255,255,0.02) 100%); width: 110px; height: 110px; border-radius: 50%; display: flex; align-items: center; justify-content: center; flex-shrink: 0; box-shadow: inset 0 0 20px rgba(255,255,255,0.05), 0 8px 16px rgba(0,0,0,0.4); border: 2px solid rgba(255,255,255,0.08); }
    .student-card-details { flex-grow: 1; }
    .student-name { font-size: 24px; font-weight: 800; margin-bottom: 6px; line-height: 1.2; color: #ffffff;}
    .student-fin-sub { font-size: 14px; color: #94a3b8; font-weight: 600; margin-bottom: 12px; padding-bottom: 10px; border-bottom: 1px solid rgba(255,255,255,0.1); }
    .student-info-row { margin-bottom: 6px; font-size: 15px; display: flex; align-items: flex-start; line-height: 1.4; color: #cbd5e1;}
    .student-info-row b { color: #f8fafc; margin-right: 8px; }
    
    .request-card, .completed-card { background-color: var(--secondary-background-color); padding: 22px; border-radius: 14px; margin-bottom: 20px; box-shadow: 0 4px 12px rgba(0,0,0,0.06); color: var(--text-color); }
    .request-card { border-left: 6px solid #3B82F6; }
    .completed-card { border-left: 6px solid #10B981; }
    .card-text { margin-bottom: 12px; font-size: 15.5px; line-height: 1.4;}
    
    .est-time-box { background-color: rgba(245, 158, 11, 0.1); color: #B45309; padding: 10px 14px; border-radius: 10px; border: 1px dashed rgba(245, 158, 11, 0.4); margin: 15px 0 5px 0; display: inline-flex; align-items: center; gap: 8px; font-weight: 600; font-size: 14px; flex-wrap: wrap;}
    .status-row { margin-top: 18px; display: flex; align-items: center; gap: 12px; border-top: 1px dashed rgba(150, 150, 150, 0.3); padding-top: 14px; flex-wrap: wrap;}
    
    .status-badge { padding: 8px 16px; border-radius: 12px; font-weight: 700; font-size: 14px; display: inline-block; letter-spacing: 0.3px; text-align: center;}
    .badge-qebul { background-color: rgba(234, 179, 8, 0.15); color: #D97706 !important; border: 1px solid rgba(234, 179, 8, 0.3); }
    .badge-viza { background-color: rgba(107, 114, 128, 0.15); color: #6B7280 !important; border: 1px solid rgba(107, 114, 128, 0.3); }
    .badge-mohur { background-color: rgba(249, 115, 22, 0.15); color: #EA580C !important; border: 1px solid rgba(249, 115, 22, 0.3); }
    .badge-hazir { background-color: rgba(16, 185, 129, 0.15); color: #059669 !important; border: 1px solid rgba(16, 185, 129, 0.3); }
    .badge-default { background-color: rgba(59, 130, 246, 0.15); color: #2563EB !important; border: 1px solid rgba(59, 130, 246, 0.3); }
    
    .handover-badge { padding: 8px 16px; border-radius: 12px; font-weight: 700; font-size: 14px; display: inline-block; letter-spacing: 0.3px; text-align: center;}
    .badge-waiting { color: #B45309 !important; border: 1px solid rgba(245, 158, 11, 0.4); margin-top: 15px; animation: blink-waiting 1.5s infinite ease-in-out; }
    .badge-given-combined { background-color: #10B981; color: white !important; padding: 10px 22px; border-radius: 30px; font-weight: 500; font-size: 14.5px; display: inline-flex; align-items: center; justify-content: center; gap: 8px; border: 1px solid rgba(255, 255, 255, 0.3); margin-top: 18px; flex-wrap: wrap; text-align: center;}
    
    .time-badge { font-size: 13px; color: var(--text-color); background-color: var(--background-color); padding: 8px 14px; border-radius: 12px; border: 1px solid rgba(150, 150, 150, 0.2); font-weight: 600; display: inline-flex; align-items: center; gap: 5px; white-space: nowrap;}
    .pickup-location-box { background-color: rgba(16, 185, 129, 0.1); border: 1px solid rgba(16, 185, 129, 0.3); padding: 18px 24px; border-radius: 14px; color: #059669; font-size: 16px; margin-bottom: 25px; box-shadow: 0 4px 6px rgba(0,0,0,0.05); line-height: 1.5;}

    .stTextInput > div > div > input { background-color: #F9FAFB !important; color: #111827 !important; border: 1px solid #D1D5DB !important; border-radius: 10px !important; padding: 12px 15px !important; font-size: 16px !important; width: 100%; text-transform: uppercase;}
    .stButton > button { background-color: #10B981 !important; color: white !important; font-weight: 600 !important; font-size: 16px !important; border-radius: 10px !important; border: none !important; height: 49px; transition: all 0.2s ease;}
    .stButton > button:hover { background-color: #059669 !important; box-shadow: 0 4px 8px rgba(16, 185, 129, 0.3); transform: translateY(-1px);}
    .custom-divider { height: 2px; background: linear-gradient(to right, transparent, #E5E7EB, transparent); margin: 30px 0; border-radius: 5px;}
    .info-note-container { background-color: rgba(245, 158, 11, 0.08); border-left: 5px solid #F59E0B; padding: 15px 20px; border-radius: 0 10px 10px 0; margin-bottom: 12px; font-size: 14.5px; color: var(--text-color); line-height: 1.6; }
    .info-note-blue { background-color: rgba(59, 130, 246, 0.08); border-left-color: #3B82F6; margin-bottom: 25px; }
    
    @media (max-width: 768px) {
        .student-card { flex-direction: column; text-align: center; gap: 15px; padding: 25px 20px; }
        .student-card-avatar { width: 90px; height: 90px; font-size: 50px; }
        .student-info-row { justify-content: center; }
        .bdu-logo-container { padding: 25px 12px; }
        .bdu-logo-icon { font-size: 40px; }
        .bdu-logo-title { font-size: 20px; }
    }

    /* ===== OYUN GUŞƏSİ / GAME CORNER (KOMPAKT) ===== */
    .game-corner-header { text-align: center; margin: 28px 0 14px 0; padding: 14px 16px; border-radius: 14px; background: linear-gradient(135deg, #7c3aed 0%, #4f46e5 55%, #2563eb 100%); box-shadow: 0 8px 18px rgba(79,70,229,0.3); }
    .game-corner-title { font-size: 19px; font-weight: 800; color: #ffffff; letter-spacing: 0.3px; margin-bottom: 3px; }
    .game-corner-sub { font-size: 12.5px; color: rgba(255,255,255,0.9); font-weight: 500; }

    .game-blocked-box { display: flex; align-items: center; gap: 14px; background: linear-gradient(135deg, #fee2e2 0%, #fecaca 100%); border: 2px solid #f87171; border-radius: 14px; padding: 16px 18px; margin-bottom: 20px; }
    .game-blocked-icon { font-size: 32px; flex-shrink: 0; }
    .game-blocked-text { color: #991B1B; font-size: 14px; line-height: 1.5; }
    .game-blocked-footer { display: inline-block; margin-top: 4px; font-size: 12.5px; font-weight: 600; color: #B45309; }

    /* Oyun seçim menyusu (kompakt kartlar) */
    .game-menu-card { background: var(--secondary-background-color); border: 1px solid rgba(124,58,237,0.18); border-radius: 14px; padding: 14px 14px 10px 14px; margin-bottom: 8px; box-shadow: 0 3px 10px rgba(0,0,0,0.06); position: relative; overflow: hidden; min-height: 92px; }
    .game-menu-card::before { content: ''; position: absolute; top:0; left:0; width:5px; height:100%; background: linear-gradient(180deg, #7c3aed, #2563eb); }
    .game-menu-card-title { font-size: 14.5px; font-weight: 800; color: var(--text-color); margin-bottom: 3px; line-height: 1.25; }
    .game-menu-card-desc { font-size: 12px; color: #4B5563; font-weight: 500; line-height: 1.3; }

    .game-back-row { margin-bottom: 10px; }

    .game-card { background: var(--secondary-background-color); border: 1px solid rgba(124,58,237,0.18); border-radius: 14px; padding: 14px 16px; margin-bottom: 12px; box-shadow: 0 4px 12px rgba(0,0,0,0.06); position: relative; overflow: hidden; }
    .game-card::before { content: ''; position: absolute; top:0; left:0; width:5px; height:100%; background: linear-gradient(180deg, #7c3aed, #2563eb); }
    .game-card-title { font-size: 16px; font-weight: 800; color: var(--text-color); margin-bottom: 2px; }
    .game-card-desc { font-size: 12.5px; color: #4B5563; margin-bottom: 10px; font-weight: 500; }

    .game-timer-badge { display: inline-flex; align-items: center; gap: 6px; background: rgba(124,58,237,0.12); color: #6D28D9; font-weight: 700; font-size: 12.5px; padding: 5px 12px; border-radius: 18px; border: 1px solid rgba(124,58,237,0.25); margin-bottom: 8px; font-family: monospace; }
    .game-timer-up { background: rgba(239,68,68,0.15) !important; color: #B91C1C !important; border-color: rgba(239,68,68,0.4) !important; animation: blink-red-anim 1s infinite; }

    .game-duration-label { font-size: 13.5px; font-weight: 700; color: var(--text-color); margin-bottom: 8px; }

    .game-question-label { font-size: 12px; font-weight: 700; color: #6D28D9; text-transform: uppercase; letter-spacing: 0.4px; margin-bottom: 6px; }
    .game-question-text { font-size: 15px; font-weight: 700; color: var(--text-color); margin-bottom: 8px; line-height: 1.35; }

    .game-feedback-ok { margin-top: 6px; padding: 7px 14px; border-radius: 8px; background: rgba(16,185,129,0.12); color: #059669; font-weight: 700; font-size: 13px; border: 1px solid rgba(16,185,129,0.3); }
    .game-feedback-bad { margin-top: 6px; padding: 7px 14px; border-radius: 8px; background: rgba(239,68,68,0.1); color: #B91C1C; font-weight: 700; font-size: 13px; border: 1px solid rgba(239,68,68,0.3); }

    .game-result-box { text-align: center; padding: 18px 16px; border-radius: 14px; background: linear-gradient(135deg, #fef3c7 0%, #fde68a 100%); border: 2px solid #f59e0b; margin-bottom: 10px; }
    .game-result-title { font-size: 17px; font-weight: 800; color: #92400E; margin-bottom: 6px; }
    .game-result-score { font-size: 26px; font-weight: 900; color: #B45309; margin-bottom: 4px; font-family: monospace; }
    .game-result-stats { font-size: 12.5px; font-weight: 600; color: #92400E; margin-bottom: 8px; }
    .game-result-msg { font-size: 14px; font-weight: 600; color: #78350F; line-height: 1.4; }

    /* --- Magistr hazırlığı --- */
    .mp-meta { font-size: 12px; font-weight: 700; color: #6D28D9; letter-spacing: 0.3px; margin: 8px 0 6px 0; }
    .mp-qcard { background: var(--secondary-background-color); border: 1px solid rgba(124,58,237,0.18); border-left: 5px solid #7c3aed; border-radius: 12px; padding: 14px 16px; margin: 6px 0 10px 0; font-size: 15px; font-weight: 600; line-height: 1.55; color: var(--text-color); }
    .mp-explain { margin-top: 6px; margin-bottom: 8px; padding: 9px 14px; border-radius: 8px; background: rgba(37,99,235,0.08); border: 1px solid rgba(37,99,235,0.25); color: var(--text-color); font-size: 13px; line-height: 1.5; }
    .mp-note { font-size: 12px; color: #4B5563; line-height: 1.5; margin: 8px 0 12px 0; }
    .mp-subj-row { display: flex; justify-content: space-between; gap: 10px; padding: 8px 12px; border-radius: 8px; background: var(--secondary-background-color); border: 1px solid rgba(124,58,237,0.15); margin-bottom: 6px; font-size: 13px; font-weight: 600; color: var(--text-color); }
    .mp-review-item { padding: 10px 12px; border-radius: 10px; background: var(--secondary-background-color); border: 1px solid rgba(239,68,68,0.25); margin-bottom: 8px; font-size: 13px; line-height: 1.5; color: var(--text-color); }
    .mp-review-q { margin-bottom: 4px; }
    .mp-review-line { font-size: 12.5px; }

    /* ===== TƏLƏBƏ KARTI: 360° ÇEVRİLƏN (FLIP) KART ===== */
    @keyframes sc-quote-cycle {
        0% { opacity: 0; transform: translateY(10px); }
        1.2% { opacity: 1; transform: translateY(0); }
        11.3% { opacity: 1; transform: translateY(0); }
        12.5% { opacity: 0; transform: translateY(-10px); }
        100% { opacity: 0; transform: translateY(-10px); }
    }

    .sc-proverb { margin-top: 4px; font-size: 16px; line-height: 1.55; font-style: italic; color: #e2e8f0; font-weight: 500; }
    .sc-proverb-title { display: block; font-style: normal; font-size: 10.5px; font-weight: 800; letter-spacing: 1.6px; text-transform: uppercase; color: #FBBF24; margin-bottom: 5px; }
    .flip-scene { perspective: 1600px; margin-bottom: 35px; cursor: pointer; outline: none; -webkit-tap-highlight-color: transparent; }
    .flip-scene:focus { outline: none; }
    .flip-inner { position: relative; display: grid; transform-style: preserve-3d; transition: transform .9s cubic-bezier(.4, .1, .2, 1); }
    /* toxunanda / klik edəndə kart bir dəfə (180°) çevrilib arxa üzünü göstərir */
    .flip-scene:focus .flip-inner, .flip-scene:focus-within .flip-inner { transform: rotateY(180deg); }
    .flip-face { grid-area: 1 / 1; display: flex; position: relative; backface-visibility: hidden; -webkit-backface-visibility: hidden; }
    .flip-back { transform: rotateY(180deg); }
    .flip-face .student-card { margin-bottom: 0; flex: 1; min-width: 0; box-sizing: border-box; }
    .flip-hint { position: absolute; top: 14px; left: 22px; z-index: 3; font-size: 11px; font-weight: 800; letter-spacing: 1.5px; color: #fff; opacity: 0.35; pointer-events: none; text-transform: uppercase; transition: opacity .3s; }
    .flip-scene:hover .flip-hint { opacity: 0.75; }

    .student-card-back { justify-content: center; text-align: center; background: linear-gradient(135deg, #064E3B 0%, #0f172a 75%); border: 1px solid rgba(251, 191, 36, 0.28); }
    .student-card-back::before { content: '✦   ✦   ✦'; left: 0; right: 0; top: 14px; text-align: center; font-size: 12px; letter-spacing: 6px; color: #FBBF24; opacity: 0.6; }
    .sc-back-wrap { width: 100%; padding: 20px 4px 2px 4px; display: flex; flex-direction: column; align-items: center; justify-content: center; }
    .sc-tools { display: flex; flex-wrap: wrap; gap: 10px; width: 100%; margin-top: 14px; }
    .sc-tool { flex: 1 1 150px; background: rgba(255,255,255,0.06); border: 1px solid rgba(255,255,255,0.12); border-radius: 14px; padding: 9px 10px; text-align: center; backdrop-filter: blur(2px); }
    .sc-tool-title { font-size: 10px; font-weight: 800; letter-spacing: 1.1px; text-transform: uppercase; color: #FBBF24; margin-bottom: 6px; }
    .sc-tool-text { font-size: 12.5px; line-height: 1.4; color: #e2e8f0; font-weight: 500; }
    .sc-word { font-size: 18px; font-weight: 800; color: #ffffff; margin-bottom: 1px; }
    .sc-breathe { width: 30px; height: 30px; border-radius: 50%; margin: 4px auto 10px auto; background: radial-gradient(circle at 35% 35%, #6ee7b7, #10B981 60%, #047857); box-shadow: 0 0 14px rgba(16,185,129,0.6); animation: sc-breathe 8s ease-in-out infinite; }
    .sc-breathe-label { display: grid; font-size: 12.5px; font-weight: 600; color: #e2e8f0; }
    .sc-breathe-label span { grid-area: 1 / 1; }
    .sc-ph-a { animation: sc-ph-a 8s ease-in-out infinite; }
    .sc-ph-b { animation: sc-ph-b 8s ease-in-out infinite; }
    @keyframes sc-breathe { 0%, 100% { transform: scale(0.8); } 50% { transform: scale(1.35); } }
    @keyframes sc-ph-a { 0%, 42% { opacity: 1; } 50%, 92% { opacity: 0; } 100% { opacity: 1; } }
    @keyframes sc-ph-b { 0%, 42% { opacity: 0; } 50%, 92% { opacity: 1; } 100% { opacity: 0; } }
    .sc-back-hint { margin-top: 12px; padding: 5px 14px; border-radius: 20px; font-size: 11.5px; font-weight: 700; letter-spacing: 0.4px; color: #FDE68A; background: rgba(251,191,36,0.12); border: 1px dashed rgba(251,191,36,0.45); animation: sc-hint-pulse 2.4s ease-in-out infinite; }
    @keyframes sc-hint-pulse { 0%, 100% { opacity: 0.65; transform: translateY(0); } 50% { opacity: 1; transform: translateY(-2px); } }
    .sc-quote-stack { display: grid; width: 100%; }
    .sc-quote { grid-area: 1 / 1; align-self: center; font-size: 18px; font-weight: 700; line-height: 1.5; color: #f8fafc; opacity: 0; animation: sc-quote-cycle 40s linear infinite both; }
    @media (max-width: 768px) {
        .sc-quote { font-size: 15px; }
        .sc-back-wrap { padding-top: 16px; }
        .sc-tools { flex-wrap: nowrap; gap: 6px; margin-top: 10px; }
        .sc-tool { flex: 1 1 0; min-width: 0; padding: 7px 4px; border-radius: 12px; }
        .sc-tool-title { font-size: 8.5px; letter-spacing: 0.3px; margin-bottom: 4px; }
        .sc-tool-text { font-size: 11px; line-height: 1.3; }
        .sc-word { font-size: 14px; word-break: break-word; }
        .sc-breathe { width: 24px; height: 24px; margin: 2px auto 8px auto; }
        .sc-breathe-label { font-size: 11px; }
        .sc-back-hint { margin-top: 10px; font-size: 10.5px; padding: 4px 10px; }
    }
    </style>
""", unsafe_allow_html=True)

# ============================================================
# --- İCRA SƏNƏDLƏRİ (TYUTOR / İCRAÇI PORTALI) ---
# ============================================================
EXEC_PAGE_NAME = "📑 İcra Sənədləri"

# Yalnız parol ilə giriş: parol -> (ad, rol)
EXEC_USERS = {
    "MusaAygun@47":    ("Musayeva Aygün", "tutor"),
    "MusaTurkan@58":   ("Musayeva Türkan", "tutor"),
    "QafuFidan@63":    ("Qafulova Fidan", "tutor"),
    "MehrShovket@72":  ("Mehralıyeva Şövkət", "tutor"),
    "NamaTamara@23":   ("Namazova Tamara", "tutor"),
    "MeherAygun@94":   ("Məhərrəmova Aygün", "tutor"),
    "HamiZumrud@36":   ("Həmidova Zümrüd", "tutor"),
    "AgazNermin@32":   ("Ağazadə Nərmin", "tutor"),
    "2ad3min4":        ("İş icraçısı", "executor"),
}

# Məzuniyyətdə olan tyutorlar -> müvəqqəti əvəzedici tyutor (məzuniyyət müddətində)
# • Məzuniyyətdəki tyutor daxil olanda yalnız məzuniyyət bildirişini görür (siyahı və digər bölmələr göstərilmir).
# • Əvəzedici tyutor öz siyahısı ilə yanaşı, məzuniyyətdəki tyutorun TRANSKRİPT müraciətlərini də görür
#   (hər kartda «Müvəqqəti dəstək» qeydi ilə) və həmin statusları öz müraciətləri kimi dəyişə bilir.
# Məzuniyyət bitəndə aşağıdakı sətirləri silmək (və ya lüğəti boş saxlamaq) kifayətdir.
TUTOR_VACATION_SUBSTITUTES = {
    "Namazova Tamara": "Musayeva Türkan",
    "Həmidova Zümrüd": "Məhərrəmova Aygün",
    "Ağazadə Nərmin": "Qafulova Fidan",
}

def vacation_substitute_of(tutor_name):
    """Tyutor məzuniyyətdədirsə, əvəzedicisinin adını qaytarır; deyilsə None."""
    return TUTOR_VACATION_SUBSTITUTES.get(tutor_name)

def vacationers_covered_by(tutor_name):
    """Bu tyutorun əvəz etdiyi, məzuniyyətdə olan tyutorların siyahısı."""
    return [v for v, s in TUTOR_VACATION_SUBSTITUTES.items() if s == tutor_name]

# Cədvəldə tyutor sütununu tapmaq üçün açar sözlər (başlıqda axtarılır)
TUTOR_COLUMN_HINTS = ["tyutor", "tutor", "kurator"]

STATUS_DEFAULTS = [
    "Müraciətiniz qəbul edildi.",
    "Müraciətiniz yoxlanışdadır.",
    "Müraciətiniz möhürdə.",
    "Müraciətiniz hazırdı.",
]
HANDOVER_WAIT = "Təhvil üçün gözlənilir"
HANDOVER_GIVEN = "Təhvil verildi"
HANDOVER_NONE = "— (təyin edilməyib)"

AZ_WEEKDAYS = ["Bazar ertəsi", "Çərşənbə axşamı", "Çərşənbə", "Cümə axşamı", "Cümə", "Şənbə", "Bazar"]
AZ_WEEKDAYS_SHORT = ["B.e", "Ç.a", "Çər", "C.a", "Cümə", "Şən", "Baz"]
AZ_MONTHS = ["yanvar", "fevral", "mart", "aprel", "may", "iyun", "iyul", "avqust", "sentyabr", "oktyabr", "noyabr", "dekabr"]

# (açar, başlıq, emoji, rəng, qısa ad)
# «hazırdır» statusu iki qrupa bölünür: təhvil gözləyənlər və təhvil verilənlər (bax: exec_group_key)
EXEC_GROUPS = [
    ("qebul", "Müraciətiniz qəbul edildi", "🌟", "#D97706", "Qəbul edildi"),
    ("yoxlan", "Müraciətiniz yoxlanışdadır", "🔎", "#6B7280", "Yoxlanışda"),
    ("mohur", "Müraciətiniz möhürdədir", "🔖", "#EA580C", "Möhürdə"),
    ("hazir_gozlen", "Hazırdır — təhvil gözləyir", "⏳", "#B45309", "Təhvil gözləyir"),
    ("hazir_tehvil", "Hazırdır — təhvil verilib", "🤝", "#059669", "Təhvil verilib"),
    ("legv", "Ləğv edilmiş müraciətlər", "🥀", "#BE123C", "Ləğv edilmiş"),
    ("diger", "Digər statuslar", "🌿", "#2563EB", "Digər"),
]

def classify_status(status_text):
    s = str(status_text).lower()
    if "ləğv" in s or "legv" in s or "отмен" in s or "cancel" in s: return "legv"
    if any(x in s for x in ["hazır", "готов", "ready"]): return "hazir"
    if any(x in s for x in ["möhür", "печать", "seal"]): return "mohur"
    if any(x in s for x in ["yoxlan", "viza", "виза", "visa"]): return "yoxlan"
    if any(x in s for x in ["qəbul", "принят", "accepted"]): return "qebul"
    return "diger"

def handover_state(text):
    s = str(text).lower()
    if s.strip() in ("", "—"): return "none"
    if any(x in s for x in ["verildi", "handed over", "выдано"]): return "given"
    return "wait"

def exec_group_key(r):
    """Panel qrupu: «hazırdır» müraciətlər təhvil vəziyyətinə görə ikiyə bölünür."""
    cls = classify_status(r["status"])
    if cls == "hazir":
        return "hazir_tehvil" if handover_state(r["tehvil"]) == "given" else "hazir_gozlen"
    return cls

def find_tutor_column(df):
    for col in df.columns:
        n = normalize_az(col)
        if any(k in n for k in TUTOR_COLUMN_HINTS): return col
    return None

def tutor_name_matches(cell_value, tutor_name):
    if cell_value is None or (not isinstance(cell_value, str) and pd.isna(cell_value)): return False
    cell_tokens = set(normalize_az(cell_value).split())
    name_tokens = set(normalize_az(tutor_name).split())
    return bool(name_tokens) and name_tokens.issubset(cell_tokens)

# İcraçı yalnız bu açar sözlərdən birini ehtiva edən sənəd növlərini (arayışları) görür
ARAYIS_HINTS = ["arayis", "справк", "certificate"]

def is_arayis_type(tip):
    raw = str(tip).lower()          # kirill (rusca) yazılış üçün
    n = normalize_az(tip)           # 'arayış' / 'ARAYIŞ' / 'arayis' variantları üçün
    return any((h in n) or (h in raw) for h in ARAYIS_HINTS)

def is_transcript_type(tip):
    return any(x in str(tip).lower() for x in ["transkript", "transcript", "транскрипт"])

TRANSCRIPT_KIND_COLS = ["Transkriptin növü", "Transkript növü", "Transkriptin tipi", "Transkript tipi",
                        "Transcript type", "Transcript kind", "Тип транскрипта", "Вид транскрипта"]
_DOC_TYPE_COL_NAMES = ("muraciet", "senedin novu", "muraciet novu")

def _clean_kind(v):
    if v is None or pd.isna(v): return ""
    v = str(v).strip()
    return "" if v in ("", "—", "-", "nan", "None") else v

def get_transcript_kind(row, tip):
    """Transkript müraciətində cədvəldəki 'Transkriptin növü' dəyərini (məs. gerbli möhür / adi möhürlü) qaytarır."""
    if not is_transcript_type(tip): return ""
    tip_s = str(tip).strip()
    # 1) dəqiq sütun adı
    v = _clean_kind(get_column_value(row, TRANSCRIPT_KIND_COLS, default=None))
    if v: return v
    cols = [(c, normalize_az(c)) for c in row.index]
    # 2) adında 'transkript' olan sütun (növ/tip sözü ilə olanlar öncədir; '.1' kimi təkrar adlar da tutulur)
    for need_kind in (True, False):
        for c, n in cols:
            if n in _DOC_TYPE_COL_NAMES: continue
            if not any(k in n for k in ("transkript", "transcript", "транскрипт")): continue
            if need_kind and not any(k in n for k in ("novu", "tip", "type", "вид", "тип")): continue
            v = _clean_kind(row[c])
            if v and v != tip_s: return v
    # 3) adında 'növü/tipi' olan digər sütun (sənəd növü sütunundan başqa)
    for c, n in cols:
        if n in _DOC_TYPE_COL_NAMES or not any(k in n for k in ("novu", "tipi")): continue
        v = _clean_kind(row[c])
        if v and v != tip_s: return v
    # 4) məzmuna görə: hüceyrədə möhür / gerb sözü varsa (sənəd növü sütunu istisna)
    for c, n in cols:
        if n in _DOC_TYPE_COL_NAMES: continue
        v = _clean_kind(row[c])
        nv = normalize_az(v)
        if v and v != tip_s and ("mohur" in nv or "gerb" in nv) and len(v) <= 80: return v
    return ""

def _exec_parse_dt(val):
    if val is None or str(val).strip() in ("", "—") or pd.isna(val): return pd.NaT
    return pd.to_datetime(str(val).replace("Müraciətin qeydə alındığı tarix və saat:", "").strip(), dayfirst=True, errors="coerce")

def update_request_in_sheet(fin, tarix_raw, tip, status=None, handover=None, handover_time=None):
    """Apps Script veb-tətbiqinə 'update' sorğusu göndərir. (ok, error) qaytarır."""
    if not CANCEL_WEBHOOK_URL:
        return False, "Apps Script qoşulmayıb"
    try:
        import requests
        payload = {
            "token": CANCEL_TOKEN,
            "action": "update",
            "fin": str(fin).strip().upper(),
            "date": str(tarix_raw).replace("Müraciətin qeydə alındığı tarix və saat:", "").strip(),
            "type": str(tip).strip(),
        }
        if status is not None: payload["status"] = status
        if handover is not None: payload["handover"] = handover
        if handover_time is not None: payload["handover_time"] = handover_time
        r = requests.post(CANCEL_WEBHOOK_URL, json=payload, timeout=25)
        data = r.json()
        if not data.get("ok"):
            return False, data.get("error", "naməlum xəta")
        if data.get("version") != 2:
            return False, "Apps Script köhnə versiyadır — verilən yeni apps_script.gs kodunu yerləşdirib yenidən Deploy edin"
        return True, ""
    except Exception as e:
        return False, str(e)

def _exec_css():
    st.markdown("""
    <style>
    @keyframes ex-fall { 0% { transform: translateY(-8vh) rotate(0deg); opacity: 0; } 10% { opacity: .75; } 100% { transform: translateY(108vh) rotate(360deg); opacity: 0; } }
    @keyframes ex-sway { 0%,100% { margin-left: 0; } 50% { margin-left: 28px; } }
    @keyframes ex-glow { 0%,100% { box-shadow: 0 10px 30px rgba(236,72,153,.25); } 50% { box-shadow: 0 14px 44px rgba(236,72,153,.5); } }
    .ex-petals { position: fixed; inset: 0; pointer-events: none; z-index: 1; overflow: hidden; }
    .ex-petals span { position: absolute; top: -8vh; animation: ex-fall linear infinite, ex-sway ease-in-out infinite; }

    .ex-hero { background: linear-gradient(135deg, #FDF2F8 0%, #FCE7F3 35%, #EDE9FE 100%); border: 2px solid #F9A8D4; border-radius: 26px; padding: 30px 22px; text-align: center; animation: ex-glow 3.5s infinite ease-in-out; margin-bottom: 18px; position: relative; overflow: hidden; }
    .ex-hero::before { content: '🌸 🌷 🌺 🌼 💐 🪷 🌸 🌷 🌺'; position: absolute; top: 6px; left: 0; right: 0; font-size: 20px; letter-spacing: 6px; opacity: .55; white-space: nowrap; overflow: hidden; }
    .ex-hero::after { content: '🌷 🌼 🌸 🪷 💐 🌺 🌷 🌼 🌸'; position: absolute; bottom: 6px; left: 0; right: 0; font-size: 20px; letter-spacing: 6px; opacity: .55; white-space: nowrap; overflow: hidden; }
    .ex-hero-icon { font-size: 54px; margin-top: 14px; }
    .ex-hero-title { color: #9D174D !important; font-size: 27px; font-weight: 900; margin: 6px 0 4px 0; }
    .ex-hero-sub { color: #A21CAF !important; font-size: 15px; font-weight: 600; margin-bottom: 16px; }

    .ex-datebox { display: flex; gap: 14px; flex-wrap: wrap; justify-content: center; align-items: stretch; margin-bottom: 20px; }
    .ex-today { flex: 1 1 230px; background: linear-gradient(135deg, #EC4899 0%, #A855F7 100%); color: #fff; border-radius: 20px; padding: 18px 20px; text-align: center; box-shadow: 0 10px 24px rgba(168,85,247,.3); }
    .ex-today-day { font-size: 46px; font-weight: 900; line-height: 1; }
    .ex-today-wd { font-size: 20px; font-weight: 800; margin-top: 4px; }
    .ex-today-my { font-size: 14px; opacity: .92; margin-top: 2px; }
    .ex-today-week { display: inline-block; margin-top: 10px; background: rgba(255,255,255,.22); padding: 5px 14px; border-radius: 20px; font-size: 13px; font-weight: 700; }
    .ex-cal { flex: 1 1 280px; background: #FFF; border: 1px solid #FBCFE8; border-radius: 20px; padding: 12px 14px; box-shadow: 0 6px 18px rgba(236,72,153,.12); }
    .ex-cal table { width: 100%; border-collapse: collapse; text-align: center; }
    .ex-cal th { color: #BE185D; font-size: 11.5px; font-weight: 800; padding: 4px 0; }
    .ex-cal td { color: #4C1D95; font-size: 13px; padding: 5px 0; }
    .ex-cal td.ex-td-today { background: linear-gradient(135deg, #EC4899, #A855F7); color: #fff; font-weight: 900; border-radius: 50%; }
    .ex-cal td.ex-td-we { color: #DB2777; }

    .ex-stats { display: flex; gap: 10px; flex-wrap: wrap; margin-bottom: 16px; }
    .ex-stat { flex: 1 1 110px; background: #FFF; border: 1px solid #FBCFE8; border-radius: 16px; padding: 12px; text-align: center; box-shadow: 0 4px 12px rgba(236,72,153,.1); }
    .ex-stat-n { font-size: 26px; font-weight: 900; color: #9D174D; }
    .ex-stat-l { font-size: 12px; font-weight: 700; color: #A21CAF; }

    .ex-group-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 12px 18px; border-radius: 16px; margin: 26px 0 12px 0; color: #fff; font-weight: 800; font-size: 17px; box-shadow: 0 6px 16px rgba(0,0,0,.12); }
    .ex-group-count { background: rgba(255,255,255,.28); padding: 3px 13px; border-radius: 20px; font-size: 14px; }

    .ex-card { background: linear-gradient(135deg, #FFFFFF 0%, #FFF1F8 100%); border: 1px solid #FBCFE8; border-radius: 20px; padding: 18px 18px 14px 18px; color: #3B0764; }
    .ex-card-top { display: flex; align-items: center; gap: 14px; margin-bottom: 12px; }
    .ex-avatar { width: 62px; height: 62px; flex-shrink: 0; border-radius: 50%; background: linear-gradient(135deg, #FBCFE8, #DDD6FE); display: flex; align-items: center; justify-content: center; font-size: 34px; }
    .ex-name { font-size: 19px; font-weight: 800; color: #831843; line-height: 1.2; }
    .ex-fin { font-size: 12.5px; font-weight: 700; color: #A21CAF; letter-spacing: 1px; }
    .ex-chips { display: flex; flex-wrap: wrap; gap: 7px; margin-bottom: 10px; }
    .ex-chip { background: #FDF2F8; border: 1px solid #FBCFE8; color: #701A75; padding: 5px 11px; border-radius: 14px; font-size: 12.5px; font-weight: 600; }
    .ex-doc { background: rgba(168,85,247,.08); border-left: 4px solid #A855F7; border-radius: 0 12px 12px 0; padding: 9px 13px; font-size: 14px; margin-bottom: 8px; color: #4C1D95; }
    .ex-tutor-tag { font-size: 12px; color: #BE185D; font-weight: 700; margin-top: 4px; }
    .ex-empty { text-align: center; padding: 26px; border-radius: 18px; background: #FDF2F8; border: 1px dashed #F9A8D4; color: #9D174D; font-weight: 700; }

    div[data-testid="stAppViewContainer"] .stButton > button,
    div[data-testid="stAppViewContainer"] div[data-testid="stFormSubmitButton"] > button,
    div[data-testid="stAppViewContainer"] .stFormSubmitButton > button { background: linear-gradient(135deg, #EC4899 0%, #A855F7 100%) !important; }
    div[data-testid="stAppViewContainer"] .stButton > button:hover,
    div[data-testid="stAppViewContainer"] div[data-testid="stFormSubmitButton"] > button:hover,
    div[data-testid="stAppViewContainer"] .stFormSubmitButton > button:hover { background: linear-gradient(135deg, #DB2777 0%, #9333EA 100%) !important; box-shadow: 0 4px 12px rgba(168,85,247,.4); }
    </style>
    """, unsafe_allow_html=True)
    petals = ["🌸", "🌷", "🌺", "🌼", "🌹", "🪷", "💮"]
    spans = "".join(
        f'<span style="left:{(i*7+3)%97}%; font-size:{14+(i*5)%14}px; animation-duration:{9+(i*3)%9}s, {3+(i%4)}s; animation-delay:-{(i*2)%11}s, 0s;">{petals[i%len(petals)]}</span>'
        for i in range(16)
    )
    st.markdown(f'<div class="ex-petals">{spans}</div>', unsafe_allow_html=True)

def _exec_week_label(now):
    if now.weekday() >= 5: return "Həftəsonu 🌴"
    base = datetime.date(2026, 9, 14)
    mon_now = now.date() - datetime.timedelta(days=now.weekday())
    weeks = (mon_now - base).days // 7
    return "Üst həftə 🌷" if weeks % 2 == 0 else "Alt həftə 🌼"

def _exec_date_html(now):
    import calendar
    today = now.date()
    cal = calendar.Calendar(firstweekday=0).monthdayscalendar(today.year, today.month)
    head = "".join(f"<th>{d}</th>" for d in AZ_WEEKDAYS_SHORT)
    body = ""
    for week in cal:
        body += "<tr>"
        for i, d in enumerate(week):
            if d == 0: body += "<td></td>"
            elif d == today.day: body += f'<td class="ex-td-today">{d}</td>'
            elif i >= 5: body += f'<td class="ex-td-we">{d}</td>'
            else: body += f"<td>{d}</td>"
        body += "</tr>"
    return f'''
    <div class="ex-datebox">
      <div class="ex-today">
        <div class="ex-today-day">{today.day}</div>
        <div class="ex-today-wd">{AZ_WEEKDAYS[today.weekday()]}</div>
        <div class="ex-today-my">{AZ_MONTHS[today.month-1].capitalize()} {today.year} • {now.strftime("%H:%M")}</div>
        <div class="ex-today-week">{_exec_week_label(now)}</div>
      </div>
      <div class="ex-cal"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>
    </div>'''

@st.cache_resource
def _exec_store():
    """Bütün sessiyalar üçün ortaq yaddaş: gözləyən dəyişikliklər, xətalar, tək işçili yazma növbəsi."""
    import threading
    from concurrent.futures import ThreadPoolExecutor
    return {"ov": {}, "errors": [], "pending": 0, "last_ok": 0.0, "lock": threading.Lock(),
            "pool": ThreadPoolExecutor(max_workers=1)}

def load_data_panel(url):
    """Panel üçün çox qısa müddətli yaddaş (cədvəl dəyişiklikləri tez görünsün)."""
    store = _exec_store()
    c = store.get("df_cache")
    if c and time.time() - c[0] < DATA_TTL_SECONDS and c[1] is not None: return c[1]
    df = load_data(url)
    if df is not None: store["df_cache"] = (time.time(), df)
    return df

# Tyutorun öz dəyişikliyi cədvələ yazılana qədər ekranda dərhal görünür.
# Yazma uğurlu olandan sonra override cəmi bu qədər saniyə saxlanılır (Google CSV-nin gecikməsi üçün).
OVERRIDE_KEEP_AFTER_OK = 40
# Yazma hələ bitməyibsə override ən çox bu qədər saniyə saxlanılır.
OVERRIDE_PENDING_MAX = 180

def _exec_apply_override(item):
    """Cədvəl gec yenilənə bilər; artıq göndərilmiş dəyişikliyi cədvəl çatana qədər göstərir.
    Baş admin cədvəldə əllə dəyişiklik edərsə (cədvəlin dəyəri həm ilkin, həm də bizim dəyərimizdən fərqlidirsə),
    override dərhal ləğv olunur və CƏDVƏLDƏKİ dəyər göstərilir."""
    store = _exec_store()
    k = (item["fin"], item["tarix_raw"], item["tip"])
    now_ts = time.time()
    with store["lock"]:
        o = store["ov"].get(k)
        if not o: return item
        ok_ts = o.get("ok_ts")
        if (ok_ts and now_ts - ok_ts > OVERRIDE_KEEP_AFTER_OK) or (not ok_ts and now_ts - o.get("ts", now_ts) > OVERRIDE_PENDING_MAX):
            store["ov"].pop(k, None); return item

        if o.get("status"):
            sheet_id = _status_ident(item["status"])
            base = o.get("base_status")
            if sheet_id == _status_ident(o["status"]):
                # cədvəl artıq bizim dəyəri göstərir — override lazım deyil
                for kk in ("status", "vaxt", "base_status"): o.pop(kk, None)
            elif base is not None and sheet_id != _status_ident(base):
                # cədvəldə başqa (əl ilə edilmiş) dəyişiklik var — cədvəl üstündür
                for kk in ("status", "vaxt", "base_status"): o.pop(kk, None)
            else:
                item["status"] = o["status"]
                if o.get("vaxt"): item["vaxt"] = o["vaxt"]

        if o.get("handover"):
            sheet_h = handover_state(item["tehvil"])
            base_h = o.get("base_handover")
            if sheet_h == handover_state(o["handover"]):
                for kk in ("handover", "handover_time", "base_handover"): o.pop(kk, None)
            elif base_h is not None and sheet_h != handover_state(base_h):
                for kk in ("handover", "handover_time", "base_handover"): o.pop(kk, None)
            else:
                item["tehvil"] = o["handover"]
                if o.get("handover_time"): item["tehvil_saat"] = o["handover_time"]

        if not o.get("status") and not o.get("handover"): store["ov"].pop(k, None)
    return item

def _exec_submit(r, status, handover, handover_time):
    """Dəyişikliyi ANINDA ekranda göstərir, Google Sheets-ə isə arxa planda (növbə ilə) yazır."""
    store = _exec_store()
    key = (r["fin"], r["tarix_raw"], r["tip"])
    stamp = _now_baku().strftime("%d.%m.%Y %H:%M:%S")
    fin, tarix_raw, tip, name = r["fin"], r["tarix_raw"], r["tip"], r["name"]
    with store["lock"]:
        o = store["ov"].get(key) or {}
        if status:
            if "base_status" not in o: o["base_status"] = r["status"]
            o["status"] = status; o["vaxt"] = stamp
        if handover:
            if "base_handover" not in o: o["base_handover"] = r["tehvil"]
            o["handover"] = handover; o["handover_time"] = handover_time
        o["ts"] = time.time()
        o.pop("ok_ts", None)
        o["n"] = o.get("n", 0) + 1
        store["ov"][key] = o
        store["pending"] += 1

    def job():
        try:
            ok, err = update_request_in_sheet(fin, tarix_raw, tip, status, handover, handover_time)
        except Exception as e:
            ok, err = False, str(e)
        with store["lock"]:
            store["pending"] = max(0, store["pending"] - 1)
            if ok:
                store["last_ok"] = time.time()
                cur = store["ov"].get(key)
                if cur is not None:
                    cur["n"] = max(0, cur.get("n", 1) - 1)
                    if cur["n"] == 0: cur["ok_ts"] = time.time()
                store.pop("df_cache", None)   # növbəti oxunuşda təzə cədvəl götürülsün
                try: _load_data_mark_stale()  # tələbə tərəfində də növbəti təkrarda təzə məlumat (donmadan)
                except Exception: pass
            else:
                store["ov"].pop(key, None)   # uğursuzdursa ekrandakı dəyişiklik geri qaytarılır
                store["errors"].append((name, err, time.time()))
    store["pool"].submit(job)

def _exec_on_status_change(r, wkey, role):
    new_status = st.session_state.get(wkey)
    if not new_status or _status_ident(new_status) == _status_ident(r["status"]): return
    if classify_status(new_status) == "legv": return   # "ləğv" statusunu paneldən heç kim (tyutor da, icraçı da) qoya bilməz
    # «hazırdır» seçiləndə Təhvil dərhal «Təhvil üçün gözlənilir» olur (artıq təhvil verilibsə dəyişmir)
    handover, h_time = None, None
    if classify_status(new_status) == "hazir" and handover_state(r["tehvil"]) != "given":
        handover = HANDOVER_WAIT
        h_time = _now_baku().strftime("%d.%m.%Y %H:%M:%S")
    _exec_submit(r, new_status, handover, h_time)

def _exec_on_give(r, wkey):
    if not st.session_state.get(wkey): return
    if handover_state(r["tehvil"]) == "given" or classify_status(r["status"]) != "hazir": return
    _exec_submit(r, None, HANDOVER_GIVEN, _now_baku().strftime("%d.%m.%Y %H:%M:%S"))

def _exec_collect_rows(df, user_name, role):
    """Rola uyğun sətirləri (tyutor: yalnız öz transkriptləri; icraçı: yalnız arayışlar) qaytarır."""
    fin_column = find_fin_column(df)
    if fin_column is None: return None, None, "FİN kod sütunu tapılmadı"
    tutor_col = find_tutor_column(df) if role == "tutor" else None
    status_col = next((c for c in df.columns if normalize_text(c) in ["müraciətinstatusu", "status"]), None)
    rows = []
    for idx, row in df.iterrows():
        name_val = get_column_value(row, ["Tələbənin S.A.A", "Tam ad", "Ad"])
        if is_fin_invalid_placeholder(name_val): continue
        fin_val = row[fin_column]
        if pd.isna(fin_val) or not str(fin_val).strip(): continue
        tip = str(get_column_value(row, ["Müraciət", "Sənədin növü"])).strip()
        tutor_val = row[tutor_col] if tutor_col is not None else None
        if role == "executor" and not is_arayis_type(tip): continue
        if role == "tutor":
            if not is_transcript_type(tip): continue
            if tutor_col is not None:
                if not tutor_name_matches(tutor_val, user_name): continue
            else:
                if not any(isinstance(v, str) and tutor_name_matches(v, user_name) for v in row.values): continue
        tarix_raw = str(get_column_value(row, ["Müraciət qeydiyyat tarixi:", "Müraciət qeydiyyat tarixi", "Zaman damgası"]))
        status = str(get_column_value(row, ["Müraciətin statusu", "Status"])).strip()
        rows.append({
            "rid": idx, "name": str(name_val), "fin": str(fin_val).strip().upper(), "tip": tip, "status": status,
            "tarix_raw": tarix_raw, "tarix": tarix_raw.replace("Müraciətin qeydə alındığı tarix və saat:", "").strip(),
            "dt": _exec_parse_dt(tarix_raw),
            "ixtisas": get_column_value(row, ["İxtisas"]),
            "seviyye": get_column_value(row, ["Təhsil Səviyyəsi", "Təhsil Səviyyəsi:"]),
            "forma": get_column_value(row, ["Təhsil forması"]),
            "qrup": get_column_value(row, ["Qrup nömrəsi", "İxtisaslaşma", "Qrup"]),
            "kurs": get_column_value(row, ["Kurs", "Kursu", "Tədris ili"]),
            "bolme": get_column_value(row, ["Bölmə", "Sektor", "Tədris dili"]),
            "odenis": get_column_value(row, ["Ödəniş forması", "Dövlət/Ödənişli", "Maliyyələşmə", "Təhsilin əsası"]),
            "yer": get_column_value(row, ["Arayışın təqdim olunacağı yer", "Arayışın təqdim olunacağı yer."]),
            "tr_kind": get_transcript_kind(row, tip),
            "vaxt": get_column_value(row, ["Müraciətin dəyişmə vaxtı", "Müraciətin dəyişmə vaxtı:"]),
            "tehvil": str(get_column_value(row, ["Təhvil", "Sənədin təhvil statusu"])),
            "tehvil_saat": get_column_value(row, ["Təhvil saatı", "Təhvil vaxtı", "Təhvil tarixi"]),
            "tutor": (str(tutor_val).strip() if tutor_col is not None and pd.notna(tutor_val) else ""),
        })
        rows[-1] = _exec_apply_override(rows[-1])
    return rows, status_col, tutor_col

def _exec_substitute_rows(df, user_name, role, own_rows):
    """Əvəzedici tyutor üçün: məzuniyyətdəki tyutorların transkript müraciətləri (cari statuslarla, override-larla).
    Əvəzedicinin öz sətirləri ilə üst-üstə düşən müraciətlər təkrarlanmır."""
    if role != "tutor": return []
    seen = {(r["fin"], r["tarix_raw"], r["tip"]) for r in own_rows}
    out = []
    for vac in vacationers_covered_by(user_name):
        vac_rows, _s, _t = _exec_collect_rows(df, vac, "tutor")
        for vr in (vac_rows or []):
            key = (vr["fin"], vr["tarix_raw"], vr["tip"])
            if key in seen: continue
            seen.add(key)
            vr["temp_for"] = vac
            out.append(vr)
    return out

def _exec_render_card(r, status_options, key_prefix, role):
    ad_l = r["name"].lower()
    avatar = "👨‍🎓" if ("oğlu" in ad_l or "oglu" in ad_l) else ("👩‍🎓" if ("qızı" in ad_l or "qizi" in ad_l) else "🧑‍🎓")
    chips = "".join(f'<span class="ex-chip">{lbl} {val}</span>' for lbl, val in [
        ("🎯", r["ixtisas"]), ("📚", f'{r["seviyye"]} ({r["forma"]})'), ("👥", r["qrup"]),
        ("📅", f'{r["kurs"]}-cü kurs' if str(r["kurs"]).strip().isdigit() else r["kurs"]),
        ("🏛️", r["bolme"]), ("🪙", r["odenis"]),
    ] if str(val).strip() not in ("", "—", "— (—)"))
    yer_html = f'<div class="ex-doc">🏢 <b>Təqdim olunacaq yer:</b> {r["yer"]}</div>' if (r["yer"] != "—" and not is_transcript_type(r["tip"])) else ""
    vaxt_html = f'<div class="time-badge" style="margin-bottom:6px;">🔄 {r["vaxt"]}</div>' if r["vaxt"] != "—" else ""
    tr_kind_html = f'<div class="ex-doc">📑 <b>Transkriptin növü:</b> {r["tr_kind"]}</div>' if r.get("tr_kind") else ""
    tutor_html = f'<div class="ex-tutor-tag">🌸 Tyutor: {r["tutor"]}</div>' if (role == "executor" and r["tutor"]) else ""
    # Əvəzedici tyutor: məzuniyyətdəki həmkarının müraciətidirsə «Müvəqqəti dəstək» qeydi göstərilir
    temp_html = (f'<div style="display:inline-block;margin-top:6px;padding:3px 10px;border-radius:999px;background:#FEF3C7;border:1px solid #F59E0B;color:#92400E !important;font-size:12px;font-weight:700;">🔁 Müvəqqəti dəstək · {r["temp_for"]} üçün</div>') if r.get("temp_for") else ""
    th_state = handover_state(r["tehvil"])
    th_html = ""
    if th_state == "given":
        th_html = f'<div class="badge-given-combined">🤝 <b>{HANDOVER_GIVEN}</b>' + (f' <span style="opacity:.6;margin:0 4px;">|</span> 🕒 {r["tehvil_saat"]}' if r["tehvil_saat"] != "—" else "") + '</div>'
    elif th_state == "wait":
        th_html = f'<div class="handover-badge badge-waiting" style="margin-top:6px;">⏳ {HANDOVER_WAIT}</div>'

    with st.container(border=True):
        st.markdown(f'''
        <div class="ex-card">
          <div class="ex-card-top"><div class="ex-avatar">{avatar}</div>
            <div><div class="ex-name">{r["name"]}</div><div class="ex-fin">FİN: {r["fin"]}</div>{tutor_html}{temp_html}</div></div>
          <div class="ex-chips">{chips}</div>
          <div class="ex-doc">📄 <b>Sənədin növü:</b> {r["tip"]}</div>
          {tr_kind_html}
          <div class="ex-doc" style="border-left-color:#EC4899;">📅 <b>Müraciət tarixi:</b> {r["tarix"]}</div>
          {yer_html}
          <div class="status-row" style="margin-top:10px;">{get_status_badge_html(r["status"])} {vaxt_html}</div>
          {th_html}
        </div>''', unsafe_allow_html=True)

        given_now = (th_state == "given")
        no_cancel = True   # tyutor da, icraçı da "ləğv" statusunu seçə bilməz (ləğvi yalnız tələbənin özü edir)
        cur_key = _status_ident(r["status"])
        s_opts = list(status_options)
        cur_match = next((o for o in s_opts if _status_ident(o) == cur_key), None)
        cur_is_cancelled = classify_status(r["status"]) == "legv"
        if no_cancel:
            # "Ləğv" statusu seçim siyahısından çıxarılır (mövcud ləğv statusu yalnız göstərilir, dəyişdirilə bilməz)
            s_opts = [o for o in s_opts if classify_status(o) != "legv" or o == cur_match]
        if cur_match is None and r["status"] not in ("", "—"):
            s_opts.append(r["status"]); cur_match = r["status"]
        s_idx = s_opts.index(cur_match) if cur_match in s_opts else 0

        # Açarda cari status/təhvil vəziyyəti var: vəziyyət dəyişəndə seçim özü təzələnir
        safe = re.sub(r"[^a-z0-9]", "", cur_key)
        wk_st, wk_th = f"{key_prefix}_st_{safe}", f"{key_prefix}_th_{th_state}"
        c1, c2 = st.columns(2)
        with c1:
            st.selectbox("📌 Müraciətin statusu", s_opts, index=s_idx, key=wk_st,
                         disabled=(no_cancel and cur_is_cancelled),
                         on_change=_exec_on_status_change, args=(r, wk_st, role))
        with c2:
            st.markdown('<div style="font-size:14px; margin-bottom:10px;">🤝 Təhvil statusu</div>', unsafe_allow_html=True)
            can_give = (not given_now) and classify_status(r["status"]) == "hazir"
            st.checkbox(HANDOVER_GIVEN, value=given_now, disabled=not can_give, key=wk_th,
                        help="Yalnız müraciət «hazırdır» statusunda olanda aktivdir",
                        on_change=_exec_on_give, args=(r, wk_th))

def render_tutor_dino(user_name):
    """Yalnız tyutorlar üçün: açıq bənövşəyi Dino oyunu (xanıma müraciətlə)."""
    import json
    first = user_name.split()[-1] if user_name.split() else user_name
    html = TUTOR_DINO_HTML.replace("__NAME__", json.dumps(first))
    with st.expander("🦖 Fasilə üçün: Bənövşəyi Dino", expanded=True):
        components.html(html, height=372)

TUTOR_DINO_HTML = """
<div id="wrap" style="font-family:Segoe UI,Arial,sans-serif;background:linear-gradient(135deg,#FAF5FF,#F3E8FF 45%,#E9D5FF);border:2px solid #C4B5FD;border-radius:20px;padding:12px;text-align:center;">
  <div id="hello" style="color:#6D28D9;font-weight:800;font-size:16px;margin-bottom:6px;"></div>
  <canvas id="c" width="600" height="200" tabindex="0" style="width:100%;max-width:640px;border-radius:14px;border:1px solid #DDD6FE;touch-action:manipulation;cursor:pointer;outline:none;"></canvas>
  <div style="display:flex;gap:10px;justify-content:center;margin-top:8px;">
    <button id="bj" tabindex="-1" style="flex:1;max-width:190px;padding:9px 0;border:none;border-radius:12px;background:linear-gradient(135deg,#A78BFA,#8B5CF6);color:#fff;font-weight:800;font-size:14px;cursor:pointer;">⬆️ Tullan</button>
    <button id="bd" tabindex="-1" style="flex:1;max-width:190px;padding:9px 0;border:none;border-radius:12px;background:linear-gradient(135deg,#8B5CF6,#A78BFA);color:#fff;font-weight:800;font-size:14px;cursor:pointer;">⬇️ Əyil</button>
  </div>
  <div style="color:#7C3AED;font-size:12.5px;font-weight:600;margin-top:7px;line-height:1.5;">
    <b>Space</b> / <b>↑</b> — tullan (basılı saxlasanız daha hündür) &nbsp;•&nbsp; <b>↓</b> — əyil (quşların altından keç)<br>
    🌸 çiçəkləri topla (+25) &nbsp;•&nbsp; Klaviatura işləməsə, oyunun üzərinə bir dəfə klikləyin
  </div>
</div>
<script>
const NAME = __NAME__;
const $ = id => document.getElementById(id);
$('hello').textContent = NAME + " xanım, işin arasında kiçik bir fasilə edək? 💕";
const cv = $('c'), ctx = cv.getContext('2d');
const W = 600, H = 200, G = 165, DX = 56, CELL = 4;
const SPR = [
"......#####...",
".....#######..",
".....##.#####.",
".....#########",
".....#####....",
"#...######....",
"#..#######.#..",
"##.#########..",
"#############.",
".###########..",
"..#########...",
"...#######...."];
const LEG1 = ["...##...##....", "...##........."];
const LEG2 = ["...##...##....", "........##...."];
const CACT = "🌵", BOOKS = "📚";
const PRAISE = [
  " xanım, əla gedirsiniz! 🌸", " xanım, sizə əhsən! 💐", " xanım, bu dino sizin kimi çevikdir! 🌷",
  " xanım, transkriptlər də belə sürətlə həll olunur! 📚✨", " xanım, siz möhtəşəmsiniz! 💖", " xanım, rekord yaxınlaşır! 🏆",
  " xanım, çəhrayı dino sizinlə fəxr edir! 🦖💗"
];
const SAD = [
  " xanım, eybi yox, bir də cəhd edək! 💕", " xanım, kaktus bu dəfə qalib gəldi 🌵😄",
  " xanım, dino bir az yorulub, amma siz yox! 🌸", " xanım, bir fincan çay içib yenə davam edək? ☕💗",
  " xanım, quş çox fırıldaqçı idi, razısınız? 🐦😅"
];
let clouds = [{x:100,y:30},{x:330,y:55},{x:520,y:25}];
let state='idle', y=0, vy=0, obs=[], floaters=[], score=0, best=0, run=0, last=0;
let holdJump=false, ducking=false, sinceSpawn=0, nextGap=300, msg='', msgT=0, nextMilestone=100, lvl=1, overAt=0, speed=290;

function pick(a){ return a[Math.floor(Math.random()*a.length)]; }
function theme(){
  return (lvl % 2 === 0)
    ? {bg:'#2E1065', ground:'#C4B5FD', text:'#DDD6FE', dino:'#C4B5FD', cloud:0.25}
    : {bg:'#FAF5FF', ground:'#A78BFA', text:'#6D28D9', dino:'#A78BFA', cloud:0.5};
}
function reset(){ y=0; vy=0; obs=[]; floaters=[]; score=0; run=0; sinceSpawn=0; nextGap=320; msg=''; msgT=0; nextMilestone=100; lvl=1; speed=290; }
function start(){ reset(); state='play'; last=performance.now(); requestAnimationFrame(loop); }
function jump(){
  if (state === 'idle') { start(); return; }
  if (state === 'over') { if (performance.now() - overAt > 450) start(); return; }
  if (y === 0){ vy = 680; }
}

function spawn(){
  const r = Math.random();
  const birds = score > 200 && r < 0.30;
  if (birds){
    const high = Math.random() < 0.5;
    obs.push({kind:'bird', x:W+10, w:30, h:24, yb: high ? 30 : 16});
  } else {
    const n = 1 + (Math.random() < 0.30 + lvl*0.06 ? 1 : 0) + (Math.random() < 0.10 + lvl*0.05 ? 1 : 0);
    if (Math.random() < 0.25) obs.push({kind:'books', x:W+10, w:30, h:30, yb:0, n:1});
    else obs.push({kind:'cactus', x:W+10, w:26*n, h:30, yb:0, n:n});
  }
  if (Math.random() < 0.30) floaters.push({kind:'flower', x:W+10+nextGap*0.5, w:24, h:24, yb:55+Math.random()*45});
}

function overlap(a, b){ return a.l < b.r && a.r > b.l && a.t < b.b && a.b > b.t; }

function dinoBox(){
  const duck = ducking && y === 0;
  const w = duck ? 50 : 36, h = duck ? 24 : 46;
  return {l:DX+8, r:DX+8+w, b:G-y, t:G-y-h};
}
function objBox(o){
  const b = G - o.yb;
  return {l:o.x+4, r:o.x+o.w-4, b:b, t:b-o.h+5};
}

function drawDino(th){
  const duck = ducking && y === 0;
  const legs = (y > 0) ? LEG1 : ((Math.floor(run/5) % 2) ? LEG1 : LEG2);
  const rows = SPR.concat(legs), H0 = rows.length * CELL;
  ctx.save();
  ctx.translate(DX, G - y);
  ctx.scale(duck ? 1.25 : 1, duck ? 0.5 : 1);
  ctx.fillStyle = th.dino;
  rows.forEach((row, ry) => { for (let cx = 0; cx < row.length; cx++) if (row[cx] === '#') ctx.fillRect(cx*CELL, -H0 + ry*CELL, CELL, CELL); });
  ctx.fillStyle = '#fff'; ctx.fillRect(8*CELL, -H0 + 2*CELL, CELL, CELL);
  ctx.fillStyle = '#4C1D95'; ctx.fillRect(8*CELL+1, -H0 + 2*CELL+1, CELL-2, CELL-2);
  ctx.fillStyle = '#EDE9FE'; ctx.fillRect(10*CELL, -H0 + 3*CELL, CELL, CELL);
  ctx.font = '14px serif'; ctx.textAlign = 'left'; ctx.fillText('🌸', 3*CELL, -H0 + 2*CELL);
  ctx.restore();
}

function draw(){
  const th = theme();
  ctx.fillStyle = th.bg; ctx.fillRect(0, 0, W, H);
  ctx.textAlign = 'left';
  ctx.font = '26px serif'; ctx.globalAlpha = th.cloud;
  clouds.forEach(c => ctx.fillText(lvl % 2 === 0 ? '🌙' : '☁️', c.x, c.y));
  ctx.globalAlpha = 1;
  ctx.strokeStyle = th.ground; ctx.lineWidth = 2;
  ctx.beginPath(); ctx.moveTo(0, G+2); ctx.lineTo(W, G+2); ctx.stroke();
  ctx.font = '28px serif';
  obs.forEach(o => {
    const by = G - o.yb;
    if (o.kind === 'cactus') { for (let i = 0; i < o.n; i++) ctx.fillText(CACT, o.x + i*26, by); }
    else if (o.kind === 'books') ctx.fillText(BOOKS, o.x, by);
    else ctx.fillText((Math.floor(run/8) % 2) ? '🐦' : '🕊️', o.x, by);
  });
  ctx.font = '24px serif';
  floaters.forEach(f => ctx.fillText('🌸', f.x, G - f.yb));
  drawDino(th);
  ctx.fillStyle = th.text; ctx.font = 'bold 15px Segoe UI, Arial'; ctx.textAlign = 'right';
  ctx.fillText('Səviyyə ' + lvl + '   Xal: ' + Math.floor(score) + '   Rekord: ' + Math.floor(best), W - 12, 24);
  ctx.textAlign = 'center';
  if (state === 'idle'){
    ctx.font = 'bold 18px Segoe UI, Arial'; ctx.fillText('Başlamaq üçün toxunun və ya Space basın 🌷', W/2, 90);
  } else if (state === 'over'){
    ctx.font = 'bold 19px Segoe UI, Arial'; ctx.fillText(msg, W/2, 78);
    ctx.font = '15px Segoe UI, Arial'; ctx.fillText('Yenidən oynamaq üçün toxunun 🔄', W/2, 106);
  } else if (msgT > 0){
    ctx.font = 'bold 16px Segoe UI, Arial'; ctx.globalAlpha = Math.min(1, msgT);
    ctx.fillText(msg, W/2, 58); ctx.globalAlpha = 1;
  }
  ctx.textAlign = 'left';
}

function loop(now){
  if (state !== 'play'){ draw(); return; }
  const dt = Math.min(0.04, (now - last)/1000); last = now;
  speed = Math.min(720, 290 + score * 0.55);
  score += dt * speed / 38; run++;
  if (y > 0 || vy > 0){
    let g = 2000;
    if (vy > 0 && !holdJump) g = 4200;      // qısa tullanma
    if (ducking && y > 0) g = 6500;         // havada tez düşmə
    vy -= g*dt; y += vy*dt;
    if (y <= 0){ y = 0; vy = 0; }
  }
  sinceSpawn += speed*dt;
  if (sinceSpawn >= nextGap){
    sinceSpawn = 0;
    nextGap = 250 + speed*0.42 + Math.random() * Math.max(120, 300 - lvl*22);
    spawn();
  }
  obs.forEach(o => o.x -= speed * (o.kind === 'bird' ? 1.12 : 1) * dt);
  floaters.forEach(f => f.x -= speed*dt);
  obs = obs.filter(o => o.x > -90);
  clouds.forEach(c => { c.x -= 18*dt; if (c.x < -40) c.x = W + 20; });
  const db = dinoBox();
  for (const o of obs){
    if (overlap(db, objBox(o))){ state = 'over'; overAt = performance.now(); best = Math.max(best, score); msg = NAME + pick(SAD); draw(); return; }
  }
  floaters = floaters.filter(f => {
    if (overlap(db, {l:f.x, r:f.x+f.w, b:G-f.yb, t:G-f.yb-f.h})){ score += 25; msg = '+25 🌸'; msgT = 0.8; return false; }
    return f.x > -40;
  });
  const newLvl = Math.floor(score / 300) + 1;
  if (score >= nextMilestone){
    msg = (newLvl > lvl ? 'Səviyyə ' + newLvl + '! ' : '') + NAME + pick(PRAISE); msgT = 2.4;
    while (nextMilestone <= score) nextMilestone += 100;
  }
  lvl = newLvl;
  if (msgT > 0) msgT -= dt;
  draw();
  requestAnimationFrame(loop);
}

// ---- idarəetmə ----
function frameAlive(){ try { return !window.frameElement || window.frameElement.isConnected; } catch(e){ return true; } }
function frameVisible(){
  try { const r = window.frameElement.getBoundingClientRect(), vh = window.parent.innerHeight; return r.bottom > 80 && r.top < vh - 80; }
  catch(e){ return true; }
}
function onDown(e, fromParent){
  if (!frameAlive()) return;
  const k = e.code;
  const isJ = (k === 'Space' || k === 'ArrowUp' || k === 'KeyW');
  const isD = (k === 'ArrowDown' || k === 'KeyS');
  if (!isJ && !isD) return;
  if (fromParent){
    const a = window.parent.document.activeElement, tag = a ? a.tagName : '';
    if (/INPUT|TEXTAREA|SELECT|BUTTON/.test(tag) || (a && a.isContentEditable)) return;
    if (!frameVisible()) return;
    if (k !== 'Space' && state !== 'play') return;
    if (k === 'KeyW' || k === 'KeyS') return;
  }
  e.preventDefault();
  if (isJ){ if (!e.repeat){ holdJump = true; jump(); } }
  else { ducking = true; }
}
function onUp(e){
  const k = e.code;
  if (k === 'Space' || k === 'ArrowUp' || k === 'KeyW') holdJump = false;
  if (k === 'ArrowDown' || k === 'KeyS') ducking = false;
}
window.addEventListener('keydown', e => onDown(e, false));
window.addEventListener('keyup', onUp);
try {
  const pd = window.parent.document, pdn = e => onDown(e, true);
  pd.addEventListener('keydown', pdn); pd.addEventListener('keyup', onUp);
  window.addEventListener('pagehide', () => { pd.removeEventListener('keydown', pdn); pd.removeEventListener('keyup', onUp); });
} catch(e) {}

function focusGame(){ try { window.focus(); cv.focus({preventScroll:true}); } catch(e){} }
cv.addEventListener('pointerdown', e => { e.preventDefault(); focusGame(); holdJump = true; jump(); });
cv.addEventListener('pointerup', () => { holdJump = false; });
cv.addEventListener('pointerenter', focusGame);
$('wrap').addEventListener('pointerenter', focusGame);
const bj = $('bj'), bd = $('bd');
bj.addEventListener('pointerdown', e => { e.preventDefault(); holdJump = true; jump(); });
['pointerup','pointerleave','pointercancel'].forEach(ev => { bj.addEventListener(ev, () => { holdJump = false; }); bd.addEventListener(ev, () => { ducking = false; }); });
bd.addEventListener('pointerdown', e => { e.preventDefault(); ducking = true; });
focusGame();
draw();
</script>
"""

def _status_ident(status_text):
    """Statusun mənaya görə eyniləşdirici açarı: 'hazırdır.' və 'hazırdı.' eyni sayılır."""
    cls = classify_status(status_text)
    return cls if cls != "diger" else "diger:" + normalize_az(status_text)

def _nav_scroll(target):
    """target: səhifədəki element id-si və ya '__top__' (yuxarı). Yalnız düymə klikləndikdə çağırılır."""
    if target == "__top__":
        body = ("d.querySelectorAll('[data-testid=stAppViewContainer],[data-testid=stMain],section.main')"
                ".forEach(function(e){e.scrollTo({top:0,behavior:'smooth'});});"
                "window.parent.scrollTo({top:0,behavior:'smooth'});")
    else:
        body = ("var el=d.getElementById('" + target + "');"
                "if(el){el.scrollIntoView({behavior:'smooth',block:'start'});}")
    components.html("<script>(function(){try{var d=window.parent.document;"
                    "setTimeout(function(){" + body + "},150);}catch(e){}})();</script>", height=0)

def _exec_toggle_group(key):
    grp = st.session_state.setdefault("exec_open_groups", set())
    if key in grp: grp.discard(key)
    else: grp.add(key)

def _fragment(**kw):
    frag = getattr(st, "fragment", None) or getattr(st, "experimental_fragment", None)
    if frag is None: return lambda f: f
    def deco(f):
        try: return frag(**kw)(f)
        except TypeError: return frag(f)
    return deco

@_fragment(run_every=2)
def _exec_watcher():
    """Kiçik status xətti: yazılır / yazıldı / xəta. Yalnız özünü yeniləyir."""
    import time
    store = _exec_store()
    with store["lock"]:
        store["errors"] = [e for e in store["errors"] if time.time() - e[2] < 25]
        errs, pending, last_ok = list(store["errors"]), store["pending"], store["last_ok"]
    if pending > 0: st.caption("⏳ Google Sheets-ə yazılır…")
    elif time.time() - last_ok < 6: st.caption("✅ Google Sheets-ə yazıldı")
    for name, err, _t in errs:
        st.error(f"❌ {name}: yadda saxlamaq mümkün olmadı — {err}")
    if errs and max(e[2] for e in errs) > st.session_state.get("exec_err_seen", 0):
        st.session_state["exec_err_seen"] = max(e[2] for e in errs)
        st.rerun()   # geri qaytarılmış vəziyyəti siyahıda göstər

@_fragment(run_every=LIVE_REFRESH_SECONDS)
def _exec_list_fragment(user_name, role, q):
    """Siyahı ayrıca fragment-dir: klik yalnız bu hissəni yeniləyir, bütün səhifəni yox.
    Həmçinin hər LIVE_REFRESH_SECONDS saniyədən bir özü yenilənir — baş admin cədvəldə
    status dəyişəndə tyutor səhifəni yeniləmədən görür."""
    df = load_data_panel(SHEET_URL)
    if df is None or df.empty:
        st.error("Məlumat cədvəlini yükləmək mümkün olmadı.")
        return
    # Əvəzedici tyutor öz transkript müraciətlərini görür (arayışları icraçı idarə edir)
    covered = vacationers_covered_by(user_name) if role == "tutor" else []
    rows, status_col, tutor_col = _exec_collect_rows(df, user_name, role)
    if rows is None:
        st.error(f"Xəta: {tutor_col}")
        return
    if role == "tutor" and tutor_col is None:
        st.caption("ℹ️ Cədvəldə ayrıca tyutor sütunu tapılmadı — tyutorun adı sətirlərin içində axtarılır.")
    st.caption(f"🔄 Cədvəldən avtomatik yenilənir (hər {LIVE_REFRESH_SECONDS} san.) • son yoxlama: {_now_baku().strftime('%H:%M:%S')}")

    # Əvəzedici tyutor: məzuniyyətdəki tyutorların transkript müraciətləri öz siyahısına əlavə olunur
    if covered:
        rows = rows + _exec_substitute_rows(df, user_name, role, rows)
        _pl = len(covered) > 1
        st.info("🔁 Müvəqqəti dəstək: " + ", ".join(covered)
                + (" məzuniyyətdədirlər." if _pl else " məzuniyyətdədir.")
                + (" Onların" if _pl else " Onun")
                + " transkript müraciətləri də sizin siyahınıza əlavə olunub; statuslarını siz də eyni qaydada dəyişə bilərsiniz.")

    if q:
        qn = normalize_az(q)
        rows = [r for r in rows if qn in normalize_az(r["name"]) or qn in normalize_az(r["fin"])]

    # Status variantları: 4 əsas status cədvəlin öz yazılışı ilə (dropdown-a uyğun) + cədvəldəki digər (məs. ləğv) statuslar
    status_options, seen = [], set()
    for d in STATUS_DEFAULTS:
        status_options.append(d); seen.add(_status_ident(d))
    if status_col:
        for txt in df[status_col].dropna().astype(str).str.strip().unique():
            if not txt or txt == "—": continue
            ident = _status_ident(txt)
            if ident not in seen:
                seen.add(ident); status_options.append(txt)

    grouped = {g[0]: [] for g in EXEC_GROUPS}
    for r in rows: grouped[exec_group_key(r)].append(r)

    stats_html = f'<div class="ex-stat"><div class="ex-stat-n">{len(rows)}</div><div class="ex-stat-l">Ümumi</div></div>'
    for key, title, emoji, _c, short in EXEC_GROUPS:
        if key == "diger" and not grouped[key]: continue
        stats_html += f'<div class="ex-stat"><div class="ex-stat-n">{len(grouped[key])}</div><div class="ex-stat-l">{emoji} {short}</div></div>'
    st.markdown(f'<div class="ex-stats">{stats_html}</div>', unsafe_allow_html=True)

    if not rows:
        st.markdown('<div class="ex-empty">🌼 Hazırda göstəriləcək müraciət yoxdur.</div>', unsafe_allow_html=True)
        return

    if "exec_open_groups" not in st.session_state:
        st.session_state.exec_open_groups = ({g[0] for g in EXEC_GROUPS} if covered else {"hazir_gozlen"})   # ilk açılışda «təhvil gözləyənlər» açıq olur
    if st.button("⬆ Yuxarı", key="exec_top_btn"):
        st.session_state.exec_scroll_to = "__top__"
    st.markdown('<div style="margin:6px 0 4px 0; font-weight:700; color:#9D174D;">👇 Müraciətlərə baxmaq üçün statusun üzərinə klikləyin:</div>', unsafe_allow_html=True)
    st.markdown("""<style>
    [class*="st-key-exec_grp_"] { position: sticky; top: 4px; z-index: 300; background: #ffffff; padding: 4px 0 6px 0; }
    .st-key-exec_grp_hazir_gozlen, .st-key-exec_grp_hazir_tehvil { box-shadow: 0 6px 14px rgba(0,0,0,.06); }
    .st-key-exec_top_btn { position: fixed !important; right: 14px; top: 50% !important; bottom: auto !important; transform: translateY(-50%); z-index: 9999; width: auto !important; }
    .st-key-exec_top_btn button { width: auto !important; border-radius: 999px !important; padding: 10px 18px !important;
        background: #0F766E !important; color: #ffffff !important; border: none !important; box-shadow: 0 6px 18px rgba(0,0,0,.25) !important; }
    </style>""", unsafe_allow_html=True)
    for key, title, emoji, _color, _short in EXEC_GROUPS:
        items = grouped[key]
        if not items: continue
        # ən köhnədən ən təzəyə
        items.sort(key=lambda r: (pd.isna(r["dt"]), r["dt"] if pd.notna(r["dt"]) else pd.Timestamp.max))
        # Axtarış aktivdirsə, tapılan nəticələr gizli qalmasın deyə qruplar avtomatik açılır
        is_open = (key in st.session_state.exec_open_groups) or bool(q)
        with st.container():   # hər qrup öz bloku: başlıq yalnız öz kartları boyunca donur
            st.button(f'{"▼" if is_open else "▶"}  {emoji} {title}  ({len(items)})', key=f"exec_grp_{key}",
                      on_click=_exec_toggle_group, args=(key,), use_container_width=True)
            if is_open:
                for r in items:
                    _exec_render_card(r, status_options, f"ex_{r['rid']}", role)
    _sc = st.session_state.pop("exec_scroll_to", None)
    if _sc: _nav_scroll(_sc)

# ============================================================
# --- BAYRAM TƏBRİKLƏRİ (Müəllimlər günü — tyutorlar; Azərbaycan bayramları — tələbələr) ---
# Mövcud məntiqə toxunmur: yalnız giriş edildikdən sonra təbrik kartı göstərilir.
# ============================================================
# TEST üçün: bayram günü olmasa belə təbriki görmək istəsəniz, bura tarix yazın, məs: datetime.date(2026, 10, 5)
# Canlı rejimdə mütləq None olaraq qalmalıdır.
HOLIDAY_PREVIEW_DATE = None

def _holiday_today():
    return HOLIDAY_PREVIEW_DATE or _now_baku().date()

# Dinə bağlı bayramlar hər il dəyişir (qəməri təqvim) — hər ilin tarixlərini Qafqaz Müsəlmanları İdarəsi / Prezident Fərmanı
# elan etdikdən sonra bu cədvəldə yoxlayıb dəqiqləşdirin. Format: {il: {bayram: [(ay, gün), ...]}}
RELIGIOUS_HOLIDAYS = {
    2026: {"ramazan": [(3, 20), (3, 21)], "qurban": [(5, 27), (5, 28)]},
    2027: {"ramazan": [(3, 9), (3, 10)],  "qurban": [(5, 16), (5, 17)]},
    2028: {"ramazan": [(2, 26), (2, 27)], "qurban": [(5, 5), (5, 6)]},
    2029: {"ramazan": [(2, 14), (2, 15)], "qurban": [(4, 24), (4, 25)]},
    2030: {"ramazan": [(2, 4), (2, 5)],   "qurban": [(4, 13), (4, 14)]},
}

# Hər bayram: id, tarix aralıqları (ay, gün, ay, gün), emoji, rənglər (açıq, tünd), mətnlər (başlıq, mesaj)
HOLIDAYS = [
    {"id": "teachers", "ranges": [(10, 5, 10, 5)], "emoji": "🍎", "c1": "#F59E0B", "c2": "#B45309", "tone": "fest",
     "AZE": ("5 Oktyabr — Müəllimlər Günü", "Müəllimlərinizi təbrik etməyi unutmayın — onlar sizin yolunuza işıq saçanlardır! 💡💐"),
     "EN": ("October 5 — Teachers' Day", "Don't forget to congratulate your teachers — they are the ones who light your way! 💡💐"),
     "RU": ("5 октября — День учителя", "Не забудьте поздравить своих преподавателей — они освещают ваш путь! 💡💐")},
    {"id": "knowledge", "ranges": [(9, 1, 9, 1)], "emoji": "📚", "c1": "#3B82F6", "c2": "#1D4ED8", "tone": "fest",
     "AZE": ("1 Sentyabr — Bilik Günü", "Yeni dərs ili mübarək! Bilik yolunda uğurlar, parlaq nəticələr və yaddaqalan tələbəlik illəri arzulayırıq!"),
     "EN": ("September 1 — Knowledge Day", "Happy new academic year! We wish you success, bright results and unforgettable student years!"),
     "RU": ("1 сентября — День знаний", "С началом нового учебного года! Желаем успехов, ярких результатов и незабываемых студенческих лет!")},
    {"id": "newyear", "ranges": [(1, 1, 1, 2)], "emoji": "🎄", "c1": "#10B981", "c2": "#B91C1C", "tone": "fest",
     "AZE": ("Yeni il bayramınız mübarək!", "Yeni ildə arzularınızın çin olmasını, sağlamlıq, xoşbəxtlik və təhsildə yeni uğurlar arzulayırıq! 🎆"),
     "EN": ("Happy New Year!", "We wish all your dreams come true in the new year, with health, happiness and new academic success! 🎆"),
     "RU": ("С Новым годом!", "Желаем, чтобы в новом году сбылись все ваши мечты, крепкого здоровья, счастья и новых успехов в учёбе! 🎆")},
    {"id": "womens", "ranges": [(3, 8, 3, 8)], "emoji": "🌷", "c1": "#EC4899", "c2": "#BE185D", "tone": "fest",
     "AZE": ("8 Mart — Beynəlxalq Qadınlar Günü", "Bütün qadınları və qızları bu gözəl bayram münasibətilə ürəkdən təbrik edirik! Həmişə gülərüz, sağlam və xoşbəxt olun! 💐"),
     "EN": ("March 8 — International Women's Day", "Heartfelt congratulations to all women and girls on this beautiful holiday! May you always be happy, healthy and smiling! 💐"),
     "RU": ("8 марта — Международный женский день", "Сердечно поздравляем всех женщин и девушек с этим прекрасным праздником! Будьте всегда здоровы, счастливы и улыбчивы! 💐")},
    {"id": "novruz", "ranges": [(3, 20, 3, 24)], "emoji": "🌱", "c1": "#22C55E", "c2": "#CA8A04", "tone": "fest",
     "AZE": ("Novruz bayramınız mübarək!", "Yazın gəlişi, təbiətin oyanışı mübarək! Süfrəniz bol, evinizə bərəkət, ailənizə sevinc gəlsin! 🔥🥮"),
     "EN": ("Happy Novruz!", "Happy arrival of spring and the awakening of nature! May your table be abundant and your home full of joy! 🔥🥮"),
     "RU": ("С праздником Новруз!", "С приходом весны и пробуждением природы! Пусть ваш стол будет изобильным, а дом наполнится радостью! 🔥🥮")},
    {"id": "victory_may", "ranges": [(5, 9, 5, 9)], "emoji": "🕊️", "c1": "#EF4444", "c2": "#7F1D1D", "tone": "fest",
     "AZE": ("9 May — Faşizm üzərində Qələbə Günü", "Dünyanın azadlığı uğrunda canından keçənlərin xatirəsini ehtiramla yad edir, bütün veteranlarımızı təbrik edirik! 🌹"),
     "EN": ("May 9 — Victory Day over Fascism", "We honor the memory of those who gave their lives for the world's freedom and congratulate all our veterans! 🌹"),
     "RU": ("9 мая — День Победы над фашизмом", "Чтим память тех, кто отдал жизнь за свободу мира, и поздравляем всех ветеранов! 🌹")},
    {"id": "independence", "ranges": [(5, 28, 5, 28)], "emoji": "🇦🇿", "c1": "#0EA5E9", "c2": "#15803D", "tone": "fest",
     "AZE": ("28 May — Müstəqillik Günü", "Azərbaycan Xalq Cümhuriyyətinin yaranması münasibətilə bayramınız mübarək! Müstəqilliyimiz əbədi olsun! 🇦🇿"),
     "EN": ("May 28 — Independence Day", "Happy Independence Day on the anniversary of the Azerbaijan Democratic Republic! Long live our independence! 🇦🇿"),
     "RU": ("28 мая — День независимости", "С Днём независимости — годовщиной образования Азербайджанской Демократической Республики! Да здравствует наша независимость! 🇦🇿")},
    {"id": "salvation", "ranges": [(6, 15, 6, 15)], "emoji": "🇦🇿", "c1": "#0EA5E9", "c2": "#B91C1C", "tone": "fest",
     "AZE": ("15 İyun — Milli Qurtuluş Günü", "Milli Qurtuluş Günü münasibətilə bütün xalqımızı təbrik edir, ölkəmizə əmin-amanlıq arzulayırıq! 🇦🇿"),
     "EN": ("June 15 — National Salvation Day", "Congratulations to our entire nation on National Salvation Day! We wish our country peace and prosperity! 🇦🇿"),
     "RU": ("15 июня — День национального спасения", "Поздравляем весь наш народ с Днём национального спасения! Желаем нашей стране мира и процветания! 🇦🇿")},
    {"id": "armed", "ranges": [(6, 26, 6, 26)], "emoji": "🎖️", "c1": "#16A34A", "c2": "#1E3A8A", "tone": "fest",
     "AZE": ("26 İyun — Silahlı Qüvvələr Günü", "Torpaqlarımızın keşiyində duran şanlı Ordumuzun bütün əsgər və zabitlərini bayram münasibətilə təbrik edirik! 🎖️"),
     "EN": ("June 26 — Armed Forces Day", "Congratulations to all soldiers and officers of our glorious Army who guard our land! 🎖️"),
     "RU": ("26 июня — День Вооружённых сил", "Поздравляем всех солдат и офицеров нашей славной Армии, стоящих на страже наших земель! 🎖️")},
    {"id": "restoration", "ranges": [(10, 18, 10, 18)], "emoji": "🇦🇿", "c1": "#0EA5E9", "c2": "#DC2626", "tone": "fest",
     "AZE": ("18 Oktyabr — Dövlət Müstəqilliyinin Bərpa Günü", "Müstəqilliyimizin bərpası günü mübarək! Azərbaycan həmişə var olsun! 🇦🇿"),
     "EN": ("October 18 — Independence Restoration Day", "Happy Day of Restoration of State Independence! Long live Azerbaijan! 🇦🇿"),
     "RU": ("18 октября — День восстановления государственной независимости", "С Днём восстановления государственной независимости! Да здравствует Азербайджан! 🇦🇿")},
    {"id": "victory_nov", "ranges": [(11, 8, 11, 8)], "emoji": "🏆", "c1": "#DC2626", "c2": "#1D4ED8", "tone": "fest",
     "AZE": ("8 Noyabr — Zəfər Günü", "Şanlı Zəfərimizin ildönümü mübarək! Qəhrəman şəhidlərimizin ruhu şad, qazilərimizin canı sağ olsun! 🇦🇿"),
     "EN": ("November 8 — Victory Day", "Happy anniversary of our glorious Victory! Eternal glory to our martyrs and good health to our veterans! 🇦🇿"),
     "RU": ("8 ноября — День Победы", "С годовщиной нашей славной Победы! Вечная память героям-шехидам и крепкого здоровья нашим ветеранам! 🇦🇿")},
    {"id": "flag", "ranges": [(11, 9, 11, 9)], "emoji": "🇦🇿", "c1": "#0EA5E9", "c2": "#16A34A", "tone": "fest",
     "AZE": ("9 Noyabr — Dövlət Bayrağı Günü", "Üçrəngli bayrağımız həmişə yüksəklərdə dalğalansın! Dövlət Bayrağı Günü mübarək! 🇦🇿"),
     "EN": ("November 9 — State Flag Day", "May our tricolor flag always wave high! Happy State Flag Day! 🇦🇿"),
     "RU": ("9 ноября — День государственного флага", "Пусть наш трёхцветный флаг всегда гордо развевается! С Днём государственного флага! 🇦🇿")},
    {"id": "constitution", "ranges": [(11, 12, 11, 12)], "emoji": "📜", "c1": "#6366F1", "c2": "#1E40AF", "tone": "fest",
     "AZE": ("12 Noyabr — Konstitusiya Günü", "Konstitusiya Günü münasibətilə sizi təbrik edirik! Qanunun aliliyi və hüquqlarımızın qorunması naminə! ⚖️"),
     "EN": ("November 12 — Constitution Day", "Congratulations on Constitution Day! For the rule of law and the protection of our rights! ⚖️"),
     "RU": ("12 ноября — День Конституции", "Поздравляем вас с Днём Конституции! Во имя верховенства закона и защиты наших прав! ⚖️")},
    {"id": "revival", "ranges": [(11, 17, 11, 17)], "emoji": "🔥", "c1": "#F97316", "c2": "#B91C1C", "tone": "fest",
     "AZE": ("17 Noyabr — Milli Dirçəliş Günü", "Milli Dirçəliş Günü mübarək! Milli birliyimiz və qürurumuz daim yaşasın! 🇦🇿"),
     "EN": ("November 17 — National Revival Day", "Happy National Revival Day! May our national unity and pride live forever! 🇦🇿"),
     "RU": ("17 ноября — День национального возрождения", "С Днём национального возрождения! Да живут вечно наше национальное единство и гордость! 🇦🇿")},
    {"id": "solidarity", "ranges": [(12, 31, 12, 31)], "emoji": "🤝", "c1": "#8B5CF6", "c2": "#0EA5E9", "tone": "fest",
     "AZE": ("31 Dekabr — Dünya Azərbaycanlılarının Həmrəyliyi Günü", "Harada yaşamasından asılı olmayaraq bütün azərbaycanlıları bayram münasibətilə təbrik edir, yeni ilin şad və uğurlu olmasını arzulayırıq! 🎉"),
     "EN": ("December 31 — World Azerbaijanis Solidarity Day", "We congratulate all Azerbaijanis wherever they live, and wish you a joyful and successful new year! 🎉"),
     "RU": ("31 декабря — День солидарности азербайджанцев мира", "Поздравляем всех азербайджанцев, где бы они ни жили, и желаем радостного и успешного нового года! 🎉")},
    # --- Dinə bağlı bayramlar (tarixləri RELIGIOUS_HOLIDAYS cədvəlindən gəlir) ---
    {"id": "ramazan", "religious": True, "emoji": "🌙", "c1": "#7C3AED", "c2": "#0F766E", "tone": "fest",
     "AZE": ("Ramazan bayramınız mübarək!", "Dualarınız qəbul, orucunuz qəbul olsun! Ailənizə sağlamlıq, evinizə bərəkət və xoşbəxtlik arzulayırıq! 🌙"),
     "EN": ("Happy Ramadan Bayram (Eid al-Fitr)!", "May your prayers and fasting be accepted! We wish your family health, abundance and happiness! 🌙"),
     "RU": ("С праздником Рамазан байрамы!", "Пусть ваши молитвы и пост будут приняты! Желаем вашей семье здоровья, достатка и счастья! 🌙")},
    {"id": "qurban", "religious": True, "emoji": "🐑", "c1": "#0D9488", "c2": "#92400E", "tone": "fest",
     "AZE": ("Qurban bayramınız mübarək!", "Qurban bayramı xeyirli, bərəkətli olsun! Dualarınız qəbul, evinizə sülh və səfa gəlsin! 🕌"),
     "EN": ("Happy Qurban Bayram (Eid al-Adha)!", "May this Qurban Bayram be blessed and abundant! May your prayers be accepted and peace fill your home! 🕌"),
     "RU": ("С праздником Гурбан байрамы!", "Пусть Гурбан байрамы будет благословенным и щедрым! Пусть ваши молитвы будут услышаны, а в дом придёт мир! 🕌")},
]

_HOLIDAY_GREET = {"AZE": "✨ {name}, bu gün əlamətdar gündür! ✨", "EN": "✨ {name}, today is a special day! ✨", "RU": "✨ {name}, сегодня особенный день! ✨"}

def get_active_holidays(today=None):
    """Bu gün düşən bayramların siyahısını qaytarır (adətən 0 və ya 1 ədəd)."""
    today = today or _holiday_today()
    md = (today.month, today.day)
    active = []
    for h in HOLIDAYS:
        if h.get("religious"):
            days = RELIGIOUS_HOLIDAYS.get(today.year, {}).get(h["id"], [])
            if md in days:
                active.append(h)
            continue
        for (m1, d1, m2, d2) in h["ranges"]:
            if (m1, d1) <= md <= (m2, d2):
                active.append(h)
                break
    return active

def _holiday_css():
    st.markdown("""<style>
@keyframes hol-pop { 0% { transform: scale(.9); opacity: 0; } 100% { transform: scale(1); opacity: 1; } }
@keyframes hol-float { 0%, 100% { transform: translateY(0) rotate(-8deg); } 50% { transform: translateY(-9px) rotate(8deg); } }
@keyframes hol-shine { from { background-position: 0% 50%; } to { background-position: 200% 50%; } }
.hol-card { position: relative; overflow: hidden; border-radius: 22px; padding: 22px 18px 20px 18px; margin: 14px 0 16px 0; text-align: center; color: #FFFFFF !important; animation: hol-pop .6s ease both; box-shadow: 0 14px 32px rgba(0,0,0,.22); }
.hol-card * { color: #FFFFFF !important; }
.hol-fl { position: absolute; line-height: 1; opacity: .85; pointer-events: none; animation: hol-float 4.6s ease-in-out infinite; }
.hol-emoji { position: relative; z-index: 2; font-size: 46px; line-height: 1.1; }
.hol-hi { position: relative; z-index: 2; font-size: 13px; font-weight: 700; letter-spacing: .4px; opacity: .95; margin-top: 4px; }
.hol-title { position: relative; z-index: 2; font-size: clamp(19px, 5vw, 26px); font-weight: 900; line-height: 1.25; margin: 6px 0 8px 0; text-shadow: 0 2px 8px rgba(0,0,0,.25); }
.hol-msg { position: relative; z-index: 2; font-size: 14.5px; font-weight: 600; line-height: 1.55; max-width: 560px; margin: 0 auto; }
</style>""", unsafe_allow_html=True)

def render_holiday_greeting(lang, name=None, greet_override=None, skip_ids=(), thanks_key=None):
    """Bayram təbrik kartı. Tələbə portalında (name ilə) və tyutor portalında (greet_override ilə) istifadə olunur."""
    active = [h for h in get_active_holidays() if h["id"] not in skip_ids]
    if not active:
        return
    lang = lang if lang in ("AZE", "EN", "RU") else "AZE"
    _holiday_css()
    for h in active:
        title, msg = h[lang]
        bg = f"linear-gradient(135deg, {h['c1']} 0%, {h['c2']} 100%)"
        floaters = "".join(
            f'<span class="hol-fl" style="{pos} font-size:{sz}px; animation-delay:{dl}s;">{h["emoji"]}</span>'
            for pos, sz, dl in [("top:8px; left:12px;", 28, 0), ("top:14px; right:14px;", 30, -1.3),
                                ("bottom:10px; left:16px;", 24, -2.4), ("bottom:8px; right:18px;", 28, -3.3)]
        )
        greet = ""
        if greet_override:
            greet = f'<div class="hol-hi">{greet_override}</div>'
        elif name:
            greet = f'<div class="hol-hi">{_HOLIDAY_GREET[lang].format(name=name)}</div>'
        st.markdown(
            f'<div class="hol-card" style="background: {bg};">{floaters}'
            f'<div class="hol-emoji">{h["emoji"]}</div>{greet}'
            f'<div class="hol-title">{title}</div>'
            f'<div class="hol-msg">{msg}</div></div>',
            unsafe_allow_html=True)
    if thanks_key:
        if st.button("🎈 Təşəkkür edirik, bayramınız mübarək!", key=thanks_key, use_container_width=True):
            st.balloons()

# ------------------------------------------------------------
# --- AZƏRBAYCAN XALÇA NAXIŞI (zərif, şəffaf SVG) ---
# Yaşıl banner, tyutor giriş kartı və bayram kartlarının arxasına/kənarına əlavə olunur.
# ------------------------------------------------------------
def _az_tile_uri(kind, color, opacity):
    import base64
    if kind == "carpet":   # romb-medalyon + buta (xalça motivi), 48x48
        svg = (f"<svg xmlns='http://www.w3.org/2000/svg' width='48' height='48' viewBox='0 0 48 48'>"
               f"<g opacity='{opacity}'><g fill='none' stroke='{color}' stroke-width='1.1'>"
               "<path d='M24 2 L46 24 L24 46 L2 24 Z'/><path d='M24 9 L39 24 L24 39 L9 24 Z'/>"
               "<path d='M0 0h5v5H0zM43 0h5v5h-5zM0 43h5v5H0zM43 43h5v5h-5z'/>"
               "<path d='M24 15 C31 17 32 26 24 32 C18 27 19 20 24 15 Z'/></g>"
               f"<g fill='{color}'><circle cx='24' cy='24' r='1.8'/><circle cx='24' cy='2' r='1.3'/><circle cx='24' cy='46' r='1.3'/>"
               "<circle cx='2' cy='24' r='1.3'/><circle cx='46' cy='24' r='1.3'/></g></g></svg>")
    else:                  # kilim haşiyəsi (zigzaq + rombçuqlar), 32x14
        svg = (f"<svg xmlns='http://www.w3.org/2000/svg' width='32' height='14' viewBox='0 0 32 14'>"
               f"<g opacity='{opacity}'><g fill='none' stroke='{color}' stroke-width='1.2'>"
               "<path d='M0 7 L8 1 L16 7 L24 1 L32 7'/><path d='M0 7 L8 13 L16 7 L24 13 L32 7'/></g>"
               f"<g fill='{color}'><path d='M8 5 L10 7 L8 9 L6 7Z'/><path d='M24 5 L26 7 L24 9 L22 7Z'/></g></g></svg>")
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode("ascii")

def _az_skyline_uri(color, opacity):
    """Bakı siluetinin (Qız Qalası, Heydər Əliyev Mərkəzi, Alov Qüllələri) tək rəngli SVG-si. 900x120."""
    def rect(x, w, h): return f"M{x} 114 V{114 - h} H{x + w} V114 Z"
    left = "".join(rect(x, w, h) for x, w, h in [(8, 12, 8), (24, 14, 14), (42, 12, 10), (58, 16, 22), (78, 12, 16), (94, 18, 26), (116, 12, 18), (130, 16, 30)])
    right = "".join(rect(x, w, h) for x, w, h in [(754, 16, 30), (774, 12, 18), (790, 18, 26), (812, 12, 16), (830, 16, 22), (850, 12, 10), (866, 14, 14), (884, 12, 8)])
    center = (
        # köhnə şəhər binaları
        "M6 94 V80 H22 V94 Z M26 94 V70 H40 V94 Z M44 94 V84 H62 V94 Z M66 94 V74 H80 V94 Z M84 94 V86 H104 V94 Z M108 94 V78 H122 V94 Z M126 94 V88 H142 V94 Z "
        # Qız Qalası
        "M158 94 L161 46 H191 L194 94 Z M157 46 V41 H195 V46 Z M163 41 V31 H189 V41 Z M165 31 L176 21 L187 31 Z M194 94 V58 L203 64 V94 Z "
        # Heydər Əliyev Mərkəzi (dalğavari)
        "M222 94 C230 76 248 72 264 68 C288 62 304 52 322 42 C336 34 348 40 352 54 C356 68 364 84 372 94 Z "
        # Alov Qüllələri
        "M398 94 L400 44 C401 28 410 16 416 4 C423 18 428 32 428 48 L430 94 Z "
        "M434 94 L435 56 C436 42 442 32 448 20 C454 32 458 44 458 58 L460 94 Z "
        "M464 94 L465 66 C466 54 471 46 476 36 C481 46 484 56 484 68 L486 94 Z "
        # sağ tərəf: binalar, minarə, günbəz
        "M494 94 V80 H508 V94 Z M512 94 V68 H524 V94 Z M533 94 V52 H536 V94 Z M531 52 L534.5 42 L538 52 Z "
        "M546 94 V82 H576 V94 Z M548 82 C550 70 574 70 576 82 Z M584 94 V84 H600 V94 Z"
    )
    svg = (f"<svg xmlns='http://www.w3.org/2000/svg' width='900' height='120' viewBox='0 0 900 120'>"
           f"<g fill='{color}' opacity='{opacity}'><path d='M0 114 H900 V120 H0 Z'/><path d='{left}'/><path d='{right}'/>"
           f"<g transform='translate(150 20)'><path d='{center}'/></g></g></svg>")
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode("ascii")

def _az_ornament_css():
    """Yalnız görünüş: mövcud məntiqə toxunmur. Naxış mətnin arxasında qalır (z-index:-1), kliklərə mane olmur.
    sky verilibsə, bannerin alt kənarında Bakı siluetini (Qız Qalası, Heydər Əliyev Mərkəzi, Alov Qüllələri) göstərir."""
    def layer(sel, color, o_bg, o_edge, sky=None):
        a = _az_tile_uri("carpet", color, o_bg)
        b = _az_tile_uri("kilim", color, o_edge)
        bg = f"url('{b}') repeat-x left top / 32px 14px, url('{b}') repeat-x left bottom / 32px 14px"
        if sky:
            sky_hex, sky_op, sky_rgba, pad_d, pad_m = sky
            c = _az_skyline_uri(sky_hex, sky_op)
            bg = (f"url('{c}') no-repeat center bottom 12px / min(100%, 560px) auto, "
                  f"linear-gradient({sky_rgba}, {sky_rgba}) no-repeat left bottom 12px / 100% 5px, " + bg)
        out = (f"{sel} {{ position: relative; overflow: hidden; isolation: isolate; }}\n"
               f"{sel}::before {{ content: ''; position: absolute; inset: 0; z-index: -1; pointer-events: none; background-image: url('{a}'); background-size: 48px 48px; }}\n"
               f"{sel}::after {{ content: ''; position: absolute; inset: 0; z-index: -1; pointer-events: none; background: {bg}; }}\n")
        if sky:
            out += (f"{sel} {{ padding-bottom: {pad_d}px !important; }}\n"
                    f"@media (max-width: 560px) {{ {sel} {{ padding-bottom: {pad_m}px !important; }} }}\n")
        return out
    css = (layer(".bdu-logo-container", "#FFFFFF", 0.13, 0.38, ("#022C22", 0.55, "rgba(2,44,34,.55)", 104, 74)) +
           layer(".ex-paper", "#6D28D9", 0.10, 0.30, ("#4C1D95", 0.22, "rgba(76,29,149,.22)", 100, 74)) +
           layer(".ex-bloom", "#7C3AED", 0.09, 0.26, ("#5B21B6", 0.28, "rgba(91,33,182,.28)", 100, 74)) +
           layer(".hol-card", "#FFFFFF", 0.20, 0.45) +
           layer(".td-card", "#FDE68A", 0.22, 0.55))
    st.markdown(f"<style>\n{css}</style>", unsafe_allow_html=True)

# ------------------------------------------------------------
# --- AÇILIŞ EKRANI (SPLASH): BDU 35 illik fakültə loqosu xaricdən içəriyə doğru nazik xətlərlə "çəkilir", sonra mərkəzdən açılaraq şəkil olduğu kimi tam görünür; altında 35 illik şüar yazısı (sessiya başına bir dəfə) ---
# Loqo şəkli (Bmi_35.jpeg, kənar zolaqları kəsilmiş, 760 px) və ondan çıxarılmış kontur xətləri bu faylın içində saxlanılır, ayrıca fayl lazım deyil.
_SPL_IMG_B64 = """
/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAQDAwMDAgQDAwMEBAQFBgoGBgUFBgwICQcKDgwPDg4MDQ0PERYTDxAVEQ0NExoTFRcYGRkZDxIbHRsYHRYYGRj/2wBDAQQEBAYFBgsGBgsYEA0QGBgYGBgYGBgYGBgYGBgYGBgYGBgYGBgYGBgY
GBgYGBgYGBgYGBgYGBgYGBgYGBgYGBj/wAARCAL1AvgDASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkK
FhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEB
AQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOE
hYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwD78ooooAKUHFJRQApNJRRQAUUUUAGKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiii
gBc8UlFFABRRRRYAoooosAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFAB3oNFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAKDxSGiigAooooAKKKKACiiigAooooAKKKK
ACiiigAooooAKKKKAAjjNFH1opWAKKKKYBRRRQACg9aKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKUHFJQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUU
UAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFHOaKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAFB60UUAFFFFAAelFB6UUAFGTRRQAUUUUAFFFFABSk5pKKAFPSkoooAKKKKACiiigAooooAKKKKACiiigAoooo
AKKKKACiiigAooooAKKKKACiiigAooooAKKKKAClBpKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAOaKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigA
ooooAKKKKACiiigAPSig9KKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKBxQAUUUUAKcUlFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUuOM0lABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFA
BRRRQAUUUUAFFFFABRRRQAUUUUABooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKAA9KKD0ooAKKKB1oAKKD1ooAKKKKACiiigAooooAKKUYpKACiiigAooooAKKKKACiiigAooooAKKKKA
CiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKUdaY0iIu5mAHqTisi98W+GtNB+2a7p8RHVTOufyzSbS3Y0m9jaJ4pK4mX4r+DEYrBfTXbdhbwO+fxxiqZ+KMcxP2DwxrVyO37oKP51m60F1LVOT6HoVFedf8Jz4wum22HgO5A7NP
Jt/pUn9s/E2UZj8OadD/ANdJSf61P1iAeyZ6DRXnwvPiiwybbRoz7t/9elM3xQIyZdCX6n/69L6xEfs33PQKK88F18UV6voT+wbH9aUan8UF66ZpE2P7swH9af1iIeyfc9Corz8eIfiNEMzeELeb/rjcL/jSnx54ltx/pvgPUgB1MRD/AMqf
t4C9lI7+ivP0+KumxnGoaLrFnjqZLckCtG1+J3gu6wBrEcLH+GZSh/UU1Wg+onTkuh19FZ1nr2jX6B7PU7SYH+7KM1oBlIyCCPatE09iWrC0UcdzRTEFFFFABRRRQAUUUUAFFFFABRRRQAUUUmR60ALRSZHrS0AFFFFABRRRQAUUUUAFFFFA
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
miinYXUUH2pM+1FFIYE5ooopMD//2Q==
""".replace("\n", "").strip()

_SPL_PATHS = """
<path class="spl-p" d="M477 488l-8 8l-19 15l-25 16l-32 15l-22 7l-26 6l-25 3l-34 0l-35 -5l26 5l49 1l29 -4l24 -6l24 -9l28 -15l27 -19z" style="--L:493;--d:0.30s;--t:1.37s"/><path clas
s="spl-p" d="M260 442l0 38l3 7l5 5l9 4l24 0l1 1l10 -1l7 -3l1 1l-2 2l1 1l9 0l10 -3l7 -7l2 -5l0 -40l-1 -1l-4 0l-2 2l0 15l-1 1l1 19l-3 7l-5 4l-7 -1l7 -12l1 -5l-1 -11l-7 -12l-6 -5l-9 -
2l0 6l6 3l5 5l3 6l1 9l-4 11l-5 5l-4 2l-2 -1l1 -2l-4 -6l1 -38l-5 -1l-3 2l0 39l1 3l4 4l-1 1l-19 0l-1 -1l1 -1l8 0l3 -5l-1 -11l-7 -7l3 -7l0 -5l-2 -5l-7 -6l-11 -1l1 6l6 1l5 5l0 5l-4 4l-
8 1l0 5l12 2l4 4l2 5l-4 9l-6 2l-3 -1l-7 -8l0 -40l-7 0z" style="--L:721;--d:0.53s;--t:1.48s"/><path class="spl-p" d="M264 292l10 -24l4 -4l6 -1l1 2l-5 5l1 5l8 1l11 -7l4 1l35 21l2 2l0
 3l-5 2l-16 -10l-2 0l12 8l4 5l-3 3l-3 0l-9 -6l-4 -1l9 6l2 3l-3 3l-4 0l-7 -4l2 3l0 3l-2 2l-4 0l-2 -2l1 -9l-4 -4l-4 1l-4 -5l-8 1l-3 -3l-6 1l-4 -3l-3 0l-5 4z" style="--L:303;--d:1.04s
;--t:1.29s"/><path class="spl-p" d="M546 258l4 37l-1 32l-5 34l-7 24l-18 40l-14 22l-16 20l-22 22l-21 17l-26 16l-33 15l-27 8l-40 6l-31 0l-19 -2l-33 -6l28 7l17 2l14 0l1 1l31 -1l27 -4l
26 -7l35 -15l23 -14l27 -21l18 -18l25 -31l12 -19l15 -32l10 -34l4 -28l0 -45z" style="--L:1007;--d:0.42s;--t:1.60s"/><path class="spl-p" d="M526 252l4 17l3 23l-1 44l-5 28l5 -24l2 -39l
-1 -1l-1 -22z" style="--L:229;--d:0.35s;--t:1.25s"/><path class="spl-p" d="M375 186l10 9l7 13l1 13l-4 12l-5 7l-11 10l-19 3l-17 6l-4 4l-4 0l-1 -1l3 -3l12 -6l16 -12l6 -6l10 -14l2 -6l
-1 -15l-4 -8l-12 -10l5 -1z" style="--L:253;--d:0.75s;--t:1.26s"/><path class="spl-p" d="M355 188l-13 -11l-10 -5l-10 -2l7 8l0 2l-2 1l-13 -13l-7 -1l-1 1l0 32l-2 2l-2 -2l0 -32l-8 0l-1
0 10l-9 17l-1 5l3 3l-4 1l-2 4l-3 18l0 9l1 1l33 0l1 -2l2 0l2 2l32 0l1 -7l-4 -25l-4 1l-2 -2l5 -4l-1 -1l2 -2l2 2l3 0l12 -7z" style="--L:385;--d:0.71s;--t:1.32s"/><path class="spl-p" d
="M375 209l0 7l-3 2l-7 -17l-7 -10l-8 7l-11 5l4 15l1 18l15 0l1 1l-2 3l-14 0l0 9l-2 2l-3 -1l1 -10l-33 0l-2 14l-3 -2l0 -12l-33 0l-1 1l1 16l-2 1l-2 -2l-1 -16l-15 0l-1 1l-1 -1l-7 1l-4 -
1l1 12l-3 3l-2 -1l-2 -10l0 -18l3 -13l6 -13l6 -9l13 -13l7 -5l18 -8l15 -3l17 0l11 2l11 4l12 7l10 9l10 13z" style="--L:566;--d:0.78s;--t:1.41s"/><path class="spl-p" d="M246 153l-27 14
l-24 18l-23 25l-18 30l-10 28l-5 28l1 36l3 16l7 22l12 24l16 22l25 24l19 13l14 7l0 -30l2 -5l5 -5l6 -2l21 0l1 1l91 0l4 2l5 6l1 34l20 -10l23 -17l23 -24l12 -17l10 -19l8 -21l6 -31l-1 -37
l-4 -19l-6 -18l-14 -28l-18 -24l-28 -25l-30 -17l-23 -8l-27 -5l-37 1l-19 4z" style="--L:1120;--d:1.05s;--t:1.60s"/><path class="spl-p" d="M246 144l18 -6l18 -4l17 -2l20 0l27 4l32 11l1
7 9l19 13l25 24l17 23l12 23l6 15l8 34l1 30l-4 27l-11 33l-9 17l-14 20l-23 24l-25 19l-30 15l-2 -1l0 -42l-4 -4l-112 -1l-4 2l-2 3l0 40l-2 2l-12 -5l-16 -9l-14 -10l-25 -23l-15 -19l-10 -1
7l-8 -18l-9 -33l-2 -34l4 -30l11 -34l8 -16l11 -17l22 -25l25 -20l17 -10z" style="--L:1190;--d:1.07s;--t:1.60s"/><path class="spl-p" d="M256 135l-34 14l-25 16l-26 24l-10 12l-13 20l-8 
16l-10 28l-5 28l0 35l6 32l12 30l6 11l16 22l13 14l16 14l26 17l27 12l1 -1l0 -46l2 -2l108 0l2 3l0 46l2 0l29 -12l30 -20l20 -19l11 -13l19 -31l11 -29l6 -34l-1 -37l-6 -27l-13 -32l-12 -20l
-9 -12l-26 -26l-28 -19l-36 -15l-28 -6l-13 0l-1 -1l-26 1z" style="--L:1234;--d:1.06s;--t:1.60s"/><path class="spl-p" d="M196 94l-30 17l-32 26l-27 31l-16 25l-8 16l-9 23l-8 31l-4 33l0
 28l4 33l10 36l16 35l14 22l23 28l29 26l34 21l24 11l3 0l-28 -13l-30 -19l-16 -13l-21 -21l-13 -16l-20 -31l-14 -31l-9 -31l-5 -38l1 -40l7 -39l12 -34l13 -25l19 -27l24 -25l21 -17z" style=
"--L:1124;--d:0.43s;--t:1.60s"/><path class="spl-p" d="M328 86l8 0l20 4l25 7l13 5l36 19l-21 -13l-28 -12l-35 -9z" style="--L:220;--d:0.35s;--t:1.25s"/><path class="spl-p" d="M291 86
l-8 0l-29 5l-29 9l-31 15l-33 23l-22 21l-22 28l-18 33l-10 28l-2 13l8 -28l15 -32l12 -19l13 -17l24 -24l30 -22l34 -17l37 -12l16 -3z" style="--L:579;--d:0.39s;--t:1.41s"/><path class="s
pl-p" d="M442 80l-6 9l1 3l3 -5l8 -6l5 0l6 5l-1 10l-14 12l1 1l6 -1l7 4l3 5l0 9l-1 4l-9 8l-10 -1l-7 -9l-1 1l1 6l6 6l5 2l15 -1l7 -4l4 -4l3 -6l1 -12l-2 -4l5 -2l7 0l6 3l4 5l1 14l-3 6l-8
 6l-8 0l-4 -3l-3 0l0 3l7 4l11 1l5 -1l9 -5l5 -6l3 -7l0 -12l-3 -6l-5 -5l-8 -3l-14 1l-1 -2l4 -7l22 0l5 -2l5 -6l2 -5l-15 3l-20 -1l-10 26l-4 -4l-9 -3l11 -8l3 -7l-2 -8l-3 -3l-7 -3l-12 1z
" style="--L:579;--d:0.26s;--t:1.41s"/><path class="spl-p" d="M294 70l-44 7l-23 7l-22 9l-19 10l-23 15l-21 17l-14 14l-14 17l-13 19l-10 18l-9 21l-7 22l-5 23l-3 30l0 23l5 39l8 28l9 22
l13 24l24 32l21 21l16 13l18 12l41 20l19 6l29 6l9 0l9 2l34 0l34 -5l16 -4l28 -10l22 -11l23 -15l22 -18l16 -16l26 -34l10 -17l13 -29l7 -22l5 -24l2 -20l0 -32l-5 -36l-10 -33l-9 -21l-10 -1
8l-19 -26l1 -2l2 1l0 -3l-5 2l-14 0l-6 -3l-5 -6l-3 1l9 8l24 31l13 22l8 19l-12 -27l-13 -21l-19 -23l1 -2l3 1l7 7l23 33l11 22l8 21l7 27l3 22l-1 49l-3 20l-5 19l-3 7l-1 -4l3 -11l-7 24l-1
2 25l1 -1l1 2l-3 4l-1 -2l1 -1l-3 5l1 -1l1 1l-1 3l-4 5l-1 -1l-7 10l1 2l-9 9l1 1l-2 3l-31 30l-20 15l-20 12l-37 16l-32 8l-15 2l-37 1l-26 -3l-25 -6l-27 -10l-18 -9l-25 -16l-14 -11l-26 -
26l-11 -14l-17 -27l-9 -19l-7 -19l-4 -15l-4 -24l-1 -45l2 -18l5 -25l5 -17l9 -22l9 -17l13 -20l24 -28l23 -20l19 -13l40 -20l8 -2l5 -3l11 -2l9 -4l12 -1l11 -3l18 0l1 -1l33 2l22 4l25 7l30 
13l19 12l2 -1l5 -8l-15 -10l-12 -6l-35 -13l-16 -4l-29 -4z" style="--L:3107;--d:0.97s;--t:1.60s"/><path class="spl-p spl-g" d="M276 511l0 4l4 3l0 8l3 2l4 -2l0 -6l2 -2l1 1l-1 6l3 3l7 
0l3 -3l4 -8l2 10l2 1l4 -1l0 -7l2 -2l2 2l-1 6l2 2l7 0l4 -5l1 -10l-3 -6l-4 -2l-6 2l-3 5l-2 -6l-4 0l-6 4l-4 -4l-3 -1l-5 2l-3 4l-2 -5l-5 0z" style="--L:207;--d:0.39s;--t:1.24s"/><path 
class="spl-p spl-g" d="M259 440l-1 40l3 9l11 9l8 2l19 0l2 1l14 -2l11 2l12 -3l9 -9l2 -6l0 -12l1 -1l0 -10l-1 -1l1 -14l-2 -5l-2 -1l-5 1l-4 6l1 33l-5 8l-4 -1l5 -8l1 -14l-4 -11l-9 -10l-
9 -4l-12 0l-2 2l-1 20l-1 1l1 8l-1 1l-6 -7l2 -5l0 -8l-2 -4l-6 -6l-9 -3l-13 0z" style="--L:424;--d:0.55s;--t:1.34s"/><path class="spl-p spl-g" d="M104 334l-3 3l-2 6l0 11l4 4l-2 1l-5 
-3l-3 1l0 8l3 7l8 4l-6 2l0 5l6 9l8 2l-7 3l5 10l4 3l10 0l1 1l-10 2l-1 3l6 9l11 2l-5 1l-3 3l7 9l10 2l-5 3l1 4l9 7l3 -1l5 1l-6 3l2 5l8 5l7 -1l1 1l-5 3l1 3l8 6l8 -1l1 1l-3 2l0 3l3 3l7 
3l4 0l4 -2l1 1l-4 4l5 5l7 2l6 -2l1 1l-2 4l8 5l9 -1l1 1l-1 3l2 2l3 0l3 2l8 0l3 4l6 2l9 0l13 -10l-4 -2l1 -6l-6 -9l-7 -3l-5 2l-2 -3l-8 -5l-3 0l-2 2l-8 -8l-5 -1l-3 3l-6 -9l-4 -2l-4 2l-
7 -10l-4 -2l-3 1l-9 -11l-3 1l-4 -7l-6 -6l-2 1l-2 -2l-1 -5l-6 -6l-2 1l-2 -1l-1 -9l-4 -4l-4 -1l-1 -8l-5 -6l-2 1l-1 -1l0 -9l-4 -6l-4 1l-1 -1l2 -7l-3 -9l-4 -2l1 -2l-1 -12l-2 -2l-2 0l-3
 3l-2 -1l-2 -11l-3 -5z" style="--L:722;--d:0.43s;--t:1.48s"/><path class="spl-p spl-g" d="M509 333l-6 6l-4 9l0 5l-1 1l-6 -3l-3 5l1 11l-3 1l-3 5l-1 4l1 6l-3 1l-5 7l0 8l-3 1l-4 4l-2 
9l-3 1l-5 5l-1 6l-8 6l-3 5l0 3l-7 3l-4 4l-1 4l-2 2l-4 0l-3 2l-7 9l-6 1l-6 6l-2 4l-2 -2l-6 2l-7 8l-2 -2l-4 1l-8 5l-2 3l-2 -2l-9 3l-5 6l-2 -3l-10 3l-6 9l0 5l-3 2l1 3l2 0l6 6l4 2l10 0
l5 -2l3 -4l7 1l9 -3l2 -5l7 1l5 -2l4 -3l1 -4l6 1l9 -5l1 -6l6 1l6 -3l5 -5l-2 -3l1 -1l5 1l9 -5l2 -3l-2 -4l10 -3l6 -7l-2 -3l5 -1l7 -5l3 -5l-3 -4l1 -1l4 1l9 -9l0 -4l-3 -2l7 -2l6 -9l0 -3
l-3 -2l5 -2l6 -8l0 -5l-5 -2l6 -1l6 -9l0 -6l-4 -2l6 -3l4 -9l-1 -7l-4 0l-5 3l-2 -1l4 -3l2 -6l-2 -13z" style="--L:664;--d:0.45s;--t:1.45s"/><path class="spl-p spl-g" d="M531 311l-2 34
l-10 40l-14 31l-16 25l-13 16l-29 28l-31 21l-22 11l-21 8l-27 7l-26 3l-44 -1l-19 -3l-22 -6l-12 -6l-6 -1l-20 -10l-23 -15l-16 -13l-23 -23l-14 -18l-13 -21l-8 -16l-12 -35l-4 -22l-1 -23l-
1 -1l0 -6l2 -2l4 4l1 8l8 1l5 4l4 0l5 -4l7 -1l1 -8l2 -2l1 1l2 25l5 22l5 14l13 27l8 10l0 2l15 18l12 12l25 19l19 9l5 4l6 1l7 4l6 0l0 -47l4 -2l9 1l3 -1l90 1l2 6l-1 41l2 2l3 0l17 -6l16 
-8l22 -14l25 -22l1 -3l14 -15l14 -24l7 -14l2 -9l4 -6l5 -24l2 -27l1 -1l2 2l0 7l3 3l5 0l7 5l9 -5l6 -1l1 -8l4 -4z" style="--L:1490;--d:0.74s;--t:1.60s"/><path class="spl-p spl-g" d="M2
67 289l5 -8l2 -8l3 -3l3 8l3 2l6 0l9 -6l5 -1l5 4l8 3l3 3l14 7l6 5l-4 1l-16 -10l-3 1l1 5l2 0l12 9l-4 1l-11 -7l-2 1l-1 3l10 7l-1 2l-2 0l-7 -4l-3 0l-3 -5l-3 -2l-5 0l-5 -5l-6 1l-3 -2l-7
 0l-2 -2l-7 1z" style="--L:249;--d:1.03s;--t:1.26s"/><path class="spl-p spl-g" d="M373 188l10 10l8 15l-1 13l-7 12l-10 10l-19 3l-1 -1l9 -7l3 -5l5 -4l8 -14l1 -18l-7 -12z" style="--L:
169;--d:0.72s;--t:1.23s"/><path class="spl-p spl-g" d="M391 157l20 13l21 19l22 28l11 21l9 24l6 30l0 31l-4 23l-1 1l-1 -1l0 -6l-1 3l-1 -4l2 -6l1 1l1 -3l2 -30l-5 -32l-2 -3l-3 -12l-6 -
15l-13 -23l-15 -20l-14 -14l-27 -20l-17 -9l-21 -8l-23 -5l-39 -1l-30 6l-17 6l-21 10l-21 14l-13 11l-18 19l-14 20l-13 27l-6 20l-4 24l0 31l2 7l0 6l5 20l8 20l8 16l10 15l11 13l27 24l16 9l
4 4l-2 1l-8 -4l-28 -21l-14 -14l-12 -15l-17 -29l-1 -5l-5 -10l-4 -16l-4 -26l1 -6l-1 -13l6 -37l6 -18l14 -28l19 -25l13 -13l15 -12l15 -10l17 -9l34 -12l26 -4l34 1l6 2l6 0l3 2l17 4z" styl
e="--L:1546;--d:0.94s;--t:1.60s"/><path class="spl-p spl-g" d="M83 293l4 -27l4 -16l7 -16l0 -4l13 -27l20 -30l13 -15l17 -16l2 0l1 4l5 4l0 5l3 6l5 4l7 1l5 -3l4 -6l-1 -8l-6 -7l-4 -2l-4
 0l-6 -6l16 -12l4 -1l12 -8l5 -1l6 -4l33 -12l30 -6l41 -2l1 1l21 1l14 4l10 0l4 3l3 0l5 3l4 0l19 8l27 15l4 0l9 -13l4 3l7 0l5 4l3 7l-2 7l-6 5l-10 -1l-3 -3l-2 -5l-4 0l-2 3l1 3l-1 3l-2 0
l-5 -4l-4 1l-10 16l0 4l3 2l4 0l1 -2l1 6l6 4l1 -7l2 -3l3 -1l5 -6l6 1l2 2l-6 5l-1 2l1 5l-1 1l-3 -1l-4 3l1 6l8 6l3 0l5 -3l2 -4l-1 -5l1 -1l5 1l2 -2l0 -4l-6 -7l1 -1l5 1l7 -1l12 11l1 3l6
 6l21 30l11 22l1 5l3 4l1 7l3 4l7 28l3 23l0 11l-1 1l-5 -5l-1 -9l-8 -1l-3 -4l-3 -1l-4 1l-3 5l-9 4l0 6l-2 2l-1 -1l-1 -17l-4 -20l-10 -28l-11 -22l-11 -16l-16 -19l-18 -16l-25 -17l1 -1l7 
1l2 -3l-2 -4l4 -2l1 -4l5 -5l0 -3l-2 -2l-11 -6l-3 2l-9 18l0 2l8 6l-1 1l-24 -11l-27 -8l-18 -3l-31 0l-17 2l-21 5l-22 8l-22 11l-30 22l-20 21l-16 23l-14 30l-5 16l-4 19l-2 23l-1 1l-3 -3l
1 -6l-2 -2l-6 0l-5 -5l-4 0l-6 5l-6 0l-2 9l-4 4l-1 -1z" style="--L:1783;--d:0.62s;--t:1.60s"/><path class="spl-p spl-g" d="M519 75l-12 0l-7 2l-16 0l-5 -1l-11 -8l-8 -2l-9 0l-5 1l-10 
5l-12 14l-4 0l-29 -13l-40 -10l-45 -3l-1 1l-25 1l-18 3l-25 6l-26 9l-34 17l-21 14l-21 17l-27 29l-16 23l-11 20l-10 24l-10 35l-5 40l0 33l1 1l0 13l3 30l13 43l10 19l3 10l7 12l5 6l0 2l19 
27l9 9l1 3l28 25l43 26l6 1l12 6l3 0l18 7l5 0l8 3l6 0l4 2l12 1l5 2l8 0l9 2l46 -2l5 -2l10 0l11 -4l29 -7l33 -15l4 -4l9 -4l5 -5l10 -6l23 -20l16 -16l7 -11l12 -14l1 -4l9 -13l3 -8l5 -7l2 
-9l9 -19l1 -6l4 -9l1 -10l2 -3l0 -11l2 -4l-1 -6l2 -3l-1 -5l4 -24l0 -38l-5 -38l-9 -32l-11 -26l0 -3l12 -13l3 -6l4 -16l-1 -5l-4 -6l4 -10l4 -21l-1 -3l-4 -4l-5 -1l-12 2l-10 7l-3 -3l-2 -7
l4 -6l0 -4l4 -9l0 -8z" style="--L:1750;--d:0.88s;--t:1.60s"/>
""".replace("\n", "").strip()

_SPL_VB_W, _SPL_VB_H = 620, 618   # kontur xətlərinin koordinat sahəsi (şəkillə eyni nisbət)

def _splash_screen():
    carpet = _az_tile_uri("carpet", "#0B5E70", 0.20)
    kilim = _az_tile_uri("kilim", "#0B5E70", 0.55)
    css = """<style>
@keyframes spl-draw { to { stroke-dashoffset: 0; } }
@keyframes spl-iris { from { clip-path: circle(0% at 50% 52%); } to { clip-path: circle(76% at 50% 52%); } }
@keyframes spl-lines-out { from { opacity: 1; } to { opacity: 0; } }
@keyframes spl-in { from { opacity: 0; transform: translateY(12px); } to { opacity: 1; transform: translateY(0); } }
@keyframes spl-bg { from { opacity: 0; } to { opacity: 1; } }
@keyframes spl-out { 0% { opacity: 1; visibility: visible; } 100% { opacity: 0; visibility: hidden; } }
.spl-root { position: fixed; inset: 0; z-index: 1000001; display: flex; flex-direction: column; align-items: center; justify-content: center; padding: 0 22px; box-sizing: border-box; overflow: hidden;
  background: radial-gradient(circle at 50% 46%, #FFFFFF 0, #FFFFFF 52vmin, #E3F1F3 125vmin); animation: spl-out .7s ease 8.6s forwards; }
.spl-root::before { content: ''; position: absolute; inset: 0; z-index: 0; pointer-events: none; background-image: url('__C__'); background-size: 48px 48px; opacity: 0;
  -webkit-mask-image: radial-gradient(circle at 50% 46%, transparent 50vmin, #000 92vmin); mask-image: radial-gradient(circle at 50% 46%, transparent 50vmin, #000 92vmin); animation: spl-bg 2s ease .3s forwards; }
.spl-root::after { content: ''; position: absolute; inset: 0; z-index: 0; pointer-events: none; background: url('__K__') repeat-x left top / 32px 14px, url('__K__') repeat-x left bottom / 32px 14px; opacity: 0; animation: spl-bg 1.6s ease .6s forwards; }
.spl-box { position: relative; z-index: 1; width: min(72vmin, 470px); aspect-ratio: __W__ / __H__; }
.spl-svg, .spl-img { position: absolute; inset: 0; width: 100%; height: 100%; }
.spl-svg { overflow: visible; animation: spl-lines-out 1.0s ease 3.5s forwards; }
.spl-p { fill: none; stroke: #0B5E70; stroke-width: 1.4; stroke-linecap: round; stroke-linejoin: round; stroke-dasharray: var(--L); stroke-dashoffset: var(--L); animation: spl-draw var(--t) cubic-bezier(.45,.05,.25,1) var(--d) forwards; }
.spl-p.spl-g { stroke: #C29B45; stroke-width: 1.8; }
.spl-img { background-image: url('data:image/jpeg;base64,__I__'); background-size: 100% 100%; background-repeat: no-repeat; clip-path: circle(0% at 50% 52%); animation: spl-iris 1.7s cubic-bezier(.35,.1,.2,1) 2.7s forwards; }
.spl-t { position: relative; z-index: 1; margin-top: 20px; max-width: 700px; font-family: 'Noto Serif', 'Playfair Display', 'DejaVu Serif', Georgia, serif; font-size: clamp(13px, 3.3vw, 19px); font-weight: 700; line-height: 1.6; letter-spacing: .3px; color: #0B5E70; text-align: center; opacity: 0; animation: spl-in 1.4s ease 4.5s forwards; }
.spl-t b { color: #B8892B; font-weight: 900; }
@media (prefers-reduced-motion: reduce) { .spl-root { display: none; } }
</style>""".replace("__C__", carpet).replace("__K__", kilim).replace("__I__", _SPL_IMG_B64).replace("__W__", str(_SPL_VB_W)).replace("__H__", str(_SPL_VB_H))

    html = (
        '<div class="spl-root">'
        '<div class="spl-box">'
        f'<svg class="spl-svg" viewBox="0 0 {_SPL_VB_W} {_SPL_VB_H}" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg">' + _SPL_PATHS + '</svg>'
        '<div class="spl-img"></div>'
        '</div>'
        '<div class="spl-t"><b>35 il</b> elmə, inkişafa və uğura həsr olunan bir tarix – birlikdə yazdığımız keçmiş, birlikdə qurduğumuz gələcək!</div>'
        '</div>'
    )
    st.markdown(css + html, unsafe_allow_html=True)

# ------------------------------------------------------------
# --- TƏLƏBƏ BİLETİ STİLİ: foto yeri, çip, xalça haşiyəsi, hologram və keçən parıltı (yalnız görünüş) ---
# ------------------------------------------------------------
def _student_id_card_css():
    carpet = _az_tile_uri("carpet", "#FBBF24", 0.10)
    kilim = _az_tile_uri("kilim", "#FBBF24", 0.60)
    css = """<style>
@keyframes id-sweep { 0%, 55% { transform: translateX(-115%) skewX(-18deg); } 100% { transform: translateX(115%) skewX(-18deg); } }
@keyframes id-holo { from { filter: hue-rotate(0deg); } to { filter: hue-rotate(360deg); } }
.student-card.id-ticket { background: url('__K__') repeat-x left top / 32px 14px, url('__K__') repeat-x left bottom / 32px 14px, url('__C__') 0 0 / 48px 48px, linear-gradient(135deg, #064E3B 0%, #0F2A3D 55%, #0F172A 100%); padding: 40px 26px 36px 26px; border: 1px solid rgba(251,191,36,.55); outline: 1px solid rgba(251,191,36,.28); outline-offset: -9px; box-shadow: 0 18px 40px rgba(0,0,0,.35), inset 0 0 40px rgba(0,0,0,.25); }
.student-card.id-ticket::before { top: 20px; right: 24px; opacity: .8; color: #FBBF24; font-size: 10.5px; letter-spacing: 2.5px; }
.student-card.id-ticket .student-card-avatar { position: relative; width: 104px; height: 128px; border-radius: 12px; font-size: 64px; line-height: 1; align-items: flex-end; justify-content: center; background: linear-gradient(170deg, #E2E8F0 0%, #94A3B8 100%); border: 3px solid #FBBF24; box-shadow: 0 8px 18px rgba(0,0,0,.45), inset 0 -18px 24px rgba(15,23,42,.25); }
.student-card.id-ticket .student-card-avatar::after { content: 'BDU'; position: absolute; right: -13px; bottom: -13px; width: 38px; height: 38px; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 9px; font-weight: 900; color: rgba(15,23,42,.85); background: conic-gradient(from 20deg, #F0ABFC, #67E8F9, #FDE68A, #86EFAC, #F0ABFC); border: 1.5px solid rgba(255,255,255,.75); box-shadow: 0 3px 8px rgba(0,0,0,.4); animation: id-holo 6s linear infinite; }
.id-chip { position: absolute; top: 50%; right: 24px; transform: translateY(-50%); width: 46px; height: 36px; border-radius: 7px; z-index: 2; background: linear-gradient(135deg, #FDE68A, #F59E0B 55%, #FCD34D); box-shadow: inset 0 0 0 1px rgba(120,53,15,.55), 0 2px 6px rgba(0,0,0,.35); }
.id-chip::before { content: ''; position: absolute; inset: 5px; border: 1px solid rgba(120,53,15,.5); border-radius: 4px; background: linear-gradient(rgba(120,53,15,.5), rgba(120,53,15,.5)) 50% 0 / 1px 100% no-repeat, linear-gradient(rgba(120,53,15,.5), rgba(120,53,15,.5)) 0 50% / 100% 1px no-repeat; }
.id-shine { position: absolute; top: 0; bottom: 0; left: 0; width: 100%; z-index: 3; pointer-events: none; background: linear-gradient(100deg, rgba(255,255,255,0) 38%, rgba(255,255,255,.30) 50%, rgba(255,255,255,0) 62%); transform: translateX(-115%) skewX(-18deg); animation: id-sweep 6s ease-in-out 1.2s infinite; }
.flip-scene:hover .id-shine { animation-duration: 2.4s; }
.student-card.id-ticket .student-card-details { padding-right: 70px; }
.student-card.id-ticket .student-name { font-family: 'Noto Serif', 'Playfair Display', 'DejaVu Serif', Georgia, serif; letter-spacing: .3px; }
.student-card.id-ticket .student-fin-sub { font-family: 'Courier New', monospace; letter-spacing: 1px; color: #FDE68A; border-bottom: 1px solid rgba(251,191,36,.30); }
.student-card.id-ticket .student-fin-sub b { color: #FDE68A; }
@media (max-width: 560px) {
  .student-card.id-ticket { padding: 42px 18px 36px 18px; }
  .student-card.id-ticket .student-card-avatar { width: 92px; height: 114px; font-size: 56px; }
  .student-card.id-ticket .student-card-details { padding-right: 0; }
  .id-chip { top: 102px; right: 16px; width: 38px; height: 30px; }
  .student-card.id-ticket::before { right: 16px; }
}
.stTabs [data-baseweb="tab-list"] { gap: 6px; border-bottom: 2px solid rgba(251,191,36,.35); }
.stTabs [data-baseweb="tab"] { font-weight: 700; border-radius: 10px 10px 0 0; padding: 10px 16px; }
.stTabs [aria-selected="true"] { color: #047857 !important; background: rgba(16,185,129,.10); }
.stTabs [data-baseweb="tab-highlight"] { background-color: #F59E0B !important; height: 3px; }
</style>""".replace("__C__", carpet).replace("__K__", kilim)
    st.markdown(css, unsafe_allow_html=True)

def _holiday_balloons_overlay(delay=0.0):
    """Tyutorlar üçün bayram günü: ekranın altından yuxarı qalxan baloncuqlar (bir dəfə, girişdən sonra)."""
    cols = ["🎈", "🎈", "🎈", "🎈", "🎈", "🎈", "🎈", "🎈", "🎈", "🎈", "🎈", "🎈", "🎈", "🎈"]
    import random as _r
    rnd = _r.Random(7)
    items = "".join(
        f'<span class="hb" style="left:{rnd.randint(2, 94)}%; font-size:{rnd.randint(30, 58)}px; '
        f'animation-delay:{delay + i * 0.32:.2f}s; animation-duration:{rnd.uniform(6.5, 9.5):.1f}s; '
        f'filter: hue-rotate({rnd.randint(0, 340)}deg) drop-shadow(0 6px 6px rgba(0,0,0,.25));">{c}</span>'
        for i, c in enumerate(cols)
    )
    st.markdown(
        "<style>@keyframes hb-up { 0% { transform: translateY(0) translateX(0) rotate(-6deg); opacity: 0; } 8% { opacity: 1; } "
        "50% { transform: translateY(-62vh) translateX(18px) rotate(6deg); } 100% { transform: translateY(-125vh) translateX(-14px) rotate(-6deg); opacity: 1; } }\n"
        ".hb-wrap { position: fixed; inset: 0; z-index: 999999; pointer-events: none; overflow: hidden; }\n"
        ".hb { position: absolute; bottom: -80px; opacity: 0; animation-name: hb-up; animation-timing-function: ease-in; animation-fill-mode: forwards; animation-iteration-count: 1; }</style>"
        f'<div class="hb-wrap">{items}</div>', unsafe_allow_html=True)

def render_tutor_holiday(user_name, delay=0.0, balloons=False):
    """Tyutor portalı: 5 Oktyabrda xüsusi Müəllimlər Günü kartı, digər bayram günlərində bayram təbriki; bayram günü baloncuqlar."""
    active = get_active_holidays()
    if not active:
        return
    first = user_name.split()[-1]
    if balloons:
        _holiday_balloons_overlay(delay)
    render_teachers_day_card(user_name, delay=delay)
    render_holiday_greeting("AZE", greet_override=f"Hörmətli {first} xanım, sizi ürəkdən təbrik edirik! 🌷",
                            skip_ids=("teachers",), thanks_key="hol_thanks_btn")

def render_teachers_day_card(user_name, delay=0.0):
    """Yalnız tyutorlar üçün: 5 Oktyabr (Müəllimlər Günü) — girişdən sonra xüsusi təbrik kartı."""
    today = _holiday_today()
    if (today.month, today.day) != (10, 5):
        return
    first = user_name.split()[-1]
    css = """<style>
@keyframes td-in { 0% { opacity: 0; transform: translateY(26px) scale(.94); } 100% { opacity: 1; transform: translateY(0) scale(1); } }
@keyframes td-fall { 0% { transform: translateY(-30px) rotate(0deg); opacity: 0; } 12% { opacity: 1; } 100% { transform: translateY(330px) rotate(360deg); opacity: 0; } }
@keyframes td-shine { from { background-position: 0% 50%; } to { background-position: 200% 50%; } }
@keyframes td-glow { 0%, 100% { box-shadow: 0 18px 44px rgba(124,58,237,.35), 0 0 0 0 rgba(251,191,36,.0); } 50% { box-shadow: 0 18px 54px rgba(124,58,237,.50), 0 0 34px 6px rgba(251,191,36,.45); } }
@keyframes td-bob { 0%, 100% { transform: translateY(0) rotate(-6deg); } 50% { transform: translateY(-9px) rotate(6deg); } }
@keyframes td-twinkle { 0%, 100% { opacity: .25; transform: scale(.7); } 50% { opacity: 1; transform: scale(1.25); } }
.td-card { position: relative; overflow: hidden; border-radius: 30px; padding: 34px 20px 26px 20px; margin: 6px 0 20px 0; text-align: center; background: radial-gradient(circle at 12% 14%, rgba(251,191,36,.38), transparent 40%), radial-gradient(circle at 90% 88%, rgba(244,114,182,.40), transparent 44%), linear-gradient(135deg, #4C1D95 0%, #7C3AED 48%, #BE185D 100%); border: 2px solid #FBBF24; opacity: 0; animation: td-in .9s cubic-bezier(.2,.8,.2,1) __DELAY__s forwards, td-glow 3.6s ease-in-out calc(__DELAY__s + .9s) infinite; }
.td-card * { color: #FFFFFF !important; }
.td-petal { position: absolute; top: 0; line-height: 1; pointer-events: none; animation: td-fall 6s linear infinite; }
.td-star { position: absolute; line-height: 1; pointer-events: none; animation: td-twinkle 2.4s ease-in-out infinite; }
.td-medal { position: relative; z-index: 2; width: 92px; height: 92px; margin: 0 auto 10px auto; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 46px; background: linear-gradient(135deg, #FEF3C7, #FBBF24); box-shadow: 0 0 0 5px rgba(255,255,255,.9), 0 0 0 10px rgba(251,191,36,.6), 0 12px 26px rgba(0,0,0,.35); animation: td-bob 3.2s ease-in-out infinite; }
.td-date { position: relative; z-index: 2; font-size: 12.5px; letter-spacing: 3.5px; font-weight: 800; color: #FDE68A !important; }
.td-title { position: relative; z-index: 2; font-family: 'Noto Serif', 'Playfair Display', 'DejaVu Serif', Georgia, serif; font-size: clamp(26px, 7vw, 40px); font-weight: 900; line-height: 1.18; margin: 6px 0 4px 0; background: linear-gradient(90deg, #FDE68A, #FFFFFF, #FBBF24, #FFFFFF, #FDE68A); background-size: 250% auto; -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent; color: transparent !important; animation: td-shine 5s linear infinite; }
.td-name { position: relative; z-index: 2; font-size: clamp(18px, 4.6vw, 24px); font-weight: 800; margin-top: 8px; }
.td-msg { position: relative; z-index: 2; font-size: 15px; font-weight: 600; line-height: 1.7; max-width: 580px; margin: 12px auto 0 auto; color: #F5F3FF !important; }
.td-sign { position: relative; z-index: 2; margin-top: 14px; font-family: 'Noto Serif', 'Playfair Display', 'DejaVu Serif', Georgia, serif; font-style: italic; font-size: 15.5px; color: #FDE68A !important; }
.td-row { position: relative; z-index: 2; margin-top: 14px; font-size: 22px; letter-spacing: 10px; }
</style>""".replace("__DELAY__", str(delay))
    petals = "".join(
        f'<span class="td-petal" style="left:{x}%; font-size:{sz}px; animation-delay:{dl + delay}s; animation-duration:{dur}s;">{em}</span>'
        for x, sz, dl, dur, em in [
            (6, 22, 0.0, 6.5, "🌸"), (17, 18, 1.6, 7.2, "🌷"), (29, 24, 3.1, 6.0, "🌼"), (41, 18, 0.8, 7.6, "🍎"),
            (53, 22, 2.4, 6.4, "🌺"), (64, 18, 4.0, 7.0, "🌸"), (75, 24, 1.1, 6.2, "📖"), (86, 20, 3.5, 7.4, "🌷"),
            (94, 18, 2.0, 6.8, "🌼"),
        ]
    )
    stars = "".join(
        f'<span class="td-star" style="{pos} font-size:{sz}px; animation-delay:{dl}s;">✨</span>'
        for pos, sz, dl in [("top:16%; left:7%;", 20, 0), ("top:22%; right:8%;", 24, -.9), ("bottom:20%; left:9%;", 22, -1.5), ("bottom:26%; right:6%;", 18, -.4)]
    )
    html = (
        '<div class="td-card">' + petals + stars +
        '<div class="td-medal">🍎</div>'
        '<div class="td-date">✦ 5 OKTYABR ✦</div>'
        '<div class="td-title">Müəllimlər Günü mübarək!</div>'
        f'<div class="td-name">Hörmətli {first} xanım 🌷</div>'
        '<div class="td-msg">Tələbələrimizin hər bir uğurunun arxasında sizin əməyiniz, səbriniz və qayğınız dayanır. '
        'Gələcəyimizi quran, bilik işığını nəsildən-nəslə ötürən siz müəllimlərə dərin minnətdarlığımızı bildirir, '
        'sizi bu gözəl peşə bayramı münasibətilə ürəkdən təbrik edirik! '
        'Sağlam, xoşbəxt və hər zaman əziz olun, əməyiniz hər zaman qiymətləndirilsin! 💜</div>'
        '<div class="td-sign">— BDU Beynəlxalq Münasibətlər və İqtisadiyyat Fakültəsi</div>'
        '<div class="td-row">📚 🍎 🌷 🍎 📚</div>'
        '</div>'
    )
    st.markdown(css + html, unsafe_allow_html=True)
    if st.button("💐 Təşəkkür edirik, bayramınız mübarək!", key="td_thanks_btn", use_container_width=True):
        st.balloons()


# ============================================================
# --- TYUTOR AD GÜNÜ TƏBRİKİ (fakültə adından; yalnız həmin gün, girişdən sonra) ---
# ============================================================
# Açar: EXEC_USERS-dakı parol (eyni yazılış). Dəyər: (gün, ay, il)
TUTOR_BIRTHDAYS = {
    "MusaAygun@47":   (17, 6, 1987),
    "MusaTurkan@58":  (17, 2, 1995),
    "QafuFidan@63":   (25, 7, 1990),
    "MehrShovket@72": (11, 5, 2000),
    "NamaTamara@23":  (23, 11, 2004),
    "MeherAygun@94":  (24, 1, 1988),
    "HamiZumrud@36":  (26, 3, 2003),
    "AgazNermin@32":  (29, 5, 2003),
}

def tutor_birthday_of(user_name):
    """Tyutorun ad günü (gün, ay, il) — tapılmasa None."""
    for stored, (name, role) in EXEC_USERS.items():
        if name == user_name and role == "tutor":
            return TUTOR_BIRTHDAYS.get(stored)
    return None

def is_tutor_birthday_today(user_name):
    bd = tutor_birthday_of(user_name)
    if not bd:
        return False
    today = _holiday_today()   # HOLIDAY_PREVIEW_DATE test zamanı da işləyir
    return (today.day, today.month) == (bd[0], bd[1])

def render_tutor_birthday(user_name, delay=0.0, balloons=False):
    """Ad günü olan tyutora fakültə adından təbrik kartı (+ şarlar, bir dəfə, girişdən sonra)."""
    if not is_tutor_birthday_today(user_name):
        return
    first = user_name.split()[-1]
    if balloons:
        _holiday_balloons_overlay(delay)
    css = """<style>
@keyframes bd-in { 0% { opacity: 0; transform: translateY(26px) scale(.94); } 100% { opacity: 1; transform: translateY(0) scale(1); } }
@keyframes bd-fall { 0% { transform: translateY(-30px) rotate(0deg); opacity: 0; } 12% { opacity: 1; } 100% { transform: translateY(340px) rotate(360deg); opacity: 0; } }
@keyframes bd-shine { from { background-position: 0% 50%; } to { background-position: 200% 50%; } }
@keyframes bd-bob { 0%, 100% { transform: translateY(0) rotate(-5deg); } 50% { transform: translateY(-10px) rotate(5deg); } }
@keyframes bd-glow { 0%, 100% { box-shadow: 0 18px 44px rgba(236,72,153,.30); } 50% { box-shadow: 0 18px 56px rgba(236,72,153,.50), 0 0 30px 4px rgba(250,204,21,.35); } }
@keyframes bd-float { 0%, 100% { transform: translateY(0) rotate(-8deg); } 50% { transform: translateY(-12px) rotate(8deg); } }
@keyframes bd-twinkle { 0%, 100% { opacity: .3; transform: scale(.7); } 50% { opacity: 1; transform: scale(1.2); } }
.bd-card { position: relative; overflow: hidden; border-radius: 30px; padding: 34px 20px 26px 20px; margin: 6px 0 20px 0; text-align: center; background: radial-gradient(circle at 10% 12%, rgba(254,240,138,.45), transparent 40%), radial-gradient(circle at 92% 90%, rgba(56,189,248,.40), transparent 44%), linear-gradient(135deg, #F472B6 0%, #C026D3 45%, #7C3AED 100%); border: 2px solid #FDE68A; opacity: 0; animation: bd-in .9s cubic-bezier(.2,.8,.2,1) __DELAY__s forwards, bd-glow 3.4s ease-in-out calc(__DELAY__s + .9s) infinite; }
.bd-card * { color: #FFFFFF !important; }
.bd-confetti { position: absolute; top: 0; line-height: 1; pointer-events: none; animation: bd-fall 6.5s linear infinite; }
.bd-star { position: absolute; line-height: 1; pointer-events: none; animation: bd-twinkle 2.4s ease-in-out infinite; }
.bd-balloon { position: absolute; line-height: 1; pointer-events: none; animation: bd-float 5s ease-in-out infinite; filter: drop-shadow(0 6px 8px rgba(0,0,0,.25)); }
.bd-medal { position: relative; z-index: 2; width: 92px; height: 92px; margin: 0 auto 10px auto; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 46px; background: linear-gradient(135deg, #FFFBEB, #FDE68A); box-shadow: 0 0 0 5px rgba(255,255,255,.9), 0 0 0 10px rgba(253,230,138,.6), 0 12px 26px rgba(0,0,0,.30); animation: bd-bob 3.2s ease-in-out infinite; }
.bd-date { position: relative; z-index: 2; font-size: 12.5px; letter-spacing: 3.5px; font-weight: 800; color: #FEF08A !important; }
.bd-title { position: relative; z-index: 2; font-family: 'Noto Serif', 'Playfair Display', 'DejaVu Serif', Georgia, serif; font-size: clamp(26px, 7vw, 40px); font-weight: 900; line-height: 1.18; margin: 6px 0 4px 0; background: linear-gradient(90deg, #FEF9C3, #FFFFFF, #FDE68A, #FFFFFF, #FEF9C3); background-size: 250% auto; -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent; color: transparent !important; animation: bd-shine 5s linear infinite; }
.bd-name { position: relative; z-index: 2; font-size: clamp(18px, 4.6vw, 24px); font-weight: 800; margin-top: 8px; }
.bd-msg { position: relative; z-index: 2; font-size: 15px; font-weight: 500; line-height: 1.75; max-width: 600px; margin: 14px auto 0 auto; text-align: left; color: #FCE7F3 !important; }
.bd-msg p { margin: 0 0 12px 0; }
.bd-sign { position: relative; z-index: 2; margin-top: 14px; font-family: 'Noto Serif', 'Playfair Display', 'DejaVu Serif', Georgia, serif; font-style: italic; font-size: 15px; color: #FEF08A !important; }
.bd-row { position: relative; z-index: 2; margin-top: 14px; font-size: 22px; letter-spacing: 10px; }
</style>""".replace("__DELAY__", str(delay))
    confetti = "".join(
        f'<span class="bd-confetti" style="left:{x}%; font-size:{sz}px; animation-delay:{dl + delay}s; animation-duration:{dur}s;">{em}</span>'
        for x, sz, dl, dur, em in [
            (5, 20, 0.0, 6.5, "🎊"), (16, 18, 1.6, 7.2, "🎉"), (28, 22, 3.1, 6.0, "✨"), (40, 18, 0.8, 7.6, "🎈"),
            (52, 22, 2.4, 6.4, "🎊"), (63, 18, 4.0, 7.0, "🎉"), (74, 22, 1.1, 6.2, "✨"), (86, 20, 3.5, 7.4, "🎁"),
            (94, 18, 2.0, 6.8, "🎊"),
        ]
    )
    balloons_fl = "".join(
        f'<span class="bd-balloon" style="{pos} font-size:{sz}px; animation-delay:{dl}s;">{em}</span>'
        for pos, sz, dl, em in [
            ("top:12px; left:10px;", 34, 0, "🎈"),
            ("top:16px; right:12px;", 36, -1.4, "🎈"),
            ("bottom:12px; left:14px;", 28, -2.6, "🎁"),
            ("bottom:10px; right:14px;", 30, -3.5, "🎂"),
        ]
    )
    stars = "".join(
        f'<span class="bd-star" style="{pos} font-size:{sz}px; animation-delay:{dl}s;">✨</span>'
        for pos, sz, dl in [("top:42%; left:5%;", 18, 0), ("top:30%; right:6%;", 20, -0.9),
                            ("bottom:38%; left:8%;", 16, -1.5), ("bottom:34%; right:9%;", 18, -0.4)]
    )
    paras = [
        f"Hörmətli {first} xanım, bu əziz gündə Sizi öz adımızdan və bütün kollektivimiz adından ürəkdən təbrik edirik! Ad gününüz ilin ən işıqlı, ən xoş anlarından biri olsun.",
        "Fakültəmizdə tələbələrin müraciətlərini, sənəd və transkript məsələlərini diqqətlə izləyən, hər bir tələbənin problemini öz işi kimi qəbul edən Sizin fəaliyyətiniz hamımız üçün nümunədir. Səbriniz, məsuliyyətiniz və peşəkarlığınız tələbələrimizin ən etibarlı dayağıdır.",
        "Sizin əməyiniz yalnız sənədlərin vaxtında hazırlanmasında deyil, tələbələrin özünə inamında, onların gələcəyinə olan ümidində də öz əksini tapır. Bilik və qayğı ilə çalışan hər bir tyutor fakültəmizin möhkəm təməlini qoyur.",
        "Fəaliyyətinizə görə dərin minnətdarlığımızı bildiririk. Bu münasibətlə Sizə möhkəm cansağlığı, ailənizə xoşbəxtlik, işinizdə yeni uğurlar və hər zaman ilham dolu, enerjili bir həyat arzulayırıq! 🎂",
    ]
    html = (
        '<div class="bd-card">' + confetti + balloons_fl + stars +
        '<div class="bd-medal">🎂</div>'
        '<div class="bd-date">✦ AD GÜNÜ ✦</div>'
        '<div class="bd-title">Ad gününüz mübarək!</div>'
        f'<div class="bd-name">Hörmətli {first} xanım 🎈</div>'
        '<div class="bd-msg">' + "".join(f"<p>{_p}</p>" for _p in paras) + '</div>'
        '<div class="bd-sign">— BDU Beynəlxalq Münasibətlər və İqtisadiyyat Fakültəsi kollektivi adından</div>'
        '<div class="bd-row">🎈 🎁 🎂 🎁 🎈</div>'
        '</div>'
    )
    st.markdown(css + html, unsafe_allow_html=True)
    if st.button("🎂 Təşəkkür edirik, ad gününüz mübarək!", key="bd_thanks_btn", use_container_width=True):
        st.balloons()


# ============================================================
# --- İCRA SƏNƏDLƏRİ: RƏSMİ SƏNƏD ÜSLUBU + PƏRDƏ İNTROSU ---
# ============================================================
def _exec_official_css():
    """Rəsmi sənəd (blank) görünüşü və bənövşəyi rəng palitrası. Mövcud məntiqə toxunmur, yalnız görünüşü dəyişir."""
    _az_ornament_css()
    st.markdown("""<style>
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
.ex-card { background: linear-gradient(135deg, #FFFFFF 0%, #F5F3FF 100%) !important; border: 1px solid #DDD6FE !important; }
.ex-avatar { background: linear-gradient(135deg, #DDD6FE, #C4B5FD) !important; }
.ex-name { color: #3B0764 !important; }
.ex-fin { color: #6D28D9 !important; }
.ex-chip { background: #F5F3FF !important; border: 1px solid #DDD6FE !important; color: #5B21B6 !important; }
.ex-tutor-tag { color: #7C3AED !important; }
.ex-empty { background: #F5F3FF !important; border: 1px dashed #A78BFA !important; color: #5B21B6 !important; }
.ex-stat { border: 1px solid #DDD6FE !important; box-shadow: 0 4px 12px rgba(109,40,217,.10) !important; }
.ex-stat-n { color: #4C1D95 !important; }
.ex-stat-l { color: #6D28D9 !important; }
.ex-today { background: linear-gradient(135deg, #6D28D9 0%, #A855F7 100%) !important; box-shadow: 0 10px 24px rgba(109,40,217,.30) !important; }
.ex-cal { border: 1px solid #DDD6FE !important; box-shadow: 0 6px 18px rgba(109,40,217,.12) !important; }
.ex-cal th { color: #6D28D9 !important; }
.ex-cal td.ex-td-today { background: linear-gradient(135deg, #6D28D9, #A855F7) !important; }
.ex-cal td.ex-td-we { color: #7C3AED !important; }
</style>""", unsafe_allow_html=True)

def _exec_official_header(greet, sub, role_label):
    """Rəsmi blank başlığı: universitet, fakültə, möhür, sənəd adı, salamlama, sənəd nömrəsi/tarixi."""
    now = _now_baku()
    doc_no = f"İS-{now.strftime('%Y%m%d')}"
    st.markdown(
        '<div class="ex-paper">'
        '<div class="ex-paper-org">BAKI DÖVLƏT UNİVERSİTETİ</div>'
        '<div class="ex-paper-fac">BEYNƏLXALQ MÜNASİBƏTLƏR VƏ İQTİSADİYYAT FAKÜLTƏSİ</div>'
        '<div class="ex-paper-seal">🎓</div>'
        '<div class="ex-paper-title">İCRA SƏNƏDLƏRİ</div>'
        '<div class="ex-paper-kind">RƏSMİ SƏNƏD</div>'
        '<div class="ex-paper-rule"></div>'
        f'<div class="ex-paper-greet">{greet}</div>'
        f'<div class="ex-paper-sub">{sub}</div>'
        '<div class="ex-paper-meta">'
        f'<span>Sənəd № {doc_no}</span><span>{role_label}</span><span>Tarix: {now.strftime("%d.%m.%Y")}</span>'
        '</div></div>', unsafe_allow_html=True)

def _exec_modern_hero(name_line, sub, role_label, avatar="🌷"):
    """Girişdən sonrakı müasir, çiçəkli salamlama kartı (tyutor / icraçı adı burada yazılır)."""
    css = """<style>
@keyframes bl-float { 0%, 100% { transform: translateY(0) rotate(-7deg); } 50% { transform: translateY(-10px) rotate(7deg); } }
@keyframes bl-shine { from { background-position: 0% 50%; } to { background-position: 200% 50%; } }
@keyframes bl-pop { 0% { transform: scale(.85); opacity: 0; } 100% { transform: scale(1); opacity: 1; } }
.ex-bloom { position: relative; overflow: hidden; border-radius: 30px; padding: 34px 22px 26px 22px; margin-bottom: 18px; text-align: center; background: radial-gradient(circle at 10% 16%, rgba(244,114,182,.30), transparent 42%), radial-gradient(circle at 90% 86%, rgba(167,139,250,.42), transparent 46%), radial-gradient(circle at 88% 12%, rgba(250,204,21,.16), transparent 34%), linear-gradient(135deg, #FAF5FF 0%, #F3E8FF 45%, #FCE7F3 100%); border: 1px solid rgba(196,181,253,.85); box-shadow: 0 18px 42px rgba(124,58,237,.20), inset 0 1px 0 rgba(255,255,255,.95); animation: bl-pop .6s ease both; }
.ex-bloom-fl { position: absolute; line-height: 1; pointer-events: none; animation: bl-float 5.2s ease-in-out infinite; filter: drop-shadow(0 4px 6px rgba(124,58,237,.25)); }
.ex-bloom-avatar { position: relative; z-index: 2; width: 88px; height: 88px; margin: 0 auto 10px auto; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 44px; background: linear-gradient(135deg, #FFFFFF, #F3E8FF); box-shadow: 0 0 0 4px rgba(255,255,255,.95), 0 0 0 8px rgba(167,139,250,.55), 0 12px 26px rgba(124,58,237,.28); }
.ex-bloom-hi { position: relative; z-index: 2; font-size: 12.5px; letter-spacing: 3.5px; font-weight: 800; color: #A855F7 !important; }
.ex-bloom-name { position: relative; z-index: 2; font-size: clamp(24px, 6vw, 34px); font-weight: 900; line-height: 1.2; margin: 4px 0 6px 0; background: linear-gradient(90deg, #7C3AED, #DB2777, #7C3AED); background-size: 200% auto; -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent; color: transparent !important; animation: bl-shine 6s linear infinite; }
.ex-bloom-sub { position: relative; z-index: 2; color: #6B21A8 !important; font-size: 14.5px; font-weight: 600; }
.ex-bloom-pill { position: relative; z-index: 2; display: inline-block; margin-top: 13px; padding: 6px 18px; border-radius: 22px; background: rgba(255,255,255,.8); border: 1px solid #DDD6FE; color: #6D28D9 !important; font-weight: 800; font-size: 13px; box-shadow: 0 4px 10px rgba(124,58,237,.12); }
.ex-bloom-row { position: relative; z-index: 2; margin-top: 12px; font-size: 16px; letter-spacing: 9px; opacity: .9; }
@media (max-width: 560px) { .ex-bloom-hide { display: none; } }
</style>"""
    flowers = "".join(
        f'<span class="ex-bloom-fl {cls}" style="{pos} font-size:{sz}px; animation-delay:{dl}s;">{em}</span>'
        for em, pos, sz, dl, cls in [
            ("🌸", "top:8px; left:12px;", 32, 0, ""),
            ("🌷", "top:16px; right:14px;", 34, -1.2, ""),
            ("🌼", "bottom:12px; left:18px;", 28, -2.4, ""),
            ("🌺", "bottom:8px; right:14px;", 32, -3.4, ""),
            ("🪷", "top:44%; left:3%;", 24, -0.6, "ex-bloom-hide"),
            ("💐", "top:38%; right:3%;", 26, -1.8, "ex-bloom-hide"),
            ("🌸", "top:6px; left:42%;", 18, -2.9, "ex-bloom-hide"),
        ]
    )
    html = (
        '<div class="ex-bloom">' + flowers +
        f'<div class="ex-bloom-avatar">{avatar}</div>'
        '<div class="ex-bloom-hi">✿ XOŞ GƏLMİSİNİZ ✿</div>'
        f'<div class="ex-bloom-name">{name_line}</div>'
        f'<div class="ex-bloom-sub">{sub}</div>'
        f'<div class="ex-bloom-pill">🌿 {role_label}</div>'
        '<div class="ex-bloom-row">🌸 🌷 🌼 🌷 🌸</div>'
        '</div>'
    )
    st.markdown(css + html, unsafe_allow_html=True)

def _exec_curtain_intro():
    """Uğurlu girişdən sonra bir dəfə: bənövşəyi pərdə, 'Xoş gəlmisiniz' lövhəsi və pərdəni aralayan bala pişik.
    Təmiz CSS animasiyasıdır; bitəndə özü görünməz olur və kliklərə mane olmur."""
    css = """<style>
@keyframes cu-left { from { transform: translateX(0); } to { transform: translateX(-103%); } }
@keyframes cu-right { from { transform: translateX(0); } to { transform: translateX(103%); } }
@keyframes cu-gone { to { visibility: hidden; opacity: 0; pointer-events: none; } }
@keyframes cu-fade { to { opacity: 0; } }
@keyframes cu-plaque { 0% { opacity: 0; transform: translate(-50%, -44%) scale(.92); } 10% { opacity: 1; transform: translate(-50%, -50%) scale(1); } 84% { opacity: 1; transform: translate(-50%, -50%) scale(1); } 100% { opacity: 0; transform: translate(-50%, -56%) scale(.96); } }
@keyframes cu-walk { from { left: 112%; } to { left: 50%; } }
@keyframes cu-bob { 0%, 100% { transform: translateY(0) rotate(-4deg); } 50% { transform: translateY(-14px) rotate(4deg); } }
@keyframes cu-paw { 0%, 100% { transform: rotate(0deg) scale(1); } 30% { transform: rotate(-12deg) scale(1.06); } 70% { transform: rotate(12deg) scale(1.06); } }
@keyframes cu-hop { 0% { transform: translateY(0) scale(1); } 45% { transform: translateY(-46px) scale(1.12); } 100% { transform: translateY(0) scale(1); } }
@keyframes cu-print { 0% { opacity: 0; } 12% { opacity: .85; } 100% { opacity: 0; } }
.ex-cu { position: fixed; inset: 0; z-index: 1000000; overflow: hidden; animation: cu-gone .01s linear 6.4s forwards; }
.ex-cu-l, .ex-cu-r { position: absolute; top: 0; bottom: 0; width: 51%; background-image: linear-gradient(180deg, rgba(255,255,255,.14) 0%, rgba(0,0,0,0) 35%, rgba(0,0,0,.34) 100%), repeating-linear-gradient(90deg, #5B21B6 0, #7C3AED 16px, #A78BFA 26px, #7C3AED 36px, #5B21B6 54px); box-shadow: inset 0 0 70px rgba(0,0,0,.35), 0 0 40px rgba(0,0,0,.35); border-bottom: 7px solid #FBBF24; }
.ex-cu-l { left: 0; border-right: 4px solid #FBBF24; animation: cu-left 2.4s cubic-bezier(.65,0,.3,1) 3.8s forwards; }
.ex-cu-r { right: 0; border-left: 4px solid #FBBF24; animation: cu-right 2.4s cubic-bezier(.65,0,.3,1) 3.8s forwards; }
.ex-cu-val { position: absolute; top: 0; left: 0; right: 0; height: 58px; background: linear-gradient(180deg, #3B0764, #5B21B6); border-bottom: 6px solid #FBBF24; box-shadow: 0 6px 18px rgba(0,0,0,.4); animation: cu-fade .7s ease 5.6s forwards; }
.ex-cu-plaque { position: absolute; left: 50%; top: 40%; transform: translate(-50%, -50%); width: min(86vw, 520px); text-align: center; padding: 22px 20px 20px 20px; border-radius: 18px; background: linear-gradient(135deg, #FFFBEB 0%, #FEF3C7 100%); border: 3px solid #FBBF24; box-shadow: 0 16px 40px rgba(0,0,0,.45), inset 0 0 0 5px rgba(124,58,237,.12); opacity: 0; animation: cu-plaque 4.1s ease .3s forwards; }
.ex-cu-t1 { font-family: 'Noto Serif', 'Playfair Display', 'DejaVu Serif', Georgia, serif; font-size: clamp(28px, 7vw, 46px); font-weight: 800; color: #5B21B6; letter-spacing: 1px; line-height: 1.15; }
.ex-cu-t2 { font-family: 'Noto Serif', 'Playfair Display', 'DejaVu Serif', Georgia, serif; font-size: clamp(20px, 5vw, 30px); font-weight: 700; font-style: italic; color: #7C3AED; margin-top: 8px; }
.ex-cu-cat { position: absolute; bottom: 5vh; left: 112%; width: 0; height: 0; animation: cu-walk 2.7s cubic-bezier(.3,.6,.4,1) .4s forwards, cu-fade .7s ease 5.5s forwards; }
.ex-cu-cat-in { position: absolute; bottom: 0; left: 0; transform: translateX(-50%); font-size: clamp(62px, 15vw, 104px); line-height: 1; filter: drop-shadow(0 8px 10px rgba(0,0,0,.45)); animation: cu-bob .45s ease-in-out .4s 6, cu-paw .36s ease-in-out 3.1s 2, cu-hop .55s ease-out 3.75s 1; }
.ex-cu-cat-in span { display: inline-block; }
.ex-cu-pw { position: absolute; bottom: 3.4vh; font-size: clamp(16px, 3.4vw, 24px); opacity: 0; animation: cu-print 2.2s ease forwards; }
</style>"""
    paws = "".join(
        f'<div class="ex-cu-pw" style="left:{x}%; animation-delay:{d}s; transform: rotate({r}deg);">🐾</div>'
        for x, d, r in [(90, .7, -80), (80, 1.0, -100), (70, 1.3, -80), (60, 1.6, -100), (54, 1.9, -85)]
    )
    html = (
        '<div class="ex-cu">'
        '<div class="ex-cu-l"></div><div class="ex-cu-r"></div><div class="ex-cu-val"></div>'
        '<div class="ex-cu-plaque"><div class="ex-cu-t1">Xoş gəlmisiniz</div><div class="ex-cu-t2">Yorulmayasınız 💜</div></div>'
        f'{paws}'
        '<div class="ex-cu-cat"><div class="ex-cu-cat-in"><span>🐱</span></div></div>'
        '</div>'
    )
    st.markdown(css + html, unsafe_allow_html=True)

def _exec_pw_key(value):
    """Tyutor/icraçı girişində kiçik-böyük hərf (və İ/I/ı fərqi) nəzərə alınmır."""
    return str(value).strip().replace("İ", "i").replace("I", "i").replace("ı", "i").lower()

def _exec_lookup(pw):
    key = _exec_pw_key(pw)
    if not key:
        return None
    for stored, user in EXEC_USERS.items():
        if _exec_pw_key(stored) == key:
            return user
    return None

# ------------------------------------------------------------
# --- PAROL SAHƏSİ: yazılanı (kiçik/böyük hərf) görmək + "Parolu göstər" seçimi ---
# Tyutor / icraçı və tələbə girişində istifadə olunur. Yoxlama məntiqinə toxunmur, yalnız görünüşü dəyişir.
# ------------------------------------------------------------
PW_SHOW_TXT = {"AZE": "👁️ Şifrəni göstər", "EN": "👁️ Show password", "RU": "👁️ Показать пароль"}
_PW_INPUT_KEYS = ("exec_pw_input", "student_pw", "student_newpw", "student_newpw2", "login_pw_in")
_PW_LABELS = ("Parol", "Şifrə", "Password", "Пароль")

def _pw_selector():
    parts = [f".st-key-{k} input" for k in _PW_INPUT_KEYS] + [f'input[aria-label="{l}"]' for l in _PW_LABELS]
    return ", ".join(parts)

def render_pw_reveal(chk_key, lang="AZE"):
    """Parol xanasının üstündə 'Parolu göstər' seçimi. Seçilibsə hərflər olduğu kimi (kiçik/böyük) görünür,
    seçilməyibsə nöqtələrlə gizlənir. Mobil klaviaturanın ilk hərfi avtomatik böyütməsi də söndürülür."""
    show = st.checkbox(PW_SHOW_TXT.get(lang, PW_SHOW_TXT["AZE"]), value=True, key=chk_key)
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

def render_exec_login():
    _exec_css()
    _exec_official_css()
    _exec_official_header("Sistemə giriş", "Tyutor və icraçı girişi — zəhmət olmasa şifrənizi daxil edin", "Giriş səhifəsi")
    render_pw_reveal("exec_pw_show", "AZE")
    pw = st.text_input("Şifrə", key="exec_pw_input", placeholder="Şifrənizi daxil edin")   # type="password" deyil: yazılan hərflər görünsün
    if st.button("🔐 Daxil ol", use_container_width=True, key="exec_login_btn"):
        user = _exec_lookup(pw)
        if user:
            st.session_state.exec_user = user
            st.session_state.exec_balloons_pending = True
            st.session_state.exec_intro_pending = True   # uğurlu girişdən sonra pərdə introsu bir dəfə göstərilir
            st.rerun()
        else:
            st.error("❌ Yanlış şifrə!")

def render_vacation_notice(user_name):
    """Məzuniyyətdə olan tyutor üçün yalnız bildiriş: xoş istirahət + əvəzedici tyutor."""
    substitute = vacation_substitute_of(user_name) or "—"
    with st.container(border=True):
        st.markdown(f'''
        <div class="ex-card" style="text-align:center;">
          <div style="font-size:44px;line-height:1.1;">🌴</div>
          <div class="ex-name" style="margin:8px 0 4px 0;">Siz məzuniyyətdəsiniz.</div>
          <div style="font-size:15px;margin-bottom:14px;">Xoş istirahətlər diləyirik! 🌷</div>
          <div class="ex-doc">👩‍🏫 <b>Sizi əvəz edən tyutor:</b> {substitute}</div>
          <div class="ex-doc" style="border-left-color:#F59E0B;">🔁 Müvəqqəti olaraq səlahiyyətləriniz bu tyutora yönləndirilmişdir.</div>
        </div>''', unsafe_allow_html=True)

def render_exec_portal():
    if st.session_state.get("exec_user") is None:
        render_exec_login()
        return
    user_name, role = st.session_state.exec_user
    if st.sidebar.button("🚪 Çıxış et", key="exec_logout"):
        st.session_state.exec_user = None
        st.rerun()

    _exec_css()
    _exec_official_css()
    _exec_intro_now = st.session_state.pop("exec_intro_pending", False)
    _exec_balloons_now = st.session_state.pop("exec_balloons_pending", False)   # bayram baloncukları girişdən sonra bir dəfə
    if _exec_intro_now:
        _exec_curtain_intro()
    now = _now_baku()
    on_vacation = (role == "tutor") and (vacation_substitute_of(user_name) is not None)
    if role == "tutor":
        first = user_name.split()[-1]
        _exec_modern_hero(f"{first} xanım",
                          "Tyutor profili — məzuniyyətdə" if on_vacation else ("Tyutor profili — qruplarınızın transkript müraciətləri və müvəqqəti dəstək" if vacationers_covered_by(user_name) else "Tyutor profili — qruplarınızın transkript müraciətləri"),
                          "Tyutor", "🌷")
    else:
        _exec_modern_hero(user_name, "İcraçı profili — arayış müraciətləri", "İcraçı", "💐")
    if on_vacation:
        # Məzuniyyətdəki tyutor yalnız bildirişi görür: tarix, bayram, siyahı və axtarış göstərilmir
        render_tutor_birthday(user_name, delay=(6.0 if _exec_intro_now else 0.0), balloons=_exec_balloons_now)   # ad günü təbriki (məzuniyyətdə də)
        render_vacation_notice(user_name)
        # Məzuniyyətdə olsa da, öz tələbələrinin şifrəsini FİN ilə sıfırlaya bilir (siyahı yenə gizlidir)
        _vf = st.session_state.pop("exec_flash", None)
        if _vf: {"ok": st.success, "err": st.error, "info": st.info}[_vf[0]](_vf[1])
        st.markdown('<div style="margin:14px 0 4px 0; font-weight:700; color:#9D174D;">🔑 Tələbələrin şifrəsi — FİN kodu ilə axtarın</div>', unsafe_allow_html=True)
        _vq = st.text_input("Tələbə FİN", placeholder="🔍 Tələbənin FİN kodunu yazın", label_visibility="collapsed", key="vac_reset_search").strip()
        render_tutor_password_reset(user_name, _vq)
        return
    st.markdown(_exec_date_html(now), unsafe_allow_html=True)
    if role == "tutor":
        _tutor_delay = 6.0 if _exec_intro_now else 0.0
        _bday_now = is_tutor_birthday_today(user_name)
        render_tutor_birthday(user_name, delay=_tutor_delay, balloons=_exec_balloons_now)   # ad günü təbriki (fakültə adından)
        render_tutor_holiday(user_name, delay=_tutor_delay, balloons=_exec_balloons_now and not _bday_now)   # bayram təbriki + baloncuqlar
        render_tutor_dino(user_name)

    flash = st.session_state.pop("exec_flash", None)
    if flash: {"ok": st.success, "err": st.error, "info": st.info}[flash[0]](flash[1])

    cA, cB = st.columns([3, 1])
    with cA: q = st.text_input("Axtar", placeholder="🔍 Ad və ya FİN üzrə axtar", label_visibility="collapsed", key="exec_search").strip()
    with cB:
        if st.button("🔄 Yenilə", use_container_width=True, key="exec_refresh"):
            load_data.clear(); _exec_store().pop("df_cache", None); st.rerun()

    if role == "tutor":
        render_tutor_password_reset(user_name, q)
    _exec_watcher()
    _exec_list_fragment(user_name, role, q)


# ============================================================
# --- TƏLƏBƏ PORTALI: CANLI (AVTOMATİK YENİLƏNƏN) MÜRACİƏT KARTLARI ---
# ============================================================
LIVE_TXT = {
    "AZE": "🔄 Statuslar cədvəldən avtomatik yenilənir • son yoxlama:",
    "EN": "🔄 Statuses refresh automatically from the sheet • last checked:",
    "RU": "🔄 Статусы автоматически обновляются из таблицы • последняя проверка:",
}

CANCEL_REASON_LABEL = {"AZE": "Ləğv səbəbi", "EN": "Cancellation reason", "RU": "Причина отмены"}
CANCEL_REASON_EMPTY = {"AZE": "Səbəb qeyd olunmayıb.", "EN": "No reason was provided.", "RU": "Причина не указана."}

def is_cancelled_by_admin(status_text):
    """Status 'Müraciətiniz ləğv edildi.' olduqda True qaytarır."""
    n = normalize_az(str(status_text).replace("ә", "ə").replace("Ә", "Ə"))   # kirill 'ә' ilə yazılıbsa da tanınsın
    return "legv" in n and "etdiniz" not in n   # tələbənin öz ləğvi ('ləğv etdiniz') istisnadır

CANCEL_MAIL_TXT = {
    "AZE": ("Ləğv edilmə səbəbi mailə göndərildi", "Daxil olub tanış ola bilərsiniz."),
    "EN": ("The reason for cancellation was sent by e-mail", "You can log in and read it."),
    "RU": ("Причина отмены отправлена на почту", "Вы можете войти и ознакомиться."),
}

def get_student_mail(row):
    """Cədvəldəki 'Mail' sütunundan tələbənin e-poçtunu qaytarır (yoxdursa boş sətir)."""
    v = get_column_value(row, ["Mail", "Mail:", "E-mail", "Email", "E-poçt", "E-poçt ünvanı", "Elektron poçt"], default="")
    if str(v).strip():
        return str(v).strip()
    for col in row.index:
        n = normalize_az(col)
        if "mail" in n or "poct" in n:
            val = row[col]
            if pd.notna(val) and str(val).strip():
                return str(val).strip()
    return ""

def mask_email(addr):
    """a***@gmail.com — FİN ilə axtaran kənar şəxs tam ünvanı görməsin."""
    addr = str(addr).strip()
    if "@" not in addr:
        return addr
    local, domain = addr.split("@", 1)
    return f"{local[:2]}{'*' * max(3, len(local) - 2)}@{domain}"

def is_cancelled_by_student(status_text):
    """Status 'Müraciətinizi ləğv etdiniz.' (tələbənin öz ləğvi) olduqda True qaytarır."""
    n = normalize_az(str(status_text).replace("ә", "ə").replace("Ә", "Ə"))
    return "legv" in n and "etdiniz" in n

CANCEL_STATUS_TXT = {
    "AZE": {"admin": "Müraciətiniz ləğv olundu.", "student": "Siz bu müraciəti özünüz ləğv etmisiniz."},
    "EN": {"admin": "Your request was cancelled by the administration.", "student": "You cancelled this request yourself."},
    "RU": {"admin": "Ваша заявка была отменена администрацией.", "student": "Вы сами отменили эту заявку."},
}

def get_cancel_reason(row):
    """Cədvəldəki 'Ləğv səbəbi' sütununun dəyərini qaytarır (yoxdursa boş sətir)."""
    v = get_column_value(row, ["Ləğv səbəbi", "Ləğv səbəbi:", "Ləğv olunma səbəbi", "Ləğv edilmə səbəbi", "Ləğvetmə səbəbi", "Səbəb", "Səbəb:"], default="")
    if str(v).strip():
        return str(v).strip()
    cols = [(c, normalize_az(c)) for c in row.index]
    # 1) adında 'səbəb' olan sütun; 2) adında 'ləğv' olan (status sütunundan başqa) sütun
    for test in (lambda n: "sebeb" in n, lambda n: "legv" in n and "status" not in n):
        for c, n in cols:
            if test(n):
                val = row[c]
                if pd.notna(val) and str(val).strip():
                    return str(val).strip()
    return ""

def _student_parse_dt(val):
    if val == "—" or pd.isna(val) or str(val).strip() == "": return pd.NaT
    val_str = str(val).replace("Müraciətin qeydə alındığı tarix və saat:", "").strip()
    return pd.to_datetime(val_str, dayfirst=True, errors="coerce")

def _student_sort_time(row):
    dt = _student_parse_dt(get_column_value(row, ["Müraciətin dəyişmə vaxtı", "Müraciətin dəyişmə vaxtı:"]))
    if pd.notna(dt): return dt
    return _student_parse_dt(get_column_value(row, ["Müraciət qeydiyyat tarixi:", "Müraciət qeydiyyat tarixi", "Zaman damgası"]))

def _student_get_rows(fin_kod):
    """Verilən FİN üzrə etibarlı müraciət sətirlərini (ən təzədən köhnəyə) qaytarır. Cədvəl oxunmadısa None."""
    df = load_data(SHEET_URL)
    if df is None or df.empty: return None
    fin_column = find_fin_column(df)
    if fin_column is None: return None
    fin_series = df[fin_column].fillna("").astype(str).str.strip().str.upper()
    netice = df[fin_series == fin_kod].copy()
    if netice.empty: return netice
    valid = netice.apply(lambda row: not is_fin_invalid_placeholder(get_column_value(row, ["Tələbənin S.A.A", "Tam ad", "Ad"])), axis=1)
    netice = netice[valid].copy()
    if netice.empty: return netice
    netice["_vaxt_sort"] = netice.apply(_student_sort_time, axis=1)
    return netice.sort_values(by="_vaxt_sort", ascending=False, na_position="last")

def _student_split(netice):
    aktiv, hazir = [], []
    for _, row in netice.iterrows():
        status = str(get_column_value(row, ["Müraciətin statusu", "Status"])).strip()
        if any(x in status.lower() for x in ["hazır", "ready", "готов", "hazırdı"]): hazir.append((row, status))
        else: aktiv.append((row, status))
    return aktiv, hazir

CANCEL_BTN_CSS = """<style>
[class*="st-key-cancel_btn_"] button { color:#DC2626 !important; border:1px solid rgba(239,68,68,.45) !important; background:rgba(239,68,68,.08) !important; border-radius:10px !important; font-weight:700 !important; }
[class*="st-key-cancel_btn_"] button:hover { border-color:#DC2626 !important; background:rgba(239,68,68,.15) !important; }
</style>"""

def _student_status_override(fin_kod, tarix_raw, tip, status):
    """Tələbə ləğv etdikdən sonra statusu dərhal göstərmək üçün (cədvəl yenilənənə qədər). Cədvəl dəyişəndə override silinir."""
    key = f"{fin_kod}|{tarix_raw}|{tip}"
    ov = st.session_state.get("cancel_overrides") or {}
    if key not in ov:
        return status
    if is_accepted_status(status):
        return CANCELLED_STATUS_TEXT
    ov.pop(key, None)
    return status

def _cancel_request_now(fin_kod, tarix_raw, tip):
    """Tələbə öz müraciətini birbaşa ləğv edir. Sessiya artıq daxil olmuş tələbənindir — kod və ya yenidən giriş tələb olunmur."""
    t = LANG_DICT[st.session_state.lang]
    ok, err = cancel_request_in_sheet(fin_kod, tarix_raw, tip)
    if ok:
        st.session_state.setdefault("cancel_overrides", {})
        st.session_state.cancel_overrides[f"{fin_kod}|{tarix_raw}|{tip}"] = CANCELLED_STATUS_TEXT
        st.session_state["cancel_frag_flash"] = ("ok", t["cancel_ok"])
        load_data.clear()
    else:
        st.session_state["cancel_frag_flash"] = ("err", t["cancel_err"].format(err=err))
    st.rerun()

@_fragment(run_every=LIVE_REFRESH_SECONDS)
def student_active_fragment(fin_kod, lang):
    """Aktiv müraciətlər — cədvəldə status dəyişəndə səhifə yenilənmədən özü dəyişir."""
    t = LANG_DICT[lang]
    netice = _student_get_rows(fin_kod)
    _ff = st.session_state.pop("cancel_frag_flash", None)
    if _ff: (st.success if _ff[0] == "ok" else st.error)(_ff[1])
    st.markdown(CANCEL_BTN_CSS, unsafe_allow_html=True)
    st.caption(f"{LIVE_TXT.get(lang, LIVE_TXT['AZE'])} {_now_baku().strftime('%H:%M:%S')}")
    if netice is None or netice.empty: return
    aktiv, _hazir = _student_split(netice)
    if not aktiv: return
    st.markdown(f"### {t['active_req']}")
    for _idx, (row, status) in enumerate(aktiv):
        tarix_raw = str(get_column_value(row, ["Müraciət qeydiyyat tarixi:", "Müraciət qeydiyyat tarixi", "Zaman damgası"]))
        tarix = tarix_raw.replace("Müraciətin qeydə alındığı tarix və saat:", "").strip()
        tip = str(get_column_value(row, ["Müraciət", "Sənədin növü"])).strip()
        status = _student_status_override(fin_kod, tarix_raw, tip, status)
        yer = get_column_value(row, ["Arayışın təqdim olunacağı yer", "Arayışın təqdim olunacağı yer."])
        vaxt = get_column_value(row, ["Müraciətin dəyişmə vaxtı", "Müraciətin dəyişmə vaxtı:"])

        time_html = f'<div class="time-badge">🔄 {vaxt}</div>' if vaxt != "—" else ""
        yer_html = f'<div class="card-text"><b>{t["submit_to"]}:</b> {yer}</div>' if not any(x in str(tip).lower() for x in ["transkript", "transcript"]) else ""
        _tk = get_transcript_kind(row, tip)
        kind_html = f'<div class="card-text"><b>{t["transcript_kind"]}:</b> {_tk}</div>' if _tk else ""

        if any(x in str(tip).lower() for x in ["transkript", "transcript"]): est_days = t["est_transcript"]
        elif any(x in str(yer).lower() for x in ["səfir", "sefir", "embassy", "посольство"]): est_days = t["est_embassy"]
        else: est_days = t["est_normal"]

        cancel_html = ""   # ləğv düyməsi kartın altında st.button ilə göstərilir
        est_time_html = f'<div class="est-time-box">⏳ <span><b>{t["est_time_label"]}</b> {est_days}</span></div>'
        _is_cancelled = is_cancelled_by_admin(status)
        _card_cls = "request-card cancelled-blink" if _is_cancelled else ("request-card cancelled-self" if is_cancelled_by_student(status) else "request-card")
        st.markdown(f'<div class="{_card_cls}"><div class="card-text"><b>{t["req_date"]}:</b> {tarix}</div><div class="card-text"><b>{t["doc_type"]}:</b> {tip}</div>{kind_html}{yer_html}{est_time_html}<div class="status-row">{get_status_badge_html(status, lang)} {time_html}</div>{cancel_html}</div>', unsafe_allow_html=True)
        if is_accepted_status(status):
            _c_l, _c_r = st.columns([3, 2])
            with _c_r:
                if st.button(t["cancel_btn"], key=f"cancel_btn_{_idx}", use_container_width=True):
                    _cancel_request_now(fin_kod, tarix_raw, tip)
        # Ləğv səbəbi — kartdan ayrı, ayrıca blokda (yalnız 'Müraciətiniz ləğv edildi.' statusunda; tələbə özü ləğv edibsə göstərilmir)
        if _is_cancelled:
            _m1, _m2 = CANCEL_MAIL_TXT.get(lang, CANCEL_MAIL_TXT["AZE"])
            _mail = get_student_mail(row)
            _mail_part = f" (<b>{_mp_html(_mail)}</b>)" if _mail else ""
            st.markdown(f'<div class="cancel-reason-box" style="margin:-8px 0 22px 0;">📧 {_m1}{_mail_part}. {_m2}</div>', unsafe_allow_html=True)

@_fragment(run_every=LIVE_REFRESH_SECONDS)
def student_completed_fragment(fin_kod, lang):
    """Hazır (tamamlanmış) müraciətlər və təhvil statusu — avtomatik yenilənir."""
    t = LANG_DICT[lang]
    netice = _student_get_rows(fin_kod)
    if netice is None or netice.empty: return
    _aktiv, hazir = _student_split(netice)
    if not hazir: return
    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown(f"### {t['completed_req']}")
    st.markdown(f'<div class="pickup-location-box">{t["pickup_info"]}</div>', unsafe_allow_html=True)
    for row, status in hazir:
        tarix_raw = str(get_column_value(row, ["Müraciət qeydiyyat tarixi:", "Müraciət qeydiyyat tarixi"]))
        tarix = tarix_raw.replace("Müraciətin qeydə alındığı tarix və saat:", "").strip()
        tip = str(get_column_value(row, ["Müraciət", "Sənədin növü"])).strip()
        yer = get_column_value(row, ["Arayışın təqdim olunacağı yer", "Arayışın təqdim olunacağı yer."])
        vaxt = get_column_value(row, ["Müraciətin dəyişmə vaxtı", "Müraciətin dəyişmə vaxtı:"])
        tehvil_status = get_column_value(row, ["Təhvil", "Sənədin təhvil statusu"])
        tehvil_saati = get_column_value(row, ["Təhvil saatı", "Təhvil vaxtı", "Təhvil tarixi"])

        if tehvil_saati == "—": tehvil_saati = vaxt
        time_html = f'<div class="time-badge">🔄 {vaxt}</div>' if vaxt != "—" else ""
        yer_html = f'<div class="card-text"><b>{t["submit_to"]}:</b> {yer}</div>' if not any(x in str(tip).lower() for x in ["transkript", "transcript"]) else ""
        _tk = get_transcript_kind(row, tip)
        kind_html = f'<div class="card-text"><b>{t["transcript_kind"]}:</b> {_tk}</div>' if _tk else ""

        handover_html = ""
        if tehvil_status != "—":
            if any(x in str(tehvil_status).lower() for x in ["verildi", "handed over", "выдано"]):
                if tehvil_saati != "—": handover_html = f'<div class="badge-given-combined">🤝 <b>{t["given"]}</b> <span style="opacity:0.6; margin: 0 4px;">|</span> 🕒 {tehvil_saati}</div>'
                else: handover_html = f'<div class="badge-given-combined">🤝 <b>{t["given"]}</b></div>'
            else:
                handover_html = f'<div class="handover-badge badge-waiting">⏳ {t["waiting"]}</div>'

        st.markdown(f'<div class="completed-card"><div class="card-text"><b>{t["req_date"]}:</b> {tarix}</div><div class="card-text"><b>{t["doc_type"]}:</b> {tip}</div>{kind_html}{yer_html}<div class="status-row">{get_status_badge_html(status)} {time_html}</div>{handover_html}</div>', unsafe_allow_html=True)


# --- SESSION STATE ---
if "lang" not in st.session_state: st.session_state.lang = "AZE"
if "has_searched" not in st.session_state: st.session_state.has_searched = False
if "fin_input" not in st.session_state: st.session_state.fin_input = ""
if "admin_logged_in" not in st.session_state: st.session_state.admin_logged_in = False
if "exec_user" not in st.session_state: st.session_state.exec_user = None
if "student_auth" not in st.session_state: st.session_state.student_auth = None   # giriş edilmiş tələbənin FİN-i
if "new_req_open" not in st.session_state: st.session_state.new_req_open = False   # "Yeni müraciət" bölməsi açıqdır?
if "welcome_toast" not in st.session_state: st.session_state.welcome_toast = None   # giriş bildirişi (bir dəfə göstərilir)
if "pw_setup_fin" not in st.session_state: st.session_state.pw_setup_fin = None   # ilk giriş: şifrə təyin edilən FİN
if "pending_cancel" not in st.session_state: st.session_state.pending_cancel = None   # ləğv linki: şifrə təsdiqlənəndən sonra icra olunur

SHEET_URL = "https://docs.google.com/spreadsheets/d/1-5vqN47B5hhhTG8yOZsbho7PISwxF8xUNLAm06w10JU/edit?usp=sharing"

# ====================== TƏLƏBƏ BAZASI VƏ GİRİŞ ======================
# Bütün tələbələrin olduğu vərəq (tab) — müraciət cədvəli ilə EYNİ Google Sheet faylının içindəki "baza" vərəqi.
# Vərəqin adı Google Sheet-in altındakı tab adı ilə eyni olmalıdır (Baza / baza / BAZA yazılışları yoxlanılır).
STUDENT_BASE_SHEET = "Baza"
STUDENT_BASE_URL = ""            # (ixtiyari) adla tapılmasa, baza vərəqinin tam linkini (gid=... ilə) bura yazın
STUDENT_BASE_GID = ""            # (ən dəqiq üsul) Baza vərəqinin gid nömrəsi: tabı açanda ünvan sətrindəki ...#gid=123456 → "123456"
STUDENT_BASE_TTL = 60            # baza neçə saniyədən bir yenilənsin
REQUEST_FORM_URL = "https://forms.gle/dnFSFg6TUXQ1nrv66"
REQUEST_FORM_EMBED_URL = "https://docs.google.com/forms/d/e/1FAIpQLSe4FuD-Ec-r3wDu_-jLwHx8nIJJ6XRuhNCSZauBnPx8J_0LqA/viewform?embedded=true"

# ---- PORTALDAN YENİ MÜRACİƏT (test mərhələsi) ----
NATIVE_REQUEST_FINS = {"7F2M5ZN"}     # yalnız bu FİN-lər portaldan müraciət edir (digərləri Google Form-a gedir)
NATIVE_REQUEST_ALL = True             # bütün tələbələr portaldan müraciət edir
TRANSCRIPT_KINDS = ["Gerbli möhürlü", "Adi möhürlü"]
NATIVE_NO_REQ_TXT = {
    "AZE": "📭 <b>Hazırda aktiv müraciətiniz yoxdur.</b> Yeni müraciət göndərmək üçün yuxarıdakı «➕ Yeni müraciət» düyməsinə basın.",
    "EN": "📭 <b>You have no active requests at the moment.</b> To submit a new one, press the «➕ New request» button above.",
    "RU": "📭 <b>У вас сейчас нет активных заявок.</b> Чтобы подать новую, нажмите кнопку «➕ Новая заявка» выше.",
}

LOGIN_TXT = {
    "AZE": {"note": "ℹ️ <b>Qeyd:</b> Hələlik şifrə yerinə burada FİN kodu <b>böyük hərflərlə</b> yazın (şifrədə hərf böyüklüyü nəzərə alınır). Yaxın zamanda şifrələr təyin olunacaq.",
            "label": "Şifrə", "placeholder": "Şifrənizi daxil edin", "btn": "🔓 Daxil ol",
            "wrong": "❌ Şifrə yanlışdır. Hələlik şifrə FİN kodunuzdur (böyük hərflərlə).",
            "no_req": "📭 <b>Hazırda aktiv müraciətiniz yoxdur.</b> Yeni müraciət göndərmək üçün <a href=\"{url}\" target=\"_blank\">Müraciət formasına keçin</a>."},
    "EN": {"note": "ℹ️ <b>Note:</b> For now, enter your FIN code here instead of a password, in <b>capital letters</b> (the password is case-sensitive). Passwords will be assigned soon.",
           "label": "Password", "placeholder": "Enter your password", "btn": "🔓 Log in",
           "wrong": "❌ Wrong password. For now your password is your FIN code (in capital letters).",
           "no_req": "📭 <b>You have no active requests at the moment.</b> To submit a new request, <a href=\"{url}\" target=\"_blank\">open the request form</a>."},
    "RU": {"note": "ℹ️ <b>Примечание:</b> Пока что вместо пароля введите здесь ваш FIN-код <b>заглавными буквами</b> (в пароле регистр учитывается). Пароли будут назначены в ближайшее время.",
           "label": "Пароль", "placeholder": "Введите пароль", "btn": "🔓 Войти",
           "wrong": "❌ Неверный пароль. Пока что ваш пароль — это FIN-код (заглавными буквами).",
           "no_req": "📭 <b>У вас сейчас нет активных заявок.</b> Чтобы подать новую заявку, <a href=\"{url}\" target=\"_blank\">откройте форму заявки</a>."},
}

def _find_fin_col_loose(df):
    """FİN sütununu tapır (İ / I fərqinə baxmadan)."""
    cols = [(c, normalize_az(c)) for c in df.columns]
    for c, n in cols:
        if "fin" in n and "kod" in n: return c
    for c, n in cols:
        if "fin" in n: return c
    return None

def _parse_student_base_df(raw):
    """Başlıq sətirini (içində 'FİN' olan) ilk 10 sətirdə özü tapır."""
    for i in range(min(10, len(raw))):
        cells = [str(c) if pd.notna(c) else "" for c in raw.iloc[i]]
        if any("fin" in normalize_az(c) and len(c) < 40 for c in cells):
            body = raw.iloc[i + 1:].copy()
            body.columns = [c.strip() if c.strip() else f"Unnamed: {j}" for j, c in enumerate(cells)]
            return body.reset_index(drop=True)
    return None

def _parse_student_base_csv(content):
    import io
    return _parse_student_base_df(pd.read_csv(io.BytesIO(content), header=None, dtype=str))

def _read_xlsx_sheet(content, names):
    """Google Sheet-in .xlsx nüsxəsindən adı verilən vərəqi MƏTN kimi oxuyur (əlavə kitabxana tələb etmir).
    Bu üsul vərəqin gid-ini tələb etmir və qarışıq tipli sütunlarda (rəqəm + mətn) xana itirmir."""
    import io, zipfile
    import xml.etree.ElementTree as ET
    M = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    z = zipfile.ZipFile(io.BytesIO(content))
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    rels = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
    wanted = {n.strip().lower() for n in names}
    target = None
    for sh in wb.find(f"{{{M}}}sheets"):
        if (sh.get("name") or "").strip().lower() in wanted:
            target = rels.get(sh.get(f"{{{R}}}id"))
            break
    if not target: return None
    path = target.lstrip("/") if target.startswith("/") else "xl/" + target
    sst = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall(f"{{{M}}}si"):
            sst.append("".join(t.text or "" for t in si.iter(f"{{{M}}}t")))
    def col_index(ref):
        n = 0
        for ch in re.match(r"[A-Z]+", ref).group(0): n = n * 26 + ord(ch) - 64
        return n - 1
    rows = []
    for row in ET.fromstring(z.read(path)).iter(f"{{{M}}}row"):
        cells = {}
        for c in row.findall(f"{{{M}}}c"):
            t, v = c.get("t"), c.find(f"{{{M}}}v")
            if t == "inlineStr":
                isel = c.find(f"{{{M}}}is")
                val = "".join(x.text or "" for x in isel.iter(f"{{{M}}}t")) if isel is not None else ""
            elif v is None or v.text is None: val = ""
            elif t == "s": val = sst[int(v.text)]
            elif t == "b": val = "TRUE" if v.text == "1" else "FALSE"
            else:
                val = v.text
                if re.fullmatch(r"-?\d+\.0+", val): val = val.split(".")[0]
            cells[col_index(c.get("r"))] = val
        rows.append(cells)
    width = max((max(r) for r in rows if r), default=-1) + 1
    return pd.DataFrame([[r.get(i, "") for i in range(width)] for r in rows], dtype=str)

def _discover_sheet_gid(sheet_id, names):
    """Vərəq adından onun gid-ini tapmağa çalışır (Google-un htmlview səhifəsindən). Tapılmasa None."""
    import requests
    try:
        r = requests.get(f"https://docs.google.com/spreadsheets/d/{sheet_id}/htmlview", timeout=(5, 20))
        r.raise_for_status()
        html = r.text
    except Exception:
        return None
    for name in names:
        n = re.escape(name)
        pats = [
            r'sheet-button-(\d+)[^>]*>\s*(?:<[^>]+>\s*)*' + n + r'\s*<',
            r'gid=(\d+)["\\\']?[^>]{0,200}>\s*(?:<[^>]+>\s*)*' + n + r'\s*<',
            r'\\?"' + n + r'\\?"[^{}]{0,300}?gid\\?"?\s*[:=]\s*\\?"?(\d+)',
            r'gid\\?"?\s*[:=]\s*\\?"?(\d+)[^{}]{0,300}?\\?"' + n + r'\\?"',
        ]
        for pat in pats:
            mm = re.search(pat, html, re.IGNORECASE)
            if mm: return mm.group(1)
    return None

def _fetch_student_base():
    """Baza vərəqini oxuyur. Sıra: 1) verilmiş gid/link, 2) adından tapılan gid (export — bütün xanalar mətn kimi gəlir),
    3) ad ilə gviz (qeyd: gviz qarışıq tipli sütunlarda, məs. qrup nömrələri + mətn, bəzi xanaları boş qaytara bilir)."""
    import urllib.parse
    import requests
    m = re.search(r"/spreadsheets/d/([^/]+)", SHEET_URL)
    if not m: return None
    sheet_id = m.group(1)
    base_export = f"https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=csv"
    names = list(dict.fromkeys([STUDENT_BASE_SHEET, STUDENT_BASE_SHEET.capitalize(), STUDENT_BASE_SHEET.upper(), STUDENT_BASE_SHEET.lower()]))
    attempts = []   # (təsvir, url)
    if STUDENT_BASE_URL.strip():
        mm = re.search(r"/spreadsheets/d/([^/]+)", STUDENT_BASE_URL)
        g = re.search(r"gid=(\d+)", STUDENT_BASE_URL)
        if mm: attempts.append((f"link gid={g.group(1) if g else '-'}", f"https://docs.google.com/spreadsheets/d/{mm.group(1)}/export?format=csv" + (f"&gid={g.group(1)}" if g else "")))
    if str(STUDENT_BASE_GID).strip():
        attempts.append((f"gid={STUDENT_BASE_GID}", f"{base_export}&gid={str(STUDENT_BASE_GID).strip()}"))
    else:
        found = _discover_sheet_gid(sheet_id, names)
        if found: attempts.append((f"avto-gid={found}", f"{base_export}&gid={found}"))
    store = _data_store()
    for label, u in attempts:
        try:
            r = requests.get(u + f"&cb={int(time.time())}", timeout=(5, 20))
            r.raise_for_status()
            df = _parse_student_base_csv(r.content)
            if df is not None:
                store["base_src"] = label
                return df
        except Exception:
            continue
    # adla (gid tələb etmir, xanalar mətn kimi gəlir): bütün faylı .xlsx kimi çəkib "Baza" vərəqini oxuyur
    try:
        r = requests.get(f"{base_export.replace('format=csv', 'format=xlsx')}&cb={int(time.time())}", timeout=(5, 40))
        r.raise_for_status()
        raw = _read_xlsx_sheet(r.content, names)
        df = _parse_student_base_df(raw) if raw is not None else None
        if df is not None:
            store["base_src"] = f"xlsx:{STUDENT_BASE_SHEET}"
            return df
    except Exception:
        pass
    # son çarə: gviz (qarışıq tipli sütunlarda bəzi xanalar boş gələ bilər)
    for name in names:
        try:
            u = f"https://docs.google.com/spreadsheets/d/{sheet_id}/gviz/tq?tqx=out:csv&headers=0&sheet={urllib.parse.quote(name)}&cb={int(time.time())}"
            r = requests.get(u, timeout=(5, 20))
            r.raise_for_status()
            df = _parse_student_base_csv(r.content)
            if df is not None:
                store["base_src"] = f"gviz:{name}"
                return df
        except Exception:
            continue
    return None

def load_student_base():
    """Baza cədvəli (köhnəlibsə köhnəni dərhal verir, yenisini arxa planda gətirir). Qurulmayıbsa/oxunmursa None."""
    import threading
    store = _data_store()
    with store["lock"]:
        b = store.setdefault("base", {"df": None, "ts": 0.0, "refreshing": False})
        df = b["df"]
        start_bg = df is not None and (time.time() - b["ts"]) >= STUDENT_BASE_TTL and not b["refreshing"]
        if start_bg: b["refreshing"] = True

    def _run():
        try:
            new = _fetch_student_base()
            if new is not None: new = _apply_pw_overrides(new)
            with store["lock"]:
                if new is not None: b["df"] = new
                b["ts"] = time.time()
        except Exception:
            with store["lock"]:
                if b["df"] is not None: b["ts"] = time.time()
        finally:
            with store["lock"]: b["refreshing"] = False

    if df is not None:
        if start_bg: threading.Thread(target=_run, daemon=True).start()
        return df
    _run()
    return b["df"]

def get_base_student(fin_kod):
    """(baza_oxundu, tələbə_sətri) — baza oxunmursa (False, None)."""
    bdf = load_student_base()
    if bdf is None or bdf.empty: return False, None
    fc = _find_fin_col_loose(bdf)
    if fc is None: return False, None
    mask = bdf[fc].fillna("").astype(str).str.strip().str.upper() == fin_kod
    return True, (bdf[mask].iloc[0] if mask.any() else None)

def student_has_access(fin_kod, req_df):
    """Tələbə bazadadırsa True. Baza qurulmayıbsa — köhnə qayda: FİN müraciət cədvəlində olmalıdır."""
    avail, row = get_base_student(fin_kod)
    if avail: return row is not None
    if req_df is None or req_df.empty: return False
    fc = find_fin_column(req_df)
    if fc is None: return False
    return bool((req_df[fc].fillna("").astype(str).str.strip().str.upper() == fin_kod).any())

# ====================== ŞİFRƏ: HASH, QAYDA, İLK GİRİŞ ======================
# Şifrə Baza vərəqinin password_hash sütununda PBKDF2-SHA256 hash kimi saxlanılır (düz mətn yazılmır).
# İlk girişdə şifrə yerinə FİN kodu yazılır, sonra tələbə öz şifrəsini təyin edir.
PW_MIN_LEN = 8
PW_HASH_ITER = 200_000
PW_COMMON = {"password", "parol1234", "sifre1234", "12345678", "123456789", "qwerty123", "abc12345", "bdu2026"}
PW_OVERRIDE_TTL = 600   # yazılmış hash Google Sheet-də görünənə qədər neçə saniyə yaddaşda saxlanılsın

PW_SETUP_TXT = {
    "AZE": {
        "login_note": "ℹ️ Şifrənizi daxil edin.",
        "first_note": "🔐 <b>İlk giriş:</b> şifrə yerinə FİN kodunuzu yazın. Növbəti addımda öz şifrənizi təyin edəcəksiniz.",
        "wrong": "❌ Şifrə yanlışdır.",
        "setup_note": "🔐 <b>Şifrə təyin edin.</b> Bu şifrə bundan sonra girişiniz üçün istifadə olunacaq. Şifrəni heç kimlə paylaşmayın.",
        "new_label": "Yeni şifrə", "new_ph": "Yeni şifrənizi yazın",
        "new2_label": "Yeni şifrəni təkrar yazın", "new2_ph": "Şifrəni bir daha yazın",
        "btn": "🔓 Şifrəni təyin et",
        "rules": "Şifrə ən azı 8 simvoldan ibarət olmalı, həm hərf, həm rəqəm daxil etməli və FİN kodunuzu ehtiva etməməlidir.",
        "mismatch": "❌ Yazdığınız şifrələr eyni deyil.",
        "pw_short": "❌ Şifrə ən azı 8 simvoldan ibarət olmalıdır.",
        "pw_weak": "❌ Şifrə həddindən artıq sadədir. Həm hərf, həm rəqəm daxil edin və daha mürəkkəb şifrə seçin.",
        "pw_has_fin": "❌ Şifrə FİN kodunuzu ehtiva etməməlidir.",
        "save_err": "❌ Şifrə yadda saxlanılmadı ({err}). Yenidən cəhd edin.",
        "save_warn": "⚠️ Şifrə hələ sistemdə saxlanılmadı. Bu dəfə daxil ola bilərsiniz; növbəti girişdə şifrəni yenidən təyin etməli olacaqsınız.",
    },
    "EN": {
        "login_note": "ℹ️ Enter your password.",
        "first_note": "🔐 <b>First login:</b> enter your FIN code as the password. In the next step you will set your own password.",
        "wrong": "❌ Wrong password.",
        "setup_note": "🔐 <b>Set your password:</b> you will use it to log in from now on. Do not share it with anyone.",
        "new_label": "New password", "new_ph": "Enter your new password",
        "new2_label": "Repeat new password", "new2_ph": "Enter the password again",
        "btn": "🔓 Set password",
        "rules": "The password must be at least 8 characters, contain both letters and digits, and must not contain your FIN code.",
        "mismatch": "❌ Passwords do not match.",
        "pw_short": "❌ The password must be at least 8 characters.",
        "pw_weak": "❌ The password is too simple. Use both letters and digits and choose something stronger.",
        "pw_has_fin": "❌ The password must not contain your FIN code.",
        "save_err": "❌ The password could not be saved ({err}). Please try again.",
        "save_warn": "⚠️ The password could not be saved in the system yet. You can enter this time; you will be asked to set the password again on next login.",
    },
    "RU": {
        "login_note": "ℹ️ Введите ваш пароль.",
        "first_note": "🔐 <b>Первый вход:</b> введите FIN-код в качестве пароля. На следующем шаге вы зададите свой пароль.",
        "wrong": "❌ Неверный пароль.",
        "setup_note": "🔐 <b>Задайте пароль:</b> он будет использоваться для входа. Никому его не сообщайте.",
        "new_label": "Новый пароль", "new_ph": "Введите новый пароль",
        "new2_label": "Повторите новый пароль", "new2_ph": "Введите пароль ещё раз",
        "btn": "🔓 Задать пароль",
        "rules": "Пароль должен быть не короче 8 символов, содержать буквы и цифры и не должен включать ваш FIN-код.",
        "mismatch": "❌ Пароли не совпадают.",
        "pw_short": "❌ Пароль должен содержать не менее 8 символов.",
        "pw_weak": "❌ Пароль слишком простой. Используйте буквы и цифры и выберите более надёжный.",
        "pw_has_fin": "❌ Пароль не должен содержать ваш FIN-код.",
        "save_err": "❌ Не удалось сохранить пароль ({err}). Попробуйте ещё раз.",
        "save_warn": "⚠️ Пароль пока не сохранён в системе. В этот раз вы можете войти; при следующем входе пароль нужно будет задать снова.",
    },
}

def _hash_password(pw):
    """PBKDF2-SHA256 (təsadüfi duz ilə): 'pbkdf2_sha256$iter$salt$hash' formatı."""
    import hashlib, secrets, base64
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", str(pw).encode("utf-8"), salt, PW_HASH_ITER)
    return f"pbkdf2_sha256${PW_HASH_ITER}${base64.b64encode(salt).decode()}${base64.b64encode(dk).decode()}"

def _verify_password(pw, stored):
    import hashlib, hmac, base64
    try:
        algo, it, salt_b64, dk_b64 = str(stored).strip().split("$")
        if algo != "pbkdf2_sha256": return False
        dk = hashlib.pbkdf2_hmac("sha256", str(pw).encode("utf-8"), base64.b64decode(salt_b64), int(it))
        return hmac.compare_digest(dk, base64.b64decode(dk_b64))
    except Exception:
        return False

def _base_pw_hash(row):
    """Baza sətrindəki password_hash ('' = hələ şifrə təyin edilməyib)."""
    if row is None: return ""
    for i, c in enumerate(row.index):
        n = normalize_az(c)
        if "password" in n and "hash" in n:
            v = row.iloc[i]
            return "" if pd.isna(v) else str(v).strip()
    return ""

PW_HASH_PREFIX = "pbkdf2_sha256$"

def _stored_pw_state(base_row):
    """password_hash xanasının vəziyyəti: (vəziyyət, saxlanılan_dəyər).
    'setup' — xana boşdur: ilk giriş. Şifrə yerinə FİN kodu yazılır, sonra tələbə öz şifrəsini təyin edir.
    'hash'  — PBKDF2 hash yazılıb: şifrə hash ilə yoxlanılır.
    'plain' — admin xanaya düz mətn parol yazıb (hash olmaya bilər): şifrə həmin mətnlə tam eyni olmalıdır."""
    stored = _base_pw_hash(base_row)
    if not stored: return "setup", ""
    if stored.startswith(PW_HASH_PREFIX): return "hash", stored
    return "plain", stored

def student_needs_password_setup(base_row):
    """Tələbə bazadadır, amma password_hash boşdur — şifrə təyin etmə (ilk giriş) lazımdır."""
    return base_row is not None and _stored_pw_state(base_row)[0] == "setup"

def validate_new_password(pw, fin_kod):
    """(ok, xəta_açarı). Qayda: min 8 simvol, həm hərf, həm rəqəm, FİN-i ehtiva etməməli, sadə/təkrar simvol olmamalı."""
    pw = str(pw)
    if len(pw) < PW_MIN_LEN: return False, "pw_short"
    if not re.search(r"[^\W\d_]", pw) or not re.search(r"\d", pw): return False, "pw_weak"
    if fin_kod and str(fin_kod).lower() in pw.lower(): return False, "pw_has_fin"
    if len(set(pw)) < 4 or pw.lower() in PW_COMMON: return False, "pw_weak"
    return True, ""

def check_student_password(fin_kod, password, base_row=None):
    """Giriş yoxlanışı password_hash-a görə:
    - boşdursa: ilk giriş, şifrə FİN koddur (böyük hərflə yazılır);
    - hash-dirsa: şifrə hash ilə yoxlanılır;
    - düz mətndirsə (admin yazıb): şifrə həmin mətnlə tam eyni olmalıdır."""
    import hmac
    pw = str(password).strip()
    state, stored = _stored_pw_state(base_row)
    if state == "hash":
        return _verify_password(pw, stored)
    if state == "plain":
        return hmac.compare_digest(pw.encode("utf-8"), stored.encode("utf-8"))
    return hmac.compare_digest(pw.encode("utf-8"), str(fin_kod).strip().encode("utf-8"))

def set_password_in_sheet(fin_kod, pw_hash):
    """Apps Script-ə 'set_password' sorğusu: hash Baza vərəqinin password_hash sütununa yazılır. (ok, xəta)"""
    if not CANCEL_WEBHOOK_URL:
        return False, "Apps Script qoşulmayıb"
    try:
        import requests
        payload = {
            "token": CANCEL_TOKEN,
            "action": "set_password",
            "fin": str(fin_kod).strip().upper(),
            "password_hash": pw_hash,
        }
        r = requests.post(CANCEL_WEBHOOK_URL, json=payload, timeout=25)
        data = r.json()
        return (True, "") if data.get("ok") else (False, data.get("error", "naməlum xəta"))
    except Exception as e:
        return False, str(e)

def _apply_pw_overrides(df):
    """Google Sheet hələ köhnə dəyəri göstərirsə, son dəyişikliyi (yeni hash və ya sıfırlama) cədvələ tətbiq edir.
    Qeyd: (yeni, əvvəlki, vaxt). Cədvəldə hələ 'əvvəlki' dəyər varsa → 'yeni' qoyulur.
    Cədvəl artıq yenilənibsə (yeni dəyər və ya başqa dəyər varsa) qeyd silinir — əl ilə edilən dəyişiklik qalib gəlir."""
    chg = _data_store().get("pw_chg", {})
    if not chg or df is None or df.empty: return df
    fc = _find_fin_col_loose(df)
    if fc is None: return df
    df = df.copy()
    pc = next((c for c in df.columns if "password" in normalize_az(c) and "hash" in normalize_az(c)), None)
    if pc is None:
        pc = "password_hash"
        df[pc] = ""
    fins = df[fc].fillna("").astype(str).str.strip().str.upper()
    now = time.time()
    for fin, (new_val, prev_vals, ts) in list(chg.items()):
        if now - ts > PW_OVERRIDE_TTL:
            chg.pop(fin, None); continue
        mask = fins == fin
        if not mask.any():
            continue
        cur = df.loc[mask, pc].fillna("").astype(str).str.strip().iloc[0]
        if cur in prev_vals:
            df.loc[mask, pc] = new_val
        else:
            chg.pop(fin, None)
    return df

def _record_change(fin_kod, new_val, prev_val):
    store = _data_store()
    with store["lock"]:
        chg = store.setdefault("pw_chg", {})
        prevs = {prev_val}
        old_e = chg.get(fin_kod)
        if old_e:   # əvvəlki zəncirdəki köhnə dəyərlər də qəbul olunur (export gecikəndə)
            prevs |= set(old_e[1]) | {old_e[0]}
        prevs.discard(new_val)
        chg[fin_kod] = (new_val, frozenset(prevs), time.time())
        b = store.get("base")
        if b and b.get("df") is not None:
            b["df"] = _apply_pw_overrides(b["df"])

def _remember_password(fin_kod, pw_hash, prev_hash=""):
    """Yeni hash-i yaddaşa yazır: sheet yenilənənə qədər tələbə köhnə vəziyyətə qayıtmasın."""
    _record_change(fin_kod, pw_hash, prev_hash)

def reset_password_in_sheet(fin_kod):
    """Apps Script-ə 'reset_password' sorğusu: Baza-da password_hash boşaldılır. (ok, xəta)"""
    if not CANCEL_WEBHOOK_URL:
        return False, "Apps Script qoşulmayıb"
    try:
        import requests
        payload = {"token": CANCEL_TOKEN, "action": "reset_password", "fin": str(fin_kod).strip().upper()}
        r = requests.post(CANCEL_WEBHOOK_URL, json=payload, timeout=25)
        data = r.json()
        return (True, "") if data.get("ok") else (False, data.get("error", "naməlum xəta"))
    except Exception as e:
        return False, str(e)

def _remember_reset(fin_kod, old_hash):
    """Sıfırlamanı yaddaşa yazır: cədvəl hələ köhnə hash-i göstərsə, cache-də boş görünür."""
    _record_change(fin_kod, "", old_hash)

def _base_tutor_value(row):
    """Baza sətrindəki tyutor adı (mail sütunu istisna olmaqla)."""
    if row is None: return None
    for i, c in enumerate(row.index):
        n = normalize_az(c)
        if "tyutor" in n and "mail" not in n:
            return row.iloc[i]
    return None

def _tutor_blank(v):
    """Tyutor xanası boşdurmu (None / NaN / boş mətn)."""
    if v is None: return True
    if not isinstance(v, str) and pd.isna(v): return True
    return str(v).strip() == ""

def _student_tutor_values(base_row, fin_kod):
    """Tələbənin tyutor adı: əvvəl Baza-dakı Tyutor sütunundan; o boşdursa müraciət cədvəlindən."""
    val = _base_tutor_value(base_row) if base_row is not None else None
    if not _tutor_blank(val):
        return [val]
    try:
        df = load_data(SHEET_URL)
        fc = _find_fin_col_loose(df)
        tc = find_tutor_column(df)
        if fc is None or tc is None: return []
        m = df[fc].fillna("").astype(str).str.strip().str.upper() == fin_kod
        return df.loc[m, tc].tolist()
    except Exception:
        return []

def tutor_student_relation(base_row, tutor_name, fin_kod=""):
    """'own' — tələbə bu tyutorundur; 'covered' — məzuniyyətdəki həmkarının tələbəsidir (müvəqqəti əvəz); None — heç biri."""
    if base_row is None: return None
    vals = _student_tutor_values(base_row, fin_kod)
    if any(tutor_name_matches(v, tutor_name) for v in vals): return "own"
    for vac in vacationers_covered_by(tutor_name):
        if any(tutor_name_matches(v, vac) for v in vals): return "covered"
    return None

def tutor_owns_student(base_row, tutor_name, fin_kod=""):
    return tutor_student_relation(base_row, tutor_name, fin_kod) is not None

def _nr_grid_html(cells):
    """Məlumat kartları (nr-grid) — tyutor paneli üçün."""
    grid = "".join(f'<div class="nr-cell"><div class="nr-lbl">{html_lib.escape(str(k))}</div>'
                   f'<div class="nr-val">{html_lib.escape(str(v)) if v else "—"}</div></div>' for k, v in cells)
    return NR_CSS + f'<div class="nr-grid">{grid}</div>'

def render_tutor_password_reset(user_name, q):
    """Tyutor axtarış qutusuna FİN yazanda: öz (və ya məzuniyyətdəki həmkarının) tələbəsinin məlumatı və şifrəni sıfırlamaq."""
    fin = str(q or "").strip().upper()
    if not fin: return
    _ok, brow = get_base_student(fin)
    if brow is None:
        # Baza-da yoxdursa, tyutor adı müraciət cədvəlində varmı yoxlanılır (yalnız xəbərdarlıq üçün)
        vals = _student_tutor_values(None, fin)
        covered_names = vacationers_covered_by(user_name)
        if any(tutor_name_matches(v, user_name) for v in vals) or any(tutor_name_matches(v, vac) for v in vals for vac in covered_names):
            st.caption("⚠️ Bu FİN Baza cədvəlində tapılmadı, ona görə şifrə buradan sıfırlanmır. Administratorla əlaqə saxlayın.")
        return
    rel = tutor_student_relation(brow, user_name, fin)
    if rel is None:
        return
    fields = get_base_student_fields(brow)
    name = fields.get("ad", "—")
    tutors = ", ".join(str(v).strip() for v in _student_tutor_values(brow, fin) if not _tutor_blank(v))
    has_pw = not student_needs_password_setup(brow)
    cells = [("Ad, soyad", name), ("FİN kodu", fin), ("Təhsil səviyyəsi", fields.get("seviyye", "")),
             ("Kurs", fields.get("kurs", "")), ("Təhsil forması", fields.get("forma", "")), ("İxtisas", fields.get("ixtisas", "")),
             ("Qrup / ixtisaslaşma", fields.get("qrup", "")), ("Bölmə", fields.get("bolme", "")),
             ("Ödəniş forması", fields.get("odenis", "")), ("Tyutor", tutors)]
    with st.container():
        st.markdown(_nr_grid_html(cells), unsafe_allow_html=True)
        if rel == "covered": st.caption("🌸 Müvəqqəti dəstək: məzuniyyətdəki həmkarınızın tələbəsi")
        if not has_pw:
            # Hash boşdur: yenilənəcək şifrə yoxdur, yalnız vəziyyət göstərilir
            st.caption("🔓 Şifrə təyin olunmayıb")
            return
        st.caption("🔐 Şifrə təyin olunub")
        if st.session_state.get("reset_confirm") != fin:
            if st.button("🔑 Şifrəni yenilə", key="tutor_reset_btn"):
                st.session_state.reset_confirm = fin
                st.rerun()
        else:
            st.warning("Tələbənin şifrəsi silinəcək. Tələbə FİN kodu ilə yenidən daxil olub öz şifrəsini təyin edəcək. Davam edilsin?")
            c1, c2 = st.columns(2)
            with c1:
                if st.button("✅ Bəli, yenilə", key="tutor_reset_yes", use_container_width=True):
                    _, _brow2 = get_base_student(fin)
                    if tutor_student_relation(_brow2, user_name, fin) is None:
                        st.session_state.exec_flash = ("err", "Bu tələbə sizin siyahınızda deyil.")
                    else:
                        ok, err = reset_password_in_sheet(fin)
                        if ok:
                            _remember_reset(fin, _base_pw_hash(_brow2))
                            st.session_state.exec_flash = ("ok", f"{name} üçün şifrə sıfırlandı. Tələbə FİN kodu ilə daxil olub yeni şifrə təyin edəcək.")
                        else:
                            st.session_state.exec_flash = ("err", f"Sıfırlama alınmadı: {err}")
                    st.session_state.reset_confirm = None
                    st.rerun()
            with c2:
                if st.button("Ləğv et", key="tutor_reset_no", use_container_width=True):
                    st.session_state.reset_confirm = None
                    st.rerun()

# ====================== TƏLƏBƏ GİRİŞİ: İSTİFADƏÇİ ADI (FİN) + ŞİFRƏ ======================
LOGIN_UI_TXT = {
    "AZE": {
        "intro_short": "Sənəd müraciətlərinizin statusunu izləmək üçün daxil olun.",
        "intro": "<b>FİN kodu</b> böyük hərflərlə yazılır. <b>Şifrə</b> özünüz təyin etdiyiniz şifrədir. Hələ şifrə təyin etməmisinizsə, şifrə yerinə FİN kodunuzu yazın.",
                "user_label": "FİN kodu", "user_ph": "FİN kodunuzu yazın",
        "pw_label": "Şifrə", "pw_ph": "Şifrənizi yazın",
        "btn": "🔓 Daxil ol",
        "wrong": "⚠️ Şifrə yanlışdır. Zəhmət olmasa təyin etdiyiniz şifrə ilə daxil olun.",
        "first_wrong": "⚠️ Şifrə yanlışdır. Hələ şifrə təyin etməmisiniz, ona görə şifrə yerinə FİN kodunuzu böyük hərflərlə yazın.",
        "forgot_btn": "❓ Şifrəni unutdum",
        "forgot_title": "🔐 Şifrənizi yeniləmək",
        "forgot_text": "Şifrəni yeniləmə funksiyası hazırda avtomatlaşdırma prosesindədir. Bu müddətdə şifrənizin yenilənməsi üçün qrup nümayəndənizə müraciət edin.",
        "logout": "🚪 Çıxış",
    },
    "EN": {
        "intro_short": "Sign in to track the status of your document requests.",
        "intro": "Enter your <b>FIN code</b> in capital letters and the <b>password you set</b>. If you have not set a password yet, enter your FIN code as the password.",
                "user_label": "FIN code", "user_ph": "Enter your FIN code",
        "pw_label": "Password", "pw_ph": "Enter your password",
        "btn": "🔓 Sign in",
        "wrong": "⚠️ Wrong password. Please sign in with the password you set.",
        "first_wrong": "⚠️ Wrong password. You have not set a password yet, so enter your FIN code in capital letters as the password.",
        "forgot_btn": "❓ Forgot password",
        "forgot_title": "🔐 Reset your password",
        "forgot_text": "Password reset is currently being automated. In the meantime, please contact your group representative to have your password reset.",
        "logout": "🚪 Sign out",
    },
    "RU": {
        "intro_short": "Войдите, чтобы отслеживать статус ваших заявок на документы.",
        "intro": "Введите <b>ФИН-код</b> заглавными буквами и <b>установленный вами пароль</b>. Если пароль ещё не задан, введите ФИН-код в поле пароля.",
                "user_label": "ФИН-код", "user_ph": "Введите ФИН-код",
        "pw_label": "Пароль", "pw_ph": "Введите пароль",
        "btn": "🔓 Войти",
        "wrong": "⚠️ Неверный пароль. Войдите с установленным вами паролем.",
        "first_wrong": "⚠️ Неверный пароль. Пароль ещё не задан, поэтому введите ФИН-код заглавными буквами в поле пароля.",
        "forgot_btn": "❓ Забыли пароль?",
        "forgot_title": "🔐 Сброс пароля",
        "forgot_text": "Сброс пароля сейчас автоматизируется. До запуска этой функции обратитесь к представителю вашей группы, чтобы пароль сбросили.",
        "logout": "🚪 Выйти",
    },
}

def _student_logout():
    """Çıxış düyməsi (callback): sessiyanı və giriş sahələrini təmizləyir."""
    st.session_state.student_auth = None
    st.session_state.welcome_toast = None
    st.session_state.pw_setup_fin = None
    st.session_state.pw_doc = None
    st.session_state.pw_doc_auto_done = False
    st.session_state.login_msg = None
    st.session_state.login_fail_fin = None
    st.session_state.forgot_open = False
    st.session_state.new_req_open = False
    st.session_state.has_searched = False
    st.session_state.fin_input = ""
    st.session_state["login_fin_in"] = ""
    st.session_state["login_pw_in"] = ""

def _render_login_stage(fin_kod, df, t, lang):
    """Giriş formasından sonra: qeydiyyatda olmayan FİN, ilk giriş şifrə təyini, yanlış şifrə və parol unutma."""
    _lx = LOGIN_UI_TXT.get(lang, LOGIN_UI_TXT["AZE"])
    if not fin_kod:
        st.warning(t["warn_empty"]); return
    if not student_has_access(fin_kod, df):
        render_alert_box(t["notfound_warning"].format(fin=fin_kod), icon="❌", tone="blink-red"); return
    _, _brow = get_base_student(fin_kod)
    if st.session_state.get("pw_setup_fin") == fin_kod and student_needs_password_setup(_brow):
        _render_password_setup(fin_kod, _brow, lang); return
    msg = st.session_state.get("login_msg")
    if msg and msg[0] == "wrong":
        st.error(_lx["wrong"])
    elif msg and msg[0] == "first_wrong":
        st.error(_lx["first_wrong"])
    if st.session_state.get("login_fail_fin") == fin_kod:
        if st.button(_lx["forgot_btn"], key="forgot_btn"):
            st.session_state.forgot_open = True
        if st.session_state.get("forgot_open"):
            st.markdown(f'<div class="info-note-container info-note-blue"><b>{_lx["forgot_title"]}</b><br>{_lx["forgot_text"]}</div>', unsafe_allow_html=True)

# ====================== ŞİFRƏ TƏYİN EDİLDİKDƏN SONRA: GİRİŞ SƏNƏDİ ======================
# Şifrə Baza-ya uğurla yazılandan sonra tələbəyə FİN və yeni şifrəni göstərən sənəd (HTML) avtomatik yüklənir.
# Sənəd yalnız sessiyada saxlanılır və yalnız həmin tələbəyə göstərilir; serverdə fayl yazılmır.
PW_DOC_TXT = {
    "AZE": {
        "card": "✅ <b>Şifrəniz təyin edildi.</b> Giriş məlumatlarınızın sənədi avtomatik yüklənməlidir. Yüklənmədisə aşağıdakı düyməyə basın.",
        "btn": "📄 Giriş sənədini yüklə",
        "title": "Giriş məlumatları", "name": "Ad, soyad", "fin": "Giriş (FİN kodu)", "pw": "Şifrə",
        "note": "Bu sənədi heç kimlə paylaşmayın. Girişdə FİN kodunu böyük hərflərlə, şifrə kimi isə təyin etdiyiniz şifrəni yazın.",
        "date": "Yaradılma tarixi",
    },
    "EN": {
        "card": "✅ <b>Your password has been set.</b> The document with your login details should download automatically. If it did not, press the button below.",
        "btn": "📄 Download login document",
        "title": "Login details", "name": "Full name", "fin": "Login (FIN code)", "pw": "Password",
        "note": "Do not share this document with anyone. To log in, enter your FIN code in capital letters and the password you set.",
        "date": "Created on",
    },
    "RU": {
        "card": "✅ <b>Пароль установлен.</b> Документ с данными для входа должен загрузиться автоматически. Если этого не произошло, нажмите кнопку ниже.",
        "btn": "📄 Скачать документ для входа",
        "title": "Данные для входа", "name": "Фамилия, имя", "fin": "Логин (ФИН-код)", "pw": "Пароль",
        "note": "Не передавайте этот документ никому. Для входа введите ФИН-код заглавными буквами и установленный вами пароль.",
        "date": "Дата создания",
    },
}

PW_DOC_CSS = """
body { margin: 0; background: #ECFDF5; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Arial, sans-serif; color: #064E3B; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
.page { max-width: 560px; margin: 0 auto; padding: 20px 16px 28px; }
.head { background: linear-gradient(135deg, #064E3B 0%, #16A34A 100%); color: #FFFFFF; border-radius: 18px; padding: 26px 20px; text-align: center; box-shadow: 0 12px 26px rgba(22, 163, 74, 0.25); }
.icon { font-size: 40px; margin-bottom: 8px; }
.uni { margin: 0 0 6px; font-size: 20px; font-weight: 900; letter-spacing: 1px; }
.fac { margin: 0; font-size: 13px; font-weight: 600; color: #D1FAE5; line-height: 1.45; }
.card { background: #FFFFFF; border-radius: 18px; padding: 22px 20px; margin-top: 16px; box-shadow: 0 8px 20px rgba(6, 78, 59, 0.10); }
.card h2 { margin: 0 0 14px; font-size: 18px; }
.row { border-left: 5px solid #16A34A; background: #F0FDF4; border-radius: 0 10px 10px 0; padding: 11px 14px; margin-bottom: 12px; }
.lbl { font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.6px; color: #047857; }
.txt { font-size: 16px; font-weight: 700; margin-top: 4px; word-break: break-word; }
.val { font-size: 22px; font-weight: 800; margin-top: 4px; font-family: ui-monospace, Menlo, Consolas, monospace; word-break: break-all; }
.note { font-size: 13px; line-height: 1.6; color: #065F46; background: #FEF3C7; border-radius: 10px; padding: 12px 14px; margin-top: 6px; }
.foot { margin-top: 14px; text-align: center; font-size: 12px; color: #047857; }
@media print { body { background: #FFFFFF; } .page { padding: 0; } .head, .card { box-shadow: none; } }
"""

def build_pw_doc_html(fin_kod, password, name, lang):
    """Giriş sənədinin HTML-i: FİN, yeni şifrə, tələbənin adı və fakültənin adı. Bütün dəyərlər HTML-ə görə qaçırılır."""
    import html as _h
    lg = lang if lang in LANG_DICT else "AZE"
    t, x = LANG_DICT[lg], PW_DOC_TXT[lg]
    hl = {"AZE": "az", "EN": "en", "RU": "ru"}[lg]
    now = datetime.datetime.now(ZoneInfo("Asia/Baku")) if ZoneInfo is not None else datetime.datetime.now()

    def esc(v):
        return _h.escape(str(v), quote=True)

    return f"""<!DOCTYPE html>
<html lang="{hl}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(x['title'])}</title>
<style>{PW_DOC_CSS}</style>
</head>
<body>
<div class="page">
  <div class="head">
    <div class="icon">🎓</div>
    <p class="uni">{esc(t['uni'])}</p>
    <p class="fac">{esc(t['fac'])}</p>
  </div>
  <div class="card">
    <h2>{esc(x['title'])}</h2>
    <div class="row"><div class="lbl">{esc(x['name'])}</div><div class="txt">{esc(name or '—')}</div></div>
    <div class="row"><div class="lbl">{esc(x['fin'])}</div><div class="val">{esc(fin_kod)}</div></div>
    <div class="row"><div class="lbl">{esc(x['pw'])}</div><div class="val">{esc(password)}</div></div>
    <div class="note">{esc(x['note'])}</div>
  </div>
  <div class="foot">{esc(x['date'])}: {now.strftime('%d.%m.%Y %H:%M')}</div>
</div>
</body>
</html>
"""

# Sənəd düyməsini avtomatik basır (brauzer icazə verərsə). Düymə ehtiyat üçün həmişə görünür.
PW_DOC_AUTO_JS = """<script>
(function(){
  var n = 0, t = setInterval(function(){
    n += 1;
    try {
      var b = window.parent.document.querySelector('.st-key-pw_doc_dl button');
      if (b) { clearInterval(t); setTimeout(function(){ b.click(); }, 500); }
    } catch (e) { clearInterval(t); }
    if (n > 40) clearInterval(t);
  }, 250);
})();
</script>"""

def render_pw_doc_card(doc, lang):
    """Şifrə təyin olunandan sonra: giriş sənədi avtomatik yüklənir, düymə ehtiyat üçündür."""
    x = PW_DOC_TXT.get(lang, PW_DOC_TXT["AZE"])
    st.markdown(f'<div class="info-note-container info-note-blue">{x["card"]}</div>', unsafe_allow_html=True)
    st.download_button(x["btn"], data=doc["bytes"], file_name=doc["filename"], mime="text/html", key="pw_doc_dl", use_container_width=True)
    if not st.session_state.get("pw_doc_auto_done"):
        st.session_state.pw_doc_auto_done = True
        components.html(PW_DOC_AUTO_JS, height=0, width=0)

def _render_password_setup(fin_kod, base_row, lang):
    """İlk girişdə: tələbə öz şifrəsini təyin edir (iki dəfə yazılır), sonra hash Baza-ya yazılır."""
    pt = PW_SETUP_TXT.get(lang, PW_SETUP_TXT["AZE"])
    st.markdown(f'<div class="info-note-container info-note-blue">{pt["setup_note"]}</div>', unsafe_allow_html=True)
    render_pw_reveal("student_newpw_show", lang)
    with st.form("student_setup_form", clear_on_submit=False):
        _p1 = st.text_input(pt["new_label"], key="student_newpw", placeholder=pt["new_ph"], label_visibility="collapsed")
        _p2 = st.text_input(pt["new2_label"], key="student_newpw2", placeholder=pt["new2_ph"], label_visibility="collapsed")
        _go = st.form_submit_button(pt["btn"], use_container_width=True)
    st.caption(pt["rules"])
    if not _go:
        return
    p1, p2 = str(_p1).strip(), str(_p2).strip()
    if p1 != p2:
        st.error(pt["mismatch"]); return
    ok, err_key = validate_new_password(p1, fin_kod)
    if not ok:
        st.error(pt[err_key]); return
    h = _hash_password(p1)
    saved, serr = set_password_in_sheet(fin_kod, h)
    if saved:
        _remember_password(fin_kod, h)
        # Sənəd yalnız şifrə Baza-ya uğurla yazılandan sonra hazırlanır: yazılmayan şifrə sənədə düşməsin
        _doc_name = get_base_student_fields(base_row).get("ad", "")
        st.session_state.pw_doc = {
            "fin": fin_kod,
            "filename": f"giris_melumatlari_{re.sub(r'[^A-Za-z0-9]', '', fin_kod)}.html",
            "bytes": build_pw_doc_html(fin_kod, p1, _doc_name, st.session_state.lang).encode("utf-8"),
        }
        st.session_state.pw_doc_auto_done = False
    else:
        # Hash yazıla bilmədi (Apps Script hələ düzgün işləmir): tələbəni bloklamırıq.
        # Hash yazılmadığı üçün növbəti girişdə şifrə yenidən təyin olunacaq.
        st.session_state.pw_warn = pt["save_warn"]
    st.session_state.pw_setup_fin = None
    st.session_state.student_auth = fin_kod
    st.session_state.welcome_toast = get_welcome_name(base_row) or ""
    st.rerun()

def _base_field(row, exact, kw_groups, exclude=()):
    """Baza sətrindən sahəni tapır: əvvəl dəqiq sütun adları, sonra açar sözlərlə (sütun adı fərqli yazılsa da).
    kw_groups: [["akademik","qrup"], ["=ad"]] — hər qrupda bütün sözlər sütun adında olmalıdır ('=' ilə başlayan söz tam bərabərlik tələb edir)."""
    v = get_column_value(row, exact, default="")
    if str(v).strip():
        return str(v).strip()
    cols = [(c, normalize_az(c).replace(" ", "")) for c in row.index]
    for kws in kw_groups:
        for c, n in cols:
            if any(x in n for x in exclude):
                continue
            if all((n == k[1:]) if k.startswith("=") else (k in n) for k in kws):
                val = row[c]
                if pd.notna(val) and str(val).strip():
                    return str(val).strip()
    return "—"

def get_base_student_fields(row):
    """Bazadakı sütun adlarını portalın sahələrinə uyğunlaşdırır."""
    return {
        "ad": _base_field(row, ["Tələbənin S.A.A", "Tam ad", "Ad", "Ad Soyad", "Soyad Ad"],
                          [["saa"], ["adsoyad"], ["soyadad"], ["soyadi"], ["tamad"], ["telebeninadi"], ["=ad"], ["=ady"], ["fio"]]),
        "ixtisas": _base_field(row, ["İxtisas"], [["=ixtisas"], ["ixtisas"]], exclude=["ixtisaslas", "ixtisaslas"]),
        "seviyye": _base_field(row, ["Təhsil Səviyyəsi", "Təhsil Səviyyəsi:"], [["seviyye"], ["pille"], ["tehsilpille"], ["derece"]]),
        "forma": _base_field(row, ["Təhsil forması"], [["tehsilformasi"], ["tehsilnovu"], ["=forma"]], exclude=["odenis"]),
        # akademik qrup: bakalavrda qrup nömrəsi, magistrda isə ixtisaslaşma həmin sütundan gəlir
        "qrup": _base_field(row, ["Akademik qrup", "Akademik qrup:", "Qrup nömrəsi", "İxtisaslaşma", "Qrup"],
                            [["akademik", "qrup"], ["akademik"], ["qrup", "nomre"], ["=qrup"], ["qrup"], ["ixtisaslasma"]]),
        "kurs": _base_field(row, ["Kurs", "Kursu", "Tədris ili"], [["=kurs"], ["kurs"], ["tedrisili"]]),
        "bolme": _base_field(row, ["Bölmə", "Sektor", "Tədris dili"], [["bolme"], ["sektor"], ["tedrisdili"], ["dil"]]),
        "odenis": _base_field(row, ["Ödəniş forması", "Dövlət/Ödənişli", "Maliyyələşmə", "Təhsilin əsası"],
                              [["odenis"], ["maliyye"], ["tehsilinesasi"], ["dovlet"]]),
    }

NEWREQ_TXT = {
    "AZE": {"btn": "➕ Yeni müraciət", "title": "Yeni müraciət", "badge": "⏳ Tezliklə",
            "text": "Tezliklə müraciətləri birbaşa bu portaldan göndərə biləcəksiniz. Hələlik müraciətinizi aşağıdakı forma ilə göndərin.",
            "form_btn": "📝 Müraciət formasına keçin", "back": "🏠 Əsas menyuya qayıt"},
    "EN": {"btn": "➕ New request", "title": "New request", "badge": "⏳ Coming soon",
           "text": "You will soon be able to submit requests directly from this portal. Until then, please use the form below.",
           "form_btn": "📝 Open the request form", "back": "🏠 Back to main menu"},
    "RU": {"btn": "➕ Новая заявка", "title": "Новая заявка", "badge": "⏳ Скоро",
           "text": "Скоро вы сможете подавать заявки прямо через этот портал. Пока воспользуйтесь формой ниже.",
           "form_btn": "📝 Открыть форму заявки", "back": "🏠 На главную"},
}

WELCOME_TXT = {
    "AZE": ("Xoş gəlmisiniz!", "Xoş gəlmisiniz, {name}!"),
    "EN": ("Welcome!", "Welcome, {name}!"),
    "RU": ("Добро пожаловать!", "Добро пожаловать, {name}!"),
}

def get_welcome_name(base_row):
    """Salamlama üçün tələbənin adı (S.A.A formatında ikinci söz = ad). Baza oxunmursa None."""
    if base_row is None:
        return None
    full = get_base_student_fields(base_row).get("ad", "—")
    if not full or full == "—":
        return None
    parts = str(full).split()
    return parts[1] if len(parts) >= 3 else str(full)

NR_CSS = """<style>
.nr-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:10px;margin:8px 0 6px 0;}
.nr-cell{background:#ffffff;border:1px solid #D1FAE5;border-radius:10px;padding:10px 12px;}
.nr-lbl{font-size:12px;color:#065F46;font-weight:600;margin-bottom:4px;}
.nr-val{font-size:15px;color:#111827;word-break:break-word;}
</style>"""

def native_request_enabled(fin_kod):
    if NATIVE_REQUEST_ALL: return True
    return str(fin_kod or "").strip().upper() in {x.upper() for x in NATIVE_REQUEST_FINS}

def _base_pick(row, pred):
    """Baza sətrindən sütunu ada görə (normalize edilmiş) götürür; boşdursa ''."""
    if row is None: return ""
    for i, c in enumerate(row.index):
        if pred(normalize_az(c)):
            v = row.iloc[i]
            return "" if (not isinstance(v, str) and pd.isna(v)) else str(v).strip()
    return ""

def _parse_bm_rows(raw_rows):
    """BM data sətirlərindən AKTİV müəssisələr: [{'kat': ..., 'ad': ...}].
    Status 'passiv' / 'xeyr' olanlar və statusu boş olanlar çıxarılır. Kateqoriyası boşdursa 'Digər' yazılır."""
    hr = None
    for i in range(min(10, len(raw_rows))):
        heads = [normalize_az(x) for x in raw_rows[i]]
        if any(("muessis" in h or "muassis" in h) for h in heads):
            hr = i; break
    if hr is None:
        raise ValueError('"Müəssisə" başlığı ilk 10 sətirdə tapılmadı')
    hdr = [normalize_az(x) for x in raw_rows[hr]]
    def col(*keys):
        for i, h in enumerate(hdr):
            if any(k in h for k in keys): return i
        return None
    c_mu = col("muessis", "muassis")
    c_kat = col("kateqor")
    c_logo = col("logo")
    c_st = col("status", "aktiv", "veziyy")   # ayrıca status sütunu varsa
    out, seen = [], set()
    for row in raw_rows[hr + 1:]:
        vals = list(row) + [""] * (len(hdr) - len(row))
        ad = str(vals[c_mu]).strip()
        if not ad: continue
        if c_st is not None:
            sv = str(vals[c_st]).strip().lower()
            if "passiv" in sv or "xeyr" in sv: continue
            if not any(w in sv for w in ("aktiv", "bəli", "beli", "yes", "1", "+")): continue
        else:
            # status sütunu yoxdursa: sətirdə 'passiv' sözü olan müəssisələr gizlədilir
            rowtxt = " ".join(str(v).lower() for v in vals)
            if "passiv" in rowtxt or "xeyr" in rowtxt: continue
        kat = (str(vals[c_kat]).strip() if c_kat is not None else "") or "Digər"
        logo = str(vals[c_logo]).strip() if c_logo is not None else ""
        if (kat, ad) in seen: continue
        seen.add((kat, ad)); out.append({"kat": kat, "ad": ad, "logo": logo})
    return out

_LOGO_CACHE = {}

def _logo_ok(url):
    """Logo linki real şəkil qaytarırmı? Nəticə 6 saat yaddaşda saxlanılır."""
    now = time.time()
    hit = _LOGO_CACHE.get(url)
    if hit and now - hit[1] < 21600:
        return hit[0]
    ok = False
    try:
        import requests
        r = requests.get(url, stream=True, timeout=(3, 5), allow_redirects=True)
        ct = str(r.headers.get("content-type", "")).lower()
        ok = (r.status_code == 200 and ct.startswith("image/"))
        r.close()
    except Exception:
        ok = False
    _LOGO_CACHE[url] = (ok, now)
    return ok

@st.cache_data(ttl=15, show_spinner=False)
def load_bm_institutions():
    """BM data: Apps Script (get_bm) vasitəsilə oxunur — vərəqin paylaşım ayarı tələb olunmur.
    Xəta olduqda istisna atılır ki, keş xətanı 2 dəqiqə saxlamasın."""
    import requests
    if not CANCEL_WEBHOOK_URL:
        raise RuntimeError("Apps Script qoşulmayıb")
    r = requests.post(CANCEL_WEBHOOK_URL, json={"token": CANCEL_TOKEN, "action": "get_bm"}, timeout=30)
    data = r.json()
    if not data.get("ok"):
        raise RuntimeError(data.get("error", "naməlum xəta"))
    items = _parse_bm_rows(data.get("rows", []))
    urls = sorted({it["logo"] for it in items if str(it.get("logo", "")).startswith("https://")})
    if urls:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=8) as ex:
            ok_map = dict(zip(urls, ex.map(_logo_ok, urls)))
        for it in items:
            if it.get("logo") and not ok_map.get(it["logo"], False):
                it["logo"] = ""
    return items

def submit_native_request(fields):
    """Apps Script-ə 'new_request' sorğusu: müraciət qeyd olaraq Google Sheet-ə yazılır. (ok, xəta)"""
    if not CANCEL_WEBHOOK_URL:
        return False, "Apps Script qoşulmayıb"
    try:
        import requests
        payload = {"token": CANCEL_TOKEN, "action": "new_request", "fields": fields}
        r = requests.post(CANCEL_WEBHOOK_URL, json=payload, timeout=30)
        data = r.json()
        return (True, "") if data.get("ok") else (False, data.get("error", "naməlum xəta"))
    except Exception as e:
        return False, str(e)

NR_CARD_CSS = """<style>
.nr-hint{font-size:15px;color:#065F46;font-weight:700;margin:16px 0 8px 0;}
[class*="st-key-nr_cat_"] button, [class*="st-key-nr_pick_"] button {
  min-height:50px; border:1px solid #A7F3D0 !important; border-radius:12px !important; background:#ffffff !important;
  color:#065F46 !important; font-weight:600 !important;
}
[class*="st-key-nr_cat_"] button:hover, [class*="st-key-nr_pick_"] button:hover { border-color:#059669 !important; }
.nr-inst-card{background:#ffffff;border:1px solid #D1FAE5;border-radius:12px;padding:12px 10px;min-height:150px;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;box-shadow:0 1px 2px rgba(0,0,0,.04);}
.nr-inst-card.nr-sel{border:2px solid #059669;background:#ECFDF5;}
.nr-inst-logo{width:56px;height:56px;object-fit:contain;border-radius:10px;margin-bottom:8px;background:#F9FAFB;}
.nr-inst-ph{width:56px;height:56px;border-radius:10px;margin-bottom:8px;background:#F3F4F6;display:flex;align-items:center;justify-content:center;font-size:26px;}
.nr-inst-name{font-size:13px;color:#111827;font-weight:600;line-height:1.3;}
.nr-picked{background:#ECFDF5;border:1px solid #059669;border-radius:10px;padding:10px 14px;color:#065F46;font-weight:700;margin:12px 0;}
.st-key-nr_search input, .st-key-nr_custom input { text-transform: none !important; }
.nr-tile{aspect-ratio:1/1;width:100%;max-width:170px;margin:0 auto 8px auto;border-radius:20px;background:#ffffff;border:1px solid #D1FAE5;display:flex;align-items:center;justify-content:center;box-shadow:0 2px 8px rgba(6,95,70,.06);}
.nr-tile-sel{border:2px solid #059669;background:#ECFDF5;}
.nr-inst-card{aspect-ratio:1/1;width:100%;max-width:220px;margin:0 auto 6px auto;min-height:0 !important;padding:14px 12px !important;justify-content:space-between !important;}
.nr-inst-logo{width:96px;height:96px;margin-bottom:10px;}
.nr-inst-ph{width:96px;height:96px;margin-bottom:10px;}
.nr-inst-name{font-size:14px;}
.nr-card-mark{display:none;}
div[data-testid="stVerticalBlockBorderWrapper"]:has(.nr-card-mark){background:#ffffff;border:1px solid #D1FAE5 !important;border-radius:18px !important;box-shadow:0 2px 8px rgba(6,95,70,.06);transition:transform .18s ease, box-shadow .18s ease;}
div[data-testid="stVerticalBlockBorderWrapper"]:has(.nr-card-mark.nr-sel){background:#ECFDF5;border:2px solid #059669 !important;}
@media (prefers-reduced-motion: reduce){[class*="st-key-nr_pick_"] button, [class*="st-key-nr_cat_"] button{transition:none !important;}[class*="st-key-nr_pick_"] button:hover, [class*="st-key-nr_cat_"] button:hover{transform:none !important;}}
</style>"""

_NR_TR = str.maketrans({"ə": "e", "Ə": "e", "ı": "i", "I": "i", "İ": "i", "ö": "o", "Ö": "o",
                        "ü": "u", "Ü": "u", "ç": "c", "Ç": "c", "ş": "s", "Ş": "s", "ğ": "g", "Ğ": "g"})

def _nr_tokens(text):
    """Axtarış üçün: kiçik/böyük hərf və Azərbaycan hərfləri (ə/e, ş/s, ı/i ...) fərqsiz."""
    s = unicodedata.normalize("NFKD", str(text).translate(_NR_TR).lower())
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return re.findall(r"[a-z0-9]+", s)

def _nr_search(items, query, limit=8):
    """Bütün müəssisələr arasında ən uyğun nəticələr: [(global_index, item)]."""
    import difflib
    qt = _nr_tokens(query)
    if not qt: return []
    qfull = " ".join(qt)
    scored = []
    for gi, it in enumerate(items):
        itoks = _nr_tokens(it["ad"])
        full = " ".join(itoks)
        score = 0
        if qfull and qfull in full: score += 100
        for q in qt:
            if any(t.startswith(q) for t in itoks): score += 25
            elif q in full: score += 12
            elif len(q) >= 4:
                best = max((difflib.SequenceMatcher(None, q, t).ratio() for t in itoks), default=0)
                if best >= 0.8: score += 8
        if score > 0:
            scored.append((-score, len(it["ad"]), gi))
    scored.sort()
    return [(gi, items[gi]) for _, _, gi in scored[:limit]]

NR_ICON_SVG = {
    "shield": '<path d="M24 5 L40 11 V23 C40 33 33 40 24 43 C15 40 8 33 8 23 V11 Z"/><path d="M17 24 L22 29 L31 19"/>',
    "coins": '<ellipse cx="24" cy="14" rx="12" ry="5"/><path d="M12 14 V22 C12 24.8 17.4 27 24 27 C30.6 27 36 24.8 36 22 V14"/><path d="M12 22 V30 C12 32.8 17.4 35 24 35 C30.6 35 36 32.8 36 30 V22"/>',
    "building": '<path d="M6 42 H42"/><path d="M10 42 V20"/><path d="M19 42 V20"/><path d="M29 42 V20"/><path d="M38 42 V20"/><path d="M6 19 H42 L24 7 Z"/>',
    "cap": '<path d="M24 10 L44 19 L24 28 L4 19 Z"/><path d="M12 23.5 V32 C12 35 17.5 38 24 38 C30.5 38 36 35 36 32 V23.5"/><path d="M44 19 V30"/>',
    "car": '<path d="M8 30 V22 L13 14 H35 L40 22 V30 Z"/><path d="M8 30 H40"/><circle cx="16" cy="34" r="4"/><circle cx="32" cy="34" r="4"/><path d="M14 22 H34"/>',
    "cross": '<rect x="8" y="8" width="32" height="32" rx="8"/><path d="M24 16 V32"/><path d="M16 24 H32"/>',
    "globe": '<circle cx="24" cy="24" r="16"/><path d="M8 24 H40"/><path d="M24 8 C30 14 30 34 24 40 C18 34 18 14 24 8 Z"/>',
    "flame": '<path d="M24 42 C32 42 36 36 36 29 C36 20 27 17 26 8 C20 13 14 18 14 28 C14 36 18 42 24 42 Z"/>',
    "star": '<path d="M24 6 L29.5 17.5 L42 19 L32.5 27.5 L35 40 L24 33.5 L13 40 L15.5 27.5 L6 19 L18.5 17.5 Z"/>',
    "search": '<circle cx="21" cy="21" r="12"/><path d="M30 30 L40 40"/>',
    "folder": '<path d="M6 14 C6 12 7 11 9 11 H19 L23 15 H39 C41 15 42 16 42 18 V34 C42 36 41 37 39 37 H9 C7 37 6 36 6 34 Z"/>',
}
NR_ICON_COLOR = {"shield": "#B91C1C", "coins": "#B45309", "building": "#047857", "cap": "#4338CA",
                 "car": "#0369A1", "cross": "#BE123C", "globe": "#0F766E", "flame": "#C2410C",
                 "star": "#A16207", "search": "#475569", "folder": "#4B5563"}
# Açar sözlər (kiçik hərf, ə/ş/ı və s. sadələşdirilmiş). Sıra vacibdir: ilk uyğun gələn ikon seçilir.
NR_ICON_RULES = [
    ("shield", ("herbi", "sefer", "mudafi", "ordu", "polis", "herb")),
    ("coins", ("maliyy", "bank", "sigort", "vergi", "kassa", "invest")),
    ("cap", ("tehsil", "universit", "akademi", "mekteb", "kollec", "lisey", "institut")),
    ("car", ("neqliyy", "avtomobil", "demir", "aviasiy", "hava", "yollar", "nəqliyy")),
    ("cross", ("sehiyy", "xestexan", "tibb", "klinik", "apteka")),
    ("globe", ("beynelxalq", "xarici", "sefirlik", "konsulluq", "elcilik", "diaspor")),
    ("flame", ("energ", "neft", "qaz", "socar", "elektrik")),
    ("star", ("medeniyy", "idman", "turizm", "incesenet")),
    ("building", ("dovlet", "nazirl", "agentl", "idare", "icra", "hakimiyy", "belediyy", "komite", "xidmet", "rayon", "shobe")),
]

def _nr_icon_key(cat):
    t = " ".join(_nr_tokens(cat))
    if t == "diger": return "search"
    flat = "".join(_nr_tokens(cat))
    for key, words in NR_ICON_RULES:
        if any(w in flat for w in words): return key
    return "folder"

def _nr_icon_html(cat, size=44):
    key = _nr_icon_key(cat)
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 48 48" fill="none" stroke="currentColor" '
            f'stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" '
            f'style="color:{NR_ICON_COLOR[key]}">{NR_ICON_SVG[key]}</svg>')

def _nr_building_html(size=64):
    """Logo olmayan müəssisə üçün bina ikonu."""
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 48 48" fill="none" stroke="#047857" '
            f'stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
            f'{NR_ICON_SVG["building"]}</svg>')

def _nr_tile_html(cat, selected=False):
    cls = "nr-tile nr-tile-sel" if selected else "nr-tile"
    return f'<div class="{cls}">{_nr_icon_html(cat, 64)}</div>'

def _nr_card_html(m, is_sel):
    logo = str(m.get("logo", "")).strip()
    cls = "nr-inst-card nr-sel" if is_sel else "nr-inst-card"
    if logo.startswith("https://"):
        img = f'<img class="nr-inst-logo" src="{html_lib.escape(logo, quote=True)}" alt="">'
    else:
        img = f'<div class="nr-inst-ph">{_nr_building_html(64)}</div>'
    return f'<div class="{cls}">{img}<div class="nr-inst-name">{html_lib.escape(m["ad"])}</div></div>'

NR_LIVE_JS = """<script>
(function(){
  function bind(){
    try{
      var doc = window.parent.document;
      var inp = doc.querySelector('.st-key-nr_search input');
      if(!inp || inp.dataset.nrLive === '1') return;
      inp.dataset.nrLive = '1';
      var t = null;
      inp.addEventListener('input', function(){
        clearTimeout(t);
        t = setTimeout(function(){
          inp.dispatchEvent(new KeyboardEvent('keydown', {key:'Enter', code:'Enter', keyCode:13, which:13, bubbles:true, cancelable:true}));
        }, 350);
      });
    }catch(e){}
  }
  bind();
  setInterval(bind, 800);
})();
</script>"""

def _nr_select(it):
    st.session_state.nr_pick = {"ad": it["ad"], "logo": it.get("logo", ""), "custom": False}
    st.session_state.nr_mode = None
    st.session_state.nr_scroll = "nr-send-anchor"   # seçimdən sonra səhifə göndər hissəsinə avtomatik çatır

def _nr_svg_uri(key, color=None):
    """Kateqoriya / bina ikonu: düymənin fonu kimi SVG (data URI)."""
    import urllib.parse
    col = color or NR_ICON_COLOR[key]
    svg = (f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 48 48' fill='none' stroke='{col}' "
           f"stroke-width='2.4' stroke-linecap='round' stroke-linejoin='round'>{NR_ICON_SVG[key]}</svg>")
    return 'url("data:image/svg+xml;charset=utf-8,' + urllib.parse.quote(svg, safe="") + '")'

def _nr_logo_uri(logo):
    """Müəssisənin logo linki düymənin fonu kimi (yoxlanmış https link)."""
    import urllib.parse
    return 'url("' + urllib.parse.quote(str(logo), safe=":/?#[]@!$&'()*+,;=%~") + '")'

def _nr_btn_rule(sel, bg, icon=False, selected=False):
    """Kartın içindəki düymə görünən kafeldir: klik sahəsi aydın görünür, mouse gələndə qalxır, seçiləndə yaşıl olur.
    Ad kartın içində, düymənin altında ayrıca yazılır (klikləmək olmur)."""
    bsz = "72px 72px" if icon else "contain"
    pad = "18px" if icon else "12px"
    bgc = "#ECFDF5" if selected else "#ffffff"
    border = "2px solid #059669" if selected else "1px solid #A7F3D0"
    return (f"{sel} button{{aspect-ratio:4/3 !important;width:100% !important;min-height:0 !important;height:auto !important;"
            f"padding:{pad} !important;background-color:{bgc} !important;background-image:{bg} !important;"
            f"background-repeat:no-repeat !important;background-position:center !important;background-size:{bsz} !important;"
            f"background-origin:content-box !important;border:{border} !important;border-radius:16px !important;"
            f"box-shadow:0 2px 8px rgba(6,95,70,.08) !important;color:transparent !important;"
            f"transition:transform .18s ease, box-shadow .18s ease, border-color .18s ease !important;}}"
            f"{sel} button:hover{{transform:translateY(-5px) !important;box-shadow:0 12px 24px rgba(6,95,70,.22) !important;"
            f"border-color:#059669 !important;background-color:{bgc} !important;color:transparent !important;}}"
            f"{sel} button:active{{transform:translateY(-2px) !important;}}")

def _nr_style_block(rules):
    return "<style>" + "".join(rules) + "</style>"

def _nr_label_html(text, selected=False):
    """Kartın içində tam ad: sözlər kəsilmir, klikləmək mümkün deyil. Gizli marker kartın çərçivəsini tapmaq üçündür."""
    tick = '<div style="color:#059669;font-weight:700;font-size:12px;margin-top:2px;">✔ Seçildi</div>' if selected else ""
    mark = '<span class="nr-card-mark' + (' nr-sel' if selected else '') + '"></span>'
    return ('<div style="text-align:center;font-size:14px;color:#111827;font-weight:600;line-height:1.35;'
            'margin:4px 0 10px 0;word-break:break-word;">' + mark + html_lib.escape(str(text)) + tick + '</div>')

def _nr_inst_grid(pairs):
    """Müəssisə kartları: hər kart bir blokdur — logo (və ya bina ikonu) klikləniş sahəsidir, ad eyni blokda yazılır. pairs: [(global_index, item)]."""
    _pk = st.session_state.nr_pick
    sel_gi = next((gi for gi, it in pairs if _pk and not _pk.get("custom") and _pk.get("ad") == it["ad"]), None)
    _rules = []
    for gi, it in pairs:
        logo = str(it.get("logo", "")).strip()
        if logo.startswith("https://"):
            _rules.append(_nr_btn_rule(f".st-key-nr_pick_{gi}", _nr_logo_uri(logo), False, gi == sel_gi))
        else:
            _rules.append(_nr_btn_rule(f".st-key-nr_pick_{gi}", _nr_svg_uri("building", "#047857"), True, gi == sel_gi))
    st.markdown(_nr_style_block(_rules), unsafe_allow_html=True)
    for rs in range(0, len(pairs), 3):
        cols = st.columns(3)
        for j, (gi, it) in enumerate(pairs[rs:rs + 3]):
            is_sel = (gi == sel_gi)
            with cols[j]:
                with st.container(border=True):
                    if st.button("\u200b", key=f"nr_pick_{gi}", use_container_width=True, help=it["ad"]):
                        _nr_select(it)
                        st.rerun()
                    st.markdown(_nr_label_html(it["ad"], is_sel), unsafe_allow_html=True)

# Uğurlu göndərişdən sonra tam ekran bildiriş (3 saniyə), sonra müraciətlər səhifəsinə keçid.
# Overlay valideyn (Streamlit) səhifəsinə yerləşdirilir ki, bütün ekranı tutsun.
NR_SUCCESS_JS = """<script>
(function(){
  var P = window.parent, D = P.document;
  if (D.getElementById('nr-success-ov')) return;
  if (!D.getElementById('nr-success-css')) {
    var css = D.createElement('style'); css.id = 'nr-success-css';
    css.textContent = '#nr-success-ov{position:fixed;inset:0;z-index:100000;display:flex;align-items:center;justify-content:center;background:rgba(6,95,70,.55);backdrop-filter:blur(3px);pointer-events:none;animation:nrOvIn .35s ease-out both;}' +
      '#nr-success-ov.nr-out{animation:nrOvOut .4s ease-in both;}' +
      '.nr-ov-card{background:#ffffff;border-radius:24px;padding:34px 40px;text-align:center;box-shadow:0 20px 60px rgba(0,0,0,.25);max-width:88vw;animation:nrPop .5s cubic-bezier(.2,1.4,.4,1) both;}' +
      '.nr-ov-ic{font-size:64px;line-height:1;}' +
      '.nr-ov-t{font-size:24px;font-weight:800;color:#065F46;margin-top:12px;}' +
      '.nr-ov-s{font-size:15px;color:#374151;margin-top:6px;}' +
      '.nr-conf{position:fixed;top:-24px;width:10px;height:14px;border-radius:2px;animation:nrFall linear forwards;}' +
      '@keyframes nrFall{to{transform:translateY(110vh) rotate(720deg);}}' +
      '@keyframes nrOvIn{from{opacity:0}to{opacity:1}}' +
      '@keyframes nrOvOut{to{opacity:0}}' +
      '@keyframes nrPop{from{transform:scale(.6);opacity:0}to{transform:scale(1);opacity:1}}';
    D.head.appendChild(css);
  }
  var ov = D.createElement('div'); ov.id = 'nr-success-ov';
  ov.innerHTML = '<div class="nr-ov-card"><div class="nr-ov-ic">🎉</div><div class="nr-ov-t">Müraciətiniz qəbul edildi</div>' +
    '<div class="nr-ov-s">Statusunu izləmək üçün müraciətlər səhifəsinə keçirsiniz…</div></div>';
  var colors = ['#10B981','#F59E0B','#3B82F6','#EC4899','#8B5CF6','#EF4444'];
  var reduce = P.matchMedia && P.matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (!reduce) {
    for (var i = 0; i < 46; i++) {
      var c = D.createElement('span'); c.className = 'nr-conf';
      c.style.left = (Math.random() * 100) + 'vw';
      c.style.background = colors[i % colors.length];
      c.style.animationDuration = (2.2 + Math.random() * 1.2) + 's';
      c.style.animationDelay = (Math.random() * 0.5) + 's';
      ov.appendChild(c);
    }
  }
  D.body.appendChild(ov);
  P.setTimeout(function(){ ov.classList.add('nr-out'); }, 2600);
  P.setTimeout(function(){
    ov.remove();
    var b = D.querySelector('.st-key-nr_back button');
    if (b) { b.click(); }
  }, 3000);
})();
</script>"""

def _nr_reset_to_cats():
    """«← Kateqoriyalara qayıt»: axtarış, Digər mətni və seçim təmizlənir, kateqoriya siyahısı açılır."""
    st.session_state.nr_search = ""
    st.session_state.nr_custom = ""
    st.session_state.nr_cat = None
    st.session_state.nr_pick = None
    st.session_state.nr_mode = None
    st.session_state.nr_last_q = ""

def _nr_digar_button(key):
    """«Digər»: siyahıda olmayan müəssisə — adı tələbə özü yazır."""
    if st.button("🔎 Digər — siyahıda yoxdur, adı özüm yazacağam", key=key, use_container_width=True):
        st.session_state.nr_mode = "digar"
        st.session_state.nr_pick = None
        st.session_state.nr_cat = None
        st.rerun()

def _nr_summary_html(cells):
    """Göndərməzdən əvvəl məlumatların səliqəli xülasəsi. cells: [(etiket, dəyər)]."""
    grid = "".join(f'<div class="nr-cell"><div class="nr-lbl">{html_lib.escape(str(k))}</div>'
                   f'<div class="nr-val">{html_lib.escape(str(v)) if v else "—"}</div></div>' for k, v in cells)
    return NR_CSS + f'<div style="font-weight:700;color:#065F46;margin:12px 0 6px 0;">📋 Müraciətin xülasəsi</div><div class="nr-grid">{grid}</div>'

def render_native_request_form(fin_kod, lang):
    """Portaldan yeni müraciət. Müəssisə siyahıdan seçilməlidir (və ya Digər + ad).
    İlk dəfə müraciət edən tələbə əvvəlcə məlumatını təsdiqləyir; təsdiqdən sonra forma açılır."""
    _nr = NEWREQ_TXT.get(lang, NEWREQ_TXT["AZE"])
    for _k, _v in (("nr_cat", None), ("nr_pick", None), ("nr_mode", None), ("nr_last_q", "")):
        st.session_state.setdefault(_k, _v)
    _, brow = get_base_student(fin_kod)
    if brow is None:
        st.error("Məlumatınız tapılmadı. Zəhmət olmasa tyutorunuzla əlaqə saxlayın.")
    else:
        f = get_base_student_fields(brow)
        st.markdown(f'<div class="soon-title" style="margin-bottom:4px;">📝 {_nr["title"]}</div>', unsafe_allow_html=True)
        cells = [("FİN kodu", fin_kod), ("Ad, soyad", f.get("ad", "")), ("Təhsil səviyyəsi", f.get("seviyye", "")),
                 ("Kurs", f.get("kurs", "")), ("Təhsil forması", f.get("forma", "")), ("İxtisas", f.get("ixtisas", "")),
                 ("Qrup / ixtisaslaşma", f.get("qrup", "")), ("Bölmə", f.get("bolme", "")), ("Ödəniş forması", f.get("odenis", ""))]
        grid = "".join(f'<div class="nr-cell"><div class="nr-lbl">{k}</div><div class="nr-val">{v or "—"}</div></div>' for k, v in cells)
        st.markdown(NR_CSS + f'<div class="nr-grid">{grid}</div>', unsafe_allow_html=True)
        st.caption("Bu məlumatlar burada dəyişdirilmir. Səhv varsa tyutorunuzla əlaqə saxlayın.")

        # İlk müraciət: məlumat burada təsdiqlənir, təsdiqdən sonra forma açılır
        try:
            _prev = _student_get_rows(fin_kod)
        except Exception:
            _prev = None
        _first = not ((_prev is not None and not _prev.empty) or fin_kod in st.session_state.get("nr_sent_fins", set()))
        _gate_open = True
        if _first:
            st.markdown('<div style="font-size:14px;color:#065F46;background:#ECFDF5;border:1px solid #A7F3D0;border-radius:10px;padding:10px 14px;margin:8px 0;">👋 Bu, sizin <b>ilk müraciətinizdir</b>. Yuxarıdakı məlumatlarınızı (ad, soyad, FİN kodu) diqqətlə oxuyun və təsdiq edin.</div>', unsafe_allow_html=True)
            _gate_open = st.checkbox("Məlumatlarımı oxudum, düzgündür və təsdiq edirəm", key="nr_confirm")

        if _gate_open:
            yer, kind, yer_custom = "", "", False
            tip = st.radio("Müraciət növü", ["Arayış", "Transkript"], horizontal=True, key="nr_tip")
            if tip == "Arayış":
                st.markdown(NR_CARD_CSS, unsafe_allow_html=True)
                components.html(NR_LIVE_JS, height=0)
                try:
                    items, bm_err = load_bm_institutions(), ""
                except Exception as _e:
                    items, bm_err = [], str(_e)
                if bm_err:
                    st.error(f"Müəssisə siyahısı alınmadı: {bm_err}")
                else:
                    st.markdown('<div class="nr-hint">🔎 Müəssisənin adını yazın — nəticələr yazdıqca görünəcək</div>', unsafe_allow_html=True)
                    _q = str(st.text_input("Axtarış", key="nr_search", placeholder="Məsələn: SOCAR, bank, nəqliyyat...",
                                           label_visibility="collapsed")).strip()
                    # Axtarış dəyişəndə əvvəlki seçim sıfırlanır — hər dəfə yenidən seçmək lazımdır
                    if _q != st.session_state.nr_last_q:
                        st.session_state.nr_last_q = _q
                        st.session_state.nr_pick = None
                        st.session_state.nr_mode = None

                    if _q:
                        st.button("← Kateqoriyalara qayıt", key="nr_back_cats_s", on_click=_nr_reset_to_cats, use_container_width=True)
                        results = _nr_search(items, _q)
                        if results:
                            st.caption(f"Ən uyğun nəticələr ({len(results)})")
                            _nr_inst_grid(results)
                        else:
                            st.info("Bu adla müəssisə tapılmadı. Aşağıdakı «Digər» düyməsinə basıb adı yazın.")
                        _nr_digar_button("nr_digar_s")
                    else:
                        cats = sorted({i["kat"] for i in items if i["kat"] != "Digər"})   # Sheet-də kateqoriya dəyişəndə / əlavə olunanda avtomatik
                        all_cats = cats + ["Digər"]
                        cat_sel = st.session_state.nr_cat
                        if cat_sel and cat_sel not in all_cats:   # kateqoriya Sheet-də silinib və ya adı dəyişib
                            st.session_state.nr_cat = None
                            cat_sel = None
                        if not cat_sel:
                            st.markdown('<div class="nr-hint">📂 Kateqoriya seçin</div>', unsafe_allow_html=True)
                            st.markdown('<div style="font-size:14px;color:#374151;margin:-4px 0 10px 0;">Əgər müəssisə siyahıda yoxdursa, burdan müraciət edin: aşağıdakı <b>Digər</b> kafelini seçib müəssisənin adını yazın.</div>', unsafe_allow_html=True)
                            st.markdown(_nr_style_block([_nr_btn_rule(f".st-key-nr_cat_{ci}", _nr_svg_uri(_nr_icon_key(c)), True)
                                                         for ci, c in enumerate(all_cats)]), unsafe_allow_html=True)
                            for rs in range(0, len(all_cats), 3):
                                cols = st.columns(3)
                                for j, cat in enumerate(all_cats[rs:rs + 3]):
                                    label = "Digər (siyahıda yoxdur)" if cat == "Digər" else cat
                                    with cols[j]:
                                        with st.container(border=True):
                                            if st.button("\u200b", key=f"nr_cat_{rs + j}", use_container_width=True, help=label):
                                                st.session_state.nr_cat = cat
                                                st.session_state.nr_pick = None
                                                st.session_state.nr_mode = "digar" if cat == "Digər" else None
                                                st.rerun()
                                            st.markdown(_nr_label_html(label), unsafe_allow_html=True)
                        else:
                            if st.button("← Kateqoriyalara qayıt", key="nr_back_cat", use_container_width=True):
                                st.session_state.nr_cat = None
                                st.session_state.nr_pick = None
                                st.session_state.nr_mode = None
                                st.rerun()
                            pairs = [(gi, it) for gi, it in enumerate(items) if it["kat"] == cat_sel]
                            if pairs:
                                st.markdown(f'<div class="nr-hint">🏛️ {html_lib.escape(cat_sel)} — müəssisəni seçin</div>', unsafe_allow_html=True)
                                _nr_inst_grid(pairs)
                            elif cat_sel == "Digər":
                                st.info("Bu kateqoriyada siyahıda müəssisə yoxdur. Aşağıda müəssisənin adını özünüz yazın.")
                            else:
                                st.info("Bu kateqoriyada müəssisə yoxdur.")
                    # Digər rejimi: adı tələbə özü yazır (yalnız boş olmaması yoxlanılır)
                    if st.session_state.nr_mode == "digar":
                        st.markdown('<div class="nr-hint">✏️ Müəssisənin rəsmi adını qeyd edin</div>', unsafe_allow_html=True)
                        _custom = str(st.text_input("Müəssisənin rəsmi adı", key="nr_custom", placeholder="Müəssisənin tam və rəsmi adını yazın",
                                                    label_visibility="collapsed")).strip()
                        if _custom:
                            st.session_state.nr_pick = {"ad": _custom, "logo": "", "custom": True}
                        else:
                            st.session_state.nr_pick = None
                            st.caption("Müəssisənin rəsmi adını yazın.")

                    st.markdown('<div id="nr-send-anchor" style="position:relative; top:-80px; height:0;"></div>', unsafe_allow_html=True)
                    if st.session_state.nr_pick:
                        yer = st.session_state.nr_pick["ad"]
                        yer_custom = bool(st.session_state.nr_pick.get("custom"))
            else:
                kind = st.radio("Transkriptin növü", TRANSCRIPT_KINDS, key="nr_kind")

            if st.button("⬆ Yuxarıya qayıt", key="nr_top_btn", use_container_width=True):
                st.session_state.nr_scroll = "__top__"
            _wait = 60 - (time.time() - st.session_state.get("nr_last_sent", 0))
            _ready = (tip == "Arayış" and bool(yer)) or (tip == "Transkript" and bool(kind))
            if _ready:
                # Göndərməzdən əvvəl səliqəli xülasə: ad, soyad, FİN, təqdim olunacağı yer
                _sum_cells = [("Ad, soyad", f.get("ad", "")), ("FİN kodu", fin_kod), ("Müraciət növü", tip)]
                if tip == "Arayış":
                    _sum_cells.append(("Arayışın təqdim olunacağı yer" + (" (Digər)" if yer_custom else ""), yer))
                else:
                    _sum_cells.append(("Transkriptin növü", kind))
                st.markdown(_nr_summary_html(_sum_cells), unsafe_allow_html=True)
                if tip == "Arayış" and st.button("✖ Seçimi ləğv et", key="nr_clear", use_container_width=True):
                    st.session_state.nr_pick = None
                    st.session_state.nr_mode = None
                    st.rerun()
            if _wait > 0:
                st.info(f"Müraciətiniz artıq göndərilib. {int(_wait)} saniyə sonra yenidən göndərə bilərsiniz.")
            elif not _ready:
                st.caption("Müraciət göndərmək üçün siyahıdan müəssisə seçin və ya «Digər» ilə adını yazın.")
            elif st.button("✅ Müraciəti göndər", key="nr_send", use_container_width=True):
                payload = {
                    "fin": fin_kod, "ad": f.get("ad", ""), "seviyye": f.get("seviyye", ""), "kurs": f.get("kurs", ""),
                    "forma": f.get("forma", ""), "ixtisas": f.get("ixtisas", ""), "qrup": f.get("qrup", ""),
                    "bolme": f.get("bolme", ""), "odenis": f.get("odenis", ""),
                    "tip": tip, "yer": yer if tip == "Arayış" else "", "tr_kind": kind if tip == "Transkript" else "",
                    "tyutor": _base_pick(brow, lambda n: "tyutor" in n and "mail" not in n),
                    "tyutor_mail": _base_pick(brow, lambda n: "tyutor" in n and "mail" in n),
                    "mail": _base_pick(brow, lambda n: n == "mail"),
                }
                ok, err = submit_native_request(payload)
                if ok:
                    st.session_state.nr_last_sent = time.time()
                    st.session_state["nr_sent_fins"] = set(st.session_state.get("nr_sent_fins", set())) | {fin_kod}
                    st.session_state.nr_pick = None
                    st.session_state.nr_mode = None
                    st.session_state.nr_cat = None
                    load_data.clear()
                    st.success("✅ Müraciətiniz qəbul edildi.")
                    components.html(NR_SUCCESS_JS, height=0)
                else:
                    st.error(f"Müraciət göndərilmədi: {err}")

    if st.button(_nr["back"], key="nr_back", use_container_width=True):
        st.session_state.new_req_open = False
        st.rerun()
    _sc = st.session_state.pop("nr_scroll", None)
    if _sc: _nav_scroll(_sc)

def render_new_request_soon(lang):
    """'Yeni müraciət' — hələlik 'yaxında aktiv olacaq' səhifəsi; düymə ilə ana menyuya (nəticələr səhifəsinə) qayıdır."""
    _n = NEWREQ_TXT.get(lang, NEWREQ_TXT["AZE"])
    _intro = {
        "AZE": "Müraciətinizi aşağıdakı formanı doldurmaqla göndərin. FİN kodunuzu diqqətlə yazın.",
        "EN": "Submit your request by filling in the form below. Please enter your FIN code carefully.",
        "RU": "Отправьте заявку, заполнив форму ниже. Внимательно введите свой FIN-код.",
    }.get(lang, "")
    st.markdown(f'''
    <div class="soon-card" style="padding:24px 20px 20px;">
        <div class="soon-icon" style="font-size:42px;">📝</div>
        <div class="soon-title">{_n["title"]}</div>
        <div class="soon-text">{_intro}</div>
    </div>
    ''', unsafe_allow_html=True)
    components.iframe(REQUEST_FORM_EMBED_URL, height=900, scrolling=True)
    st.markdown(
        f'<a href="{REQUEST_FORM_URL}" target="_blank" rel="noopener noreferrer" '
        'style="display:block;text-align:center;text-decoration:none;background:#10B981;color:#ffffff;'
        'font-weight:700;font-size:16px;padding:13px 16px;border-radius:10px;margin:0 0 12px 0;">'
        f'{_n["form_btn"]}</a>',
        unsafe_allow_html=True)
    if st.button(_n["back"], key="new_req_back", use_container_width=True):
        st.session_state.new_req_open = False
        st.rerun()

# ============================================================
# --- TƏLƏBƏ KARTI: ÇEVRİLƏN ARXA ÜZ (yalnız dizayn, məntiqə toxunmur) ---
# Kartı klik/toxunuşla fırladanda arxa üzdə tələbələr üçün xoş cümlələr görünür.
# Cümlələr hər səhifə yenilənməsində təsadüfi seçilir və kart arxa üzdə olarkən hər 5 saniyədən bir özü dəyişir.
# ============================================================
STUDENT_QUOTES = {
    "AZE": [
        "🌟 Bu gün atdığın hər kiçik addım sabahkı böyük uğurun təməlidir.",
        "📚 Bilik heç vaxt əlindən alına bilməyən ən dəyərli sərmayədir.",
        "💪 Çətin olan hər dərs səni daha da gücləndirir. Sən bacararsan!",
        "🚀 Özünə inandığın an uğura gedən yol açılır.",
        "🌈 Hər yeni gün yeni bir imkandır, onu dəyərləndir!",
        "☕ Yorulmusansa bir fasilə ver, dərindən nəfəs al və davam et. Sən əladan da əlasan!",
        "🎯 Böyük arzular kiçik və ardıcıl addımlarla gerçəkləşir.",
        "✨ Sən düşündüyündən daha güclü, daha bacarıqlı və daha parlaqsan.",
        "🧠 Səhvlər öyrənməyin bir hissəsidir, hər səhvdən bir dərs çıxar.",
        "🌱 Bu gün əkdiyin zəhmət sabah şirin meyvə verəcək.",
        "🏆 Tələbəlik illəri həyatın ən gözəl və ən dəyərli yolçuluğudur.",
        "😊 Gülümsəməyi unutma, yaxşı əhval ən çətin imtahanı da asanlaşdırır.",
        "📖 Hər səhifə, hər dərs səni arzularına bir addım yaxınlaşdırır.",
        "🤝 Dostlarınla birlikdə öyrənmək yolu həm asan, həm də daha gözəl edir.",
        "🔥 Motivasiyan azalanda intizamın səni irəli aparar.",
        "💡 Maraqlı ol, sual ver, kəşf et. Bilik cəsarətlilərə məxsusdur.",
        "🌞 Səhər nə qədər çətin olsa da, axşam özünlə fəxr edəcəksən.",
        "🎓 Gələcəyin bu gün çalışdığın qədər parlaq olacaq.",
        "🌟 Sən təkcə diplom üçün yox, özünü kəşf etmək üçün oxuyursan.",
        "🕊️ Stress keçicidir, qazandığın bilik isə həmişəlik.",
        "🏔️ Zirvəyə qalxmaq üçün ilk addım həmişə ən vacib addımdır.",
        "💙 Özünə qarşı mehriban ol. Çox çalışırsan və bu mütləq görünür.",
        "📝 İmtahan yalnız bir gündür, bilik isə ömürlük sənindir.",
        "🌻 Hər uğurlu insanın arxasında yorulmadan çalışdığı illər dayanır. Sən də bu yoldasan!",
        "⭐ Bacarıq səndə gizlənib, sadəcə onu üzə çıxarmaq lazımdır.",
        "🎒 Bu gün öyrəndiyin hər şey sabah sənin üçün yeni qapılar açacaq.",
        "💫 Sən bu fakültənin gələcəyisən, çalışmağa davam et!",
        "🧩 Böyük məsələ kiçik hissələrə bölünəndə asanlaşır. Bir-bir irəlilə!",
        "🌙 Yaxşı yuxu da öyrənmənin bir hissəsidir, özünə qayğı göstər.",
        "🎉 Bu gün də uğurlu bir tələbə günü olsun!",
    ],
    "EN": [
        "🌟 Every small step you take today lays the foundation for tomorrow's big success.",
        "📚 Knowledge is the most valuable investment, and no one can ever take it from you.",
        "💪 Every difficult lesson makes you stronger. You've got this!",
        "🚀 The moment you believe in yourself, the road to success opens up.",
        "🌈 Every new day is a new opportunity, make it count!",
        "☕ Feeling tired? Take a break, breathe deeply and keep going. You're doing great!",
        "🎯 Big dreams come true through small, steady steps.",
        "✨ You are stronger, more capable and brighter than you think.",
        "🧠 Mistakes are part of learning, take a lesson from each one.",
        "🌱 The effort you plant today will bear sweet fruit tomorrow.",
        "🏆 Your student years are one of the most wonderful and valuable journeys of life.",
        "😊 Don't forget to smile, a good mood makes even the hardest exam easier.",
        "📖 Every page and every lesson brings you one step closer to your dreams.",
        "🤝 Learning together with friends makes the journey easier and more beautiful.",
        "🔥 When motivation fades, discipline will carry you forward.",
        "💡 Be curious, ask questions, explore. Knowledge belongs to the brave.",
        "🌞 However hard the morning feels, by evening you'll be proud of yourself.",
        "🎓 Your future will shine as brightly as the effort you put in today.",
        "🌟 You're studying not just for a diploma, but to discover who you are.",
        "🕊️ Stress is temporary, but the knowledge you gain stays forever.",
        "🏔️ The first step toward the summit is always the most important one.",
        "💙 Be kind to yourself. You work hard, and it truly shows.",
        "📝 An exam is just one day, your knowledge is yours for life.",
        "🌻 Behind every successful person are years of tireless work. You're on that path too!",
        "⭐ Your talent is already inside you, it just needs to be brought out.",
        "🎒 Everything you learn today will open new doors for you tomorrow.",
        "💫 You are the future of this faculty, keep working hard!",
        "🧩 A big problem becomes easy when split into small pieces. Take it one step at a time!",
        "🌙 Good sleep is part of learning too, take care of yourself.",
        "🎉 Wishing you another successful student day!",
    ],
    "RU": [
        "🌟 Каждый маленький шаг сегодня — основа большого успеха завтра.",
        "📚 Знания — самая ценная инвестиция, которую у тебя никто не отнимет.",
        "💪 Каждый трудный урок делает тебя сильнее. У тебя всё получится!",
        "🚀 В тот момент, когда ты поверишь в себя, откроется путь к успеху.",
        "🌈 Каждый новый день — это новая возможность, цени её!",
        "☕ Устал? Сделай паузу, глубоко вдохни и продолжай. Ты молодец!",
        "🎯 Большие мечты сбываются маленькими и последовательными шагами.",
        "✨ Ты сильнее, способнее и ярче, чем думаешь.",
        "🧠 Ошибки — часть обучения, извлекай урок из каждой.",
        "🌱 Труд, который ты посеял сегодня, завтра принесёт сладкие плоды.",
        "🏆 Студенческие годы — одно из самых прекрасных и ценных путешествий в жизни.",
        "😊 Не забывай улыбаться: хорошее настроение облегчает даже самый сложный экзамен.",
        "📖 Каждая страница и каждый урок приближают тебя к мечте.",
        "🤝 Учиться вместе с друзьями — значит сделать путь легче и красивее.",
        "🔥 Когда мотивация угасает, тебя вперёд ведёт дисциплина.",
        "💡 Будь любопытным, задавай вопросы, исследуй. Знания принадлежат смелым.",
        "🌞 Каким бы трудным ни было утро, вечером ты будешь гордиться собой.",
        "🎓 Твоё будущее будет настолько ярким, насколько ты стараешься сегодня.",
        "🌟 Ты учишься не только ради диплома, но и чтобы открыть самого себя.",
        "🕊️ Стресс проходит, а приобретённые знания остаются навсегда.",
        "🏔️ Первый шаг к вершине всегда самый важный.",
        "💙 Будь добр к себе. Ты много трудишься, и это обязательно заметно.",
        "📝 Экзамен — это всего один день, а знания остаются с тобой на всю жизнь.",
        "🌻 За каждым успешным человеком стоят годы упорного труда. Ты тоже на этом пути!",
        "⭐ Твой талант уже внутри тебя, его нужно лишь раскрыть.",
        "🎒 Всё, чему ты научишься сегодня, завтра откроет перед тобой новые двери.",
        "💫 Ты — будущее этого факультета, продолжай стараться!",
        "🧩 Большая задача становится простой, если разделить её на части. Двигайся шаг за шагом!",
        "🌙 Хороший сон — тоже часть учёбы, позаботься о себе.",
        "🎉 Желаем тебе ещё одного удачного студенческого дня!",
    ],
}

FLIP_TXT = {
    "AZE": {"hint": "↻ Çevir", "aria": "Tələbə kartını çevir",
            "back": "↩ Geri çevirmək üçün kartdan kənara toxun",
            "breathe_title": "Nəfəs məşqi", "in": "Nəfəs al…", "out": "Nəfəs ver…",
            "mission_title": "Günün mini-tapşırığı", "word_title": "Günün ingilis sözü"},
    "EN": {"hint": "↻ Flip", "aria": "Flip the student card",
           "back": "↩ Tap anywhere outside the card to flip it back",
           "breathe_title": "Breathing break", "in": "Breathe in…", "out": "Breathe out…",
           "mission_title": "Mini mission of the day", "word_title": "English word of the day"},
    "RU": {"hint": "↻ Перевернуть", "aria": "Перевернуть студенческую карту",
           "back": "↩ Чтобы перевернуть обратно, коснитесь вне карты",
           "breathe_title": "Дыхательная пауза", "in": "Вдох…", "out": "Выдох…",
           "mission_title": "Мини-задание дня", "word_title": "Английское слово дня"},
}

# Günün mini-tapşırığı: gün dəyişdikcə növbəti tapşırıq göstərilir
STUDENT_MISSIONS = {
    "AZE": [
        "📵 25 dəqiqə telefonsuz fokuslan.", "💧 Bu gün bir stəkan su artıq iç.",
        "🤝 Bir dostuna dərsdə kömək et.", "🚶 10 dəqiqəlik qısa gəzinti et.",
        "📝 Bu gün öyrəndiyin 3 şeyi yaz.", "🗓️ Sabahın planını bu gündən hazırla.",
        "🇬🇧 10 yeni ingilis sözü öyrən.", "🔁 Dərsdən əvvəl 5 dəqiqə təkrar et.",
        "✍️ Bir mühazirə qeydini öz sözlərinlə yenidən yaz.", "🌙 Yatmazdan 30 dəqiqə əvvəl ekrana baxma.",
        "🗣️ Çətin mövzunu bir dostuna izah etməyə çalış.", "📚 Kitabxanada 20 dəqiqə sakitcə oxu.",
        "📖 Bir kitabdan bir fəsil oxu.", "🍫 Bir işi bitirəndən sonra özünə kiçik mükafat ver.",
    ],
    "EN": [
        "📵 Focus for 25 minutes without your phone.", "💧 Drink one extra glass of water today.",
        "🤝 Help a friend with a lesson.", "🚶 Take a short 10-minute walk.",
        "📝 Write down 3 things you learned today.", "🗓️ Plan tomorrow today.",
        "🇬🇧 Learn 10 new English words.", "🔁 Review for 5 minutes before class.",
        "✍️ Rewrite one lecture note in your own words.", "🌙 Stay off screens for 30 minutes before bed.",
        "🗣️ Try explaining a hard topic to a friend.", "📚 Read quietly in the library for 20 minutes.",
        "📖 Read one chapter of a book.", "🍫 Reward yourself with something small after finishing a task.",
    ],
    "RU": [
        "📵 Сосредоточься на 25 минут без телефона.", "💧 Выпей сегодня лишний стакан воды.",
        "🤝 Помоги другу с учёбой.", "🚶 Сделай короткую 10-минутную прогулку.",
        "📝 Запиши 3 вещи, которым ты сегодня научился.", "🗓️ Спланируй завтрашний день уже сегодня.",
        "🇬🇧 Выучи 10 новых английских слов.", "🔁 Повтори материал за 5 минут до занятия.",
        "✍️ Перепиши один конспект лекции своими словами.", "🌙 За 30 минут до сна не смотри в экран.",
        "🗣️ Попробуй объяснить сложную тему другу.", "📚 Почитай 20 минут в тишине в библиотеке.",
        "📖 Прочитай одну главу книги.", "🍫 После завершённого дела порадуй себя чем-нибудь небольшим.",
    ],
}

# Günün ingilis sözü: (söz, AZE tərcüməsi, RU tərcüməsi, EN izahı)
STUDENT_WORDS = [
    ("diligent", "çalışqan", "прилежный", "hard-working and careful"),
    ("curious", "maraqlı, bilməyə can atan", "любознательный", "eager to learn or know something"),
    ("achieve", "nail olmaq", "достигать", "to succeed in reaching a goal"),
    ("knowledge", "bilik", "знание", "what you learn and understand"),
    ("scholarship", "təqaüd", "стипендия", "money given to a student to help pay for study"),
    ("lecture", "mühazirə", "лекция", "a talk given to a class of students"),
    ("deadline", "son tarix", "крайний срок", "the latest time by which something must be done"),
    ("persevere", "çətinliyə baxmayaraq davam etmək", "упорствовать", "to keep trying despite difficulty"),
    ("research", "tədqiqat", "исследование", "careful study to discover new facts"),
    ("graduate", "məzun olmaq", "оканчивать вуз", "to complete a university degree"),
    ("focus", "diqqət, fokuslanmaq", "сосредоточиться", "to give your full attention to something"),
    ("curriculum", "tədris proqramı", "учебный план", "the subjects taught in a course"),
    ("ambition", "hədəf, ambisiya", "амбиция", "a strong wish to succeed"),
    ("resilient", "dözümlü, möhkəm", "стойкий", "able to recover quickly from difficulties"),
    ("thesis", "dissertasiya, buraxılış işi", "дипломная работа", "a long piece of writing for a university degree"),
    ("internship", "təcrübə proqramı", "стажировка", "short-term work experience for students"),
]

STUDENT_QUOTES_VISIBLE = 8      # eyni anda dövrə vuran cümlə sayı (CSS-dəki 40s / 5s ilə uyğun olmalıdır)
STUDENT_QUOTE_SLOT_SEC = 5      # hər cümlənin ekranda qalma müddəti


STUDENT_PROVERBS = {
    "AZE": [
    "Əl əldən üstündür, bilik əlindən.",
    "Bir fikir bir insanı, bir kitab bir ömrü dəyişə bilər.",
    "Ağıl yaşda deyil, başdadır.",
    "Oxuyan qazanar, oxumayan qazanmaz.",
    "Əvvəl düşün, sonra danış.",
    "Səbr acıdır, meyvəsi şirin.",
    "Damlaya-damlaya göl olar.",
    "Hər şeyin əvvəli çətindir.",
    "Bu gün işini sabaha qoyma.",
    "Dost dar gündə tanınar.",
    "Elm xəzinədir, açarı isə səbrdir.",
    "Ağac meyvəsi ilə tanınar.",
    "Əzmkar adam dağı yerindən oynadar.",
    "Yeddi ölç, bir biç.",
    "Bacarıq çalışmaqla artar.",
    "Kim axtarar, o tapar.",
    "Yaxşı söz insanın qanadıdır.",
    "Özgəyə quyu qazan, özü düşər.",
    "Zəhmətsiz heç nə yoxdur.",
    "Çox bilən deyil, düz bilən üstündür.",
    "Gec də olsa, heç vaxtdan yaxşıdır.",
    "Bilməyən soruşar, soruşmayan qalar.",
    "Öyrənmək üçün heç vaxt gec deyil.",
    "Hər çətinlikdən sonra asanlıq gələr.",
    "Qətiyyət olan yerdə yol var.",
    "Sözü az de, işi çox gör.",
    "Bir gün bir ilin qapısıdır.",
    "Gün işığı ilə yatmayan, uğuru qaçırar.",
    "Böyük işlər kiçik addımlarla başlayar.",
    "Dərin quyunun suyu soyuq olar.",
],
    "EN": [
    "Knowledge is the best treasure.",
    "A book can change a whole life.",
    "Wisdom is not in years but in the mind.",
    "He who studies, gains.",
    "Think first, speak later.",
    "Patience is bitter, but its fruit is sweet.",
    "Drop by drop, a lake is made.",
    "Every beginning is hard.",
    "Don't put off today's work until tomorrow.",
    "A friend in need is a friend indeed.",
    "Science is a treasure, patience is its key.",
    "A tree is known by its fruit.",
    "A determined person can move a mountain.",
    "Measure seven times, cut once.",
    "Skill grows with effort.",
    "Who seeks, finds.",
    "A kind word gives wings.",
    "Who digs a pit for others falls in it himself.",
    "Nothing comes without hard work.",
    "Better to know right than to know much.",
    "Better late than never.",
    "He who asks, learns.",
    "It is never too late to learn.",
    "After hardship comes ease.",
    "Where there's a will, there's a way.",
    "Say little, do much.",
    "A day is the gate of a year.",
    "Early birds catch the worm.",
    "Great things begin with small steps.",
    "Still waters run deep.",
],
    "RU": [
    "Знание — лучшее сокровище.",
    "Одна книга может изменить всю жизнь.",
    "Ум не в годах, а в голове.",
    "Кто учится, тот приобретает.",
    "Сначала подумай, потом говори.",
    "Терпение горько, но плод его сладок.",
    "Капля по капле — и озеро.",
    "Всякое начало трудно.",
    "Не откладывай на завтра то, что можно сделать сегодня.",
    "Друг познаётся в беде.",
    "Наука — сокровище, а терпение — ключ к ней.",
    "Дерево узнаётся по плодам.",
    "Упорный человек и гору сдвинет.",
    "Семь раз отмерь, один раз отрежь.",
    "Мастерство растёт с трудом.",
    "Кто ищет, тот найдёт.",
    "Доброе слово — крылья человека.",
    "Не рой другому яму — сам в неё попадёшь.",
    "Без труда не вытащишь и рыбку из пруда.",
    "Лучше знать верно, чем знать много.",
    "Лучше поздно, чем никогда.",
    "Кто спрашивает, тот учится.",
    "Учиться никогда не поздно.",
    "После трудности приходит облегчение.",
    "Где есть желание, там есть путь.",
    "Говори мало, делай много.",
    "День — ворота года.",
    "Кто рано встаёт, тому Бог подаёт.",
    "Большие дела начинаются с малых шагов.",
    "Тихие воды глубоки.",
],
}
PROVERB_TITLE = {"AZE": "📜 Günün atalar sözü", "EN": "📜 Proverb of the day", "RU": "📜 Пословица дня"}


def daily_proverb_html(lang):
    """Hər gün dəyişən atalar sözü (Bakı vaxtı ilə günün sırasına görə seçilir)."""
    try:
        yday = _now_baku().timetuple().tm_yday
    except Exception:
        yday = datetime.date.today().timetuple().tm_yday
    bank = STUDENT_PROVERBS.get(lang, STUDENT_PROVERBS["AZE"])
    text = bank[yday % len(bank)]
    title = PROVERB_TITLE.get(lang, PROVERB_TITLE["AZE"])
    return f'<div class="sc-proverb"><span class="sc-proverb-title">{title}</span>«{html_lib.escape(text)}»</div>'


def student_flip_card_html(front_html, lang):
    """Mövcud tələbə kartını (ön üz) olduğu kimi saxlayır, arxasına xoş cümlələr, nəfəs məşqi,
    günün mini-tapşırığı və günün ingilis sözü olan üz əlavə edir.
    Klik/toxunuşla kart 360°+ fırlanıb arxa üzünü göstərir; kənara toxunanda geri qayıdır."""
    bank = STUDENT_QUOTES.get(lang, STUDENT_QUOTES["AZE"])
    picks = random.sample(bank, min(STUDENT_QUOTES_VISIBLE, len(bank)))
    ft = FLIP_TXT.get(lang, FLIP_TXT["AZE"])
    quotes = "".join(
        f'<div class="sc-quote" style="animation-delay:{i * STUDENT_QUOTE_SLOT_SEC}s;">{html_lib.escape(q)}</div>'
        for i, q in enumerate(picks)
    )

    # günə görə dəyişən mini-tapşırıq və ingilis sözü
    try:
        yday = _now_baku().timetuple().tm_yday
    except Exception:
        yday = datetime.date.today().timetuple().tm_yday
    missions = STUDENT_MISSIONS.get(lang, STUDENT_MISSIONS["AZE"])
    mission = missions[yday % len(missions)]
    word, w_az, w_ru, w_en = STUDENT_WORDS[(yday * 3 + 1) % len(STUDENT_WORDS)]
    w_meaning = {"AZE": w_az, "RU": w_ru}.get(lang, w_en)

    tools = (
        '<div class="sc-tools">'
        '<div class="sc-tool">'
        f'<div class="sc-tool-title">🫁 {ft["breathe_title"]}</div>'
        '<div class="sc-breathe"></div>'
        f'<div class="sc-breathe-label"><span class="sc-ph-a">{ft["in"]}</span><span class="sc-ph-b">{ft["out"]}</span></div>'
        '</div>'
        '<div class="sc-tool">'
        f'<div class="sc-tool-title">🎯 {ft["mission_title"]}</div>'
        f'<div class="sc-tool-text">{html_lib.escape(mission)}</div>'
        '</div>'
        '<div class="sc-tool">'
        f'<div class="sc-tool-title">🇬🇧 {ft["word_title"]}</div>'
        f'<div class="sc-word">{html_lib.escape(word)}</div>'
        f'<div class="sc-tool-text">{html_lib.escape(w_meaning)}</div>'
        '</div>'
        '</div>'
    )

    front = "".join(line.strip() for line in str(front_html).strip().splitlines())
    front = re.sub(r'<div class="student-info-row">.*?</div>', '', front)   # yalnız ad + FİN qalır
    front = re.sub(r'(<div class="student-fin-sub">.*?</div>)', lambda m: m.group(1) + daily_proverb_html(lang), front, count=1)
    front = front.replace('<div class="student-card">', '<div class="student-card id-ticket"><div class="id-chip"></div><div class="id-shine"></div>', 1)   # bilet görünüşü
    return (
        f'<div class="flip-scene" tabindex="0" role="button" aria-label="{ft["aria"]}">'
        '<div class="flip-inner">'
        f'<div class="flip-face flip-front">{front}<div class="flip-hint">{ft["hint"]}</div></div>'
        '<div class="flip-face flip-back"><div class="student-card student-card-back">'
        f'<div class="sc-back-wrap"><div class="sc-quote-stack">{quotes}</div>{tools}'
        f'<div class="sc-back-hint">{ft["back"]}</div></div>'
        '</div></div>'
        '</div></div>'
    )


def render_no_request_block(fin_kod, t, lang):
    """Daxil olub, amma müraciəti olmayan tələbə üçün: kart (bazadan) + 'Aktiv müraciətiniz yoxdur' mesajı."""
    _avail, _row = get_base_student(fin_kod)
    if _row is not None:
        f = get_base_student_fields(_row)
        ad, ixtisas, seviyye, qrup, forma = f["ad"], f["ixtisas"], f["seviyye"], f["qrup"], f["forma"]
        kurs, bolme, odenis = f["kurs"], f["bolme"], f["odenis"]
        # magistr: 'Qrup' əvəzinə 'İxtisaslaşma' yazılır (mövcud məntiq)
        is_magistr = "magistr" in str(seviyye).lower() or "magistr" in str(qrup).lower()
        lbl = t["spec_sub"] if is_magistr else t["group"]
        emo = "📝" if is_magistr else "👥"
        al = str(ad).lower()
        avatar = "👨‍🎓" if ("oğlu" in al or "oglu" in al) else ("👩‍🎓" if ("qızı" in al or "qizi" in al) else "🧑‍🎓")
        level_line = f"{_mp_html(seviyye)} ({_mp_html(forma)})" if forma != "—" else _mp_html(seviyye)
        st.markdown(student_flip_card_html(f'''
        <div class="student-card">
            <div class="student-card-avatar">{avatar}</div>
            <div class="student-card-details">
                <div class="student-name">{_mp_html(ad)}</div>
                <div class="student-fin-sub"><b>{t["fin"]}:</b> {fin_kod}</div>
                <div class="student-info-row"><b>🎯 {t["spec"]}:</b> {_mp_html(ixtisas)}</div>
                <div class="student-info-row"><b>📚 {t["level"]}:</b> {level_line}</div>
                <div class="student-info-row"><b>{emo} {lbl}:</b> {_mp_html(qrup)}</div>
                <div class="student-info-row"><b>📅 {t["course"]}:</b> {_mp_html(kurs)}</div>
                <div class="student-info-row"><b>🏛️ {t["section"]}:</b> {_mp_html(bolme)}</div>
                <div class="student-info-row"><b>🪙 {t["payment"]}:</b> {_mp_html(odenis)}</div>
            </div>
        </div>
        ''', lang), unsafe_allow_html=True)
    _lt = LOGIN_TXT.get(lang, LOGIN_TXT["AZE"])
    if native_request_enabled(fin_kod):
        st.markdown(f'<div class="info-note-container info-note-blue">{NATIVE_NO_REQ_TXT.get(lang, NATIVE_NO_REQ_TXT["AZE"])}</div>', unsafe_allow_html=True)
    else:
        st.markdown(f'<div class="info-note-container info-note-blue">{_lt["no_req"].format(url=REQUEST_FORM_URL)}</div>', unsafe_allow_html=True)

# --- Açılış ekranı: sessiya başına yalnız bir dəfə ---
# Ə/ə, İ/ı, Ğ, Ş, Ç, Ö, Ü hərflərini düzgün çəkən şrift (Georgia-da Ə pis görünürdü)
st.markdown("<style>@import url('https://fonts.googleapis.com/css2?family=Noto+Serif:ital,wght@0,400;0,700;0,800;0,900;1,400;1,700&display=swap');</style>", unsafe_allow_html=True)

if not st.session_state.get("splash_shown"):
    st.session_state.splash_shown = True
    _splash_screen()

st.sidebar.title("Müraciət İzləmə Sistemi")
menu_secim = st.sidebar.radio("Səhifə:", ["Tələbə Portalı", "İdarəetmə Paneli (Admin)", EXEC_PAGE_NAME])

# ----------------------------------------------------
# 1. TƏLƏBƏ PORTALI EKRANI
# ----------------------------------------------------
# --- Tələbə portalının yan panelləri: geniş ekranda mərkəzi sütunun sağında və solunda boş yeri doldurur (dar ekranda və yan panel açıq olanda gizlənir) ---
SIDE_PANEL_TXT = {
    "AZE": {
        "how_t": "Necə istifadə etməli?",
        "steps": ["İstifadəçi adı yerinə FİN kodunuzu yazın", "Şifrə yerinə şəxsi şifrənizi yazın (ilk girişdə FİN kodu)", "İlk girişdə öz şifrənizi təyin edin", "Aktiv və tamamlanmış müraciətlərinizin statusunu izləyin"],
        "fin_t": "FİN kod nədir?",
        "fin_x": "Şəxsiyyət vəsiqəsində göstərilən 7 simvoldan ibarət koddur (rəqəm və latın hərfləri). Giriş zamanı istifadəçi adı kimi yazılır.",
        "about_t": "Beynəlxalq Münasibətlər və İqtisadiyyat fakültəsi",
        "about_x": "35 il elmə, inkişafa və uğura həsr olunan bir tarix – birlikdə yazdığımız keçmiş, birlikdə qurduğumuz gələcək!",
        "sec_t": "Təhlükəsizlik",
        "sec_x": "Şifrə ən azı 8 simvol olmalı, həm hərf, həm rəqəm daxil etməli və FİN kodunu ehtiva etməməlidir. Şifrə böyük-kiçik hərflərə həssasdır. Şifrənizi heç kimlə paylaşmayın.",
    },
    "EN": {
        "how_t": "How to use",
        "steps": ["Enter your FIN code as the username", "Enter your personal password (FIN code on first login)", "On first login, set your own password", "Track the status of your active and completed requests"],
        "fin_t": "What is the FIN code?",
        "fin_x": "A 7-character code shown on your ID card (digits and Latin letters). You enter it as your username.",
        "about_t": "Faculty of International Relations and Economics",
        "about_x": "35 years of history dedicated to science, development and success – a past written together, a future built together!",
        "sec_t": "Security",
        "sec_x": "The password must be at least 8 characters, contain letters and digits, and must not contain your FIN code. It is case-sensitive. Never share your password.",
    },
    "RU": {
        "how_t": "Как пользоваться",
        "steps": ["Введите ФИН-код в поле логина", "Введите личный пароль (при первом входе — ФИН-код)", "При первом входе задайте свой пароль", "Следите за статусом активных и завершённых обращений"],
        "fin_t": "Что такое ФИН-код?",
        "fin_x": "7-значный код на удостоверении личности (цифры и латинские буквы). Вводится как логин.",
        "about_t": "Факультет международных отношений и экономики",
        "about_x": "35 лет истории, посвящённой науке, развитию и успеху – прошлое, написанное вместе, будущее, которое строим вместе!",
        "sec_t": "Безопасность",
        "sec_x": "Пароль должен быть не короче 8 символов, содержать буквы и цифры и не включать ваш ФИН-код. Пароль чувствителен к регистру. Никому не сообщайте пароль.",
    },
}

_SPN_YRS = {"AZE": "İL", "EN": "YEARS", "RU": "ЛЕТ"}

def _student_page_bg_css():
    """Səhifənin fonu: yaşıl qradient + açılış ekranındakı xalça/kilim naxışı (yaşıl). Naxış yalnız kənarlarda tam görünür.
    OXUNAQLILIQ QAYDASI: mərkəzi sütunun arxasına yarı-şəffaf nanə-ağ 'vərəq' qoyulur, beləliklə bütün mətnlər (tab, caption, kart,
    nəticə cədvəli, oyun və s.) naxışdan asılı olmadan oxunaqlı qalır. Əlavə olaraq tərifsiz CSS dəyişənləri verilir və solğun mətn rəngləri tündləşdirilir.
    <style> teqləri OLMADAN yalnız CSS gövdəsini qaytarır; _student_side_panels onu öz <style> blokuna qatır (iki ayrı <style> bloku eyni sətirdə birləşəndə Markdown ikinci blokun CSS-ini mətnə çevirib korlayır)."""
    carpet = _az_tile_uri("carpet", "#047857", 0.55)
    kilim = _az_tile_uri("kilim", "#047857", 0.80)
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
.custom-divider { background: linear-gradient(to right, transparent, rgba(4,120,87,.45), transparent) !important; }
.info-note-container { background-color: rgba(255,255,255,.80) !important; }
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] * { color: #134E4A !important; opacity: 1 !important; }
.stTabs [data-baseweb="tab"][aria-selected="false"] p { color: #134E4A !important; font-weight: 700; }
.stTabs [data-baseweb="tab"][aria-selected="true"] p { color: #047857 !important; font-weight: 800; }
""".replace("__C__", carpet).replace("__K__", kilim)
    return css

def _spn_cards(lang):
    """4 məlumat kartının HTML-i (həm kompüter yan sütunları, həm telefon/planşet bloku eyni kartları işlədir)."""
    p = SIDE_PANEL_TXT.get(lang, SIDE_PANEL_TXT["AZE"])
    steps = "".join(f'<div class="spn-st"><span class="spn-n">{i}</span><span>{x}</span></div>' for i, x in enumerate(p["steps"], 1))
    about_x = re.sub(r"^(35 \S+)", r"<b class=spn-hl>\1</b>", p["about_x"])   # "35 il" qızılı vurğu
    return {
        "how": f'<div class="spn-card"><div class="spn-h">📋 {p["how_t"]}</div>{steps}</div>',
        "fin": f'<div class="spn-card"><div class="spn-h">🪪 {p["fin_t"]}</div><div class="spn-x">{p["fin_x"]}</div></div>',
        "about": (f'<div class="spn-card spn-dark"><div class="spn-h">🎓 {p["about_t"]}</div>'
                  f'<div class="spn-x">{about_x}</div></div>'),
        "sec": f'<div class="spn-card"><div class="spn-h">🔒 {p["sec_t"]}</div><div class="spn-x">{p["sec_x"]}</div></div>',
    }

def _student_side_panels(lang):
    """Geniş ekranda (>=1400px) mərkəzi sütunun sağında və solunda sabit yan paneller; daha dar ekranda gizlənir
    (onun yerinə _student_side_panels_inline() telefon/planşet üçün kartları axının içində göstərir)."""
    kilim = _az_tile_uri("kilim", "#F59E0B", 0.75)
    css = """.spn { display: none; }
.spn-m { display: block; margin: 2px 0 8px 0; }
@media (min-width: 1400px) {
  .spn { display: flex; flex-direction: column; gap: 16px; position: fixed; top: 180px; z-index: 5; width: clamp(230px, calc(50vw - 444px), 300px); }
  .spn-l { right: calc(50vw + 420px); }
  .spn-r { left: calc(50vw + 420px); }
  .spn-m { display: none; }
  .stApp:has([data-testid="stSidebar"][aria-expanded="true"]) .spn { display: none !important; }
  .stApp:has([data-testid="stSidebar"][aria-expanded="true"]) .spn-m { display: block; }
}
@keyframes spn-in { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: translateY(0); } }
.spn-card { position: relative; overflow: hidden; box-sizing: border-box; padding: 22px 20px 18px 20px; border-radius: 18px; background: linear-gradient(160deg, #FFFFFF 0%, #F0FDF4 100%); border: 1px solid rgba(16,185,129,.35); box-shadow: 0 10px 26px rgba(6,78,59,.18); color: #064E3B; animation: spn-in .7s ease both; }
.spn-card::before { content: ''; position: absolute; left: 0; right: 0; top: 0; height: 14px; background: url('__K__') repeat-x left top / 32px 14px; }
.spn-card.spn-dark { padding: 24px 20px 20px 20px; background: linear-gradient(150deg, #16A34A 0%, #064E3B 100%); border-color: rgba(251,191,36,.60); color: #FFFFFF; }
.spn-h { margin: 6px 0 10px 0; font-size: 15.5px; font-weight: 800; line-height: 1.35; letter-spacing: .2px; color: #047857; text-wrap: balance; overflow-wrap: anywhere; }
.spn-dark .spn-h { margin: 6px 0 12px 0; padding-bottom: 12px; font-size: 16px; line-height: 1.4; color: #FDE68A; border-bottom: 1px solid rgba(253,230,138,.32); }
.spn-hl { color: #FDE68A; font-style: normal; font-weight: 800; }
.spn-x { font-size: 14px; line-height: 1.6; color: #134E4A; text-wrap: pretty; overflow-wrap: anywhere; }
.spn-dark .spn-x { font-size: 14.5px; line-height: 1.65; color: #ECFDF5; font-style: italic; }
.spn-st { display: flex; gap: 10px; align-items: flex-start; margin-bottom: 10px; font-size: 14px; line-height: 1.45; color: #134E4A; }
.spn-n { flex: 0 0 24px; height: 24px; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 12.5px; font-weight: 800; color: #064E3B; background: linear-gradient(135deg, #FDE68A, #FBBF24); box-shadow: 0 2px 6px rgba(180,83,9,.25); }
.spn-m-track { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
@media (max-width: 640px) {
  .spn-m-track { display: flex; gap: 12px; overflow-x: auto; scroll-snap-type: x mandatory; scroll-padding-left: 2px; -webkit-overflow-scrolling: touch; padding: 4px 2px 16px 2px; scrollbar-width: none; }
  .spn-m-track::-webkit-scrollbar { display: none; }
  .spn-m .spn-card { flex: 0 0 86%; scroll-snap-align: start; }
  .spn-card, .spn-card.spn-dark { padding-left: 18px; padding-right: 18px; }
}
@media (prefers-reduced-motion: reduce) { .spn-card { animation: none; } }
""".replace("__K__", kilim)
    c = _spn_cards(lang)
    left = f'<div class="spn spn-l">{c["how"]}{c["fin"]}</div>'
    right = f'<div class="spn spn-r">{c["about"]}{c["sec"]}</div>'
    style = "<style>\n" + _student_page_bg_css() + "\n" + css + "\n</style>"   # TƏK style bloku: Markdown onu HTML blok kimi tanıyır, CSS toxunulmaz qalır
    st.markdown(style + left + right, unsafe_allow_html=True)   # fon CSS-i də bura qatılıb: əlavə element boşluğu yaranmır

def _student_side_panels_inline(lang):
    """Telefon və planşetdə (<1400px): eyni 4 kart axının içində. Planşetdə 2x2 şəbəkə, telefonda yana sürüşdürülən (swipe) lent."""
    c = _spn_cards(lang)
    st.markdown(f'<div class="spn-m"><div class="spn-m-track">{c["how"]}{c["about"]}{c["fin"]}{c["sec"]}</div></div>', unsafe_allow_html=True)

if menu_secim == "Tələbə Portalı":
    # --- Ləğv linkinə klikdən gələn sorğunun emalı ---
    _qp = st.query_params
    if _qp.get("cancel") == "1":
        _fin = str(_qp.get("fin", "")).strip().upper()
        if _qp.get("lang") in LANG_DICT: st.session_state.lang = _qp.get("lang")
        # Ləğv linki təkbaşına giriş vermir: ləğv yalnız FİN şifrəsi təsdiqlənəndən SONRA icra olunur
        st.session_state.pending_cancel = {"fin": _fin, "d": _qp.get("d", ""), "t": _qp.get("t", "")}
        st.session_state.has_searched = True
        st.session_state.fin_input = _fin
        st.query_params.clear()
        st.rerun()

    t = LANG_DICT[st.session_state.lang]

    _az_ornament_css()   # yaşıl bannerin arxasında Azərbaycan xalça naxışı
    _student_id_card_css()   # tələbə bileti stili
    st.markdown(f'''
    <div class="bdu-logo-container">
        <div class="bdu-logo-icon">🎓</div>
        <h1 class="bdu-logo-title">{t["uni"]}</h1>
        <h2 class="bdu-logo-subtitle">{t["fac"]}</h2>
        <div class="bdu-logo-line"></div>
        <h3 class="bdu-portal-title">{t["portal_title"]}</h3>
        <div class="week-info-badge dynamic-clock-target">Yüklənir... ⏳</div>
    </div>
    ''', unsafe_allow_html=True)

    # Dil seçicisi: üç düymə (radio əvəzinə). Mətn hər ekranda düymənin içində görünür, telefonda da yan-yana qalır.
    _LANG_CODES = ["AZE", "EN", "RU"]
    _cur_lang = st.session_state.lang if st.session_state.lang in _LANG_CODES else "AZE"
    _lang_css = ""
    for _c in _LANG_CODES:
        _bg, _fg = ("#064E3B", "#FFFFFF") if _c == _cur_lang else ("#D1FAE5", "#064E3B")
        _lang_css += (f".st-key-lang_{_c.lower()} button {{ background-color: {_bg} !important; "
                      f"color: {_fg} !important; border: 1px solid #059669 !important; }}")
    _lang_css += ('div[data-testid="stHorizontalBlock"]:has(.st-key-lang_aze) { flex-wrap: nowrap !important; gap: 6px !important; }'
                  'div[data-testid="stHorizontalBlock"]:has(.st-key-lang_aze) > div[data-testid="column"],'
                  'div[data-testid="stHorizontalBlock"]:has(.st-key-lang_aze) > div[data-testid="stColumn"] '
                  '{ width: auto !important; min-width: 0 !important; flex: 1 1 0 !important; }')
    st.markdown(f"<style>{_lang_css}</style>", unsafe_allow_html=True)

    def _set_lang(code):
        st.session_state.lang = code

    for _col, _c in zip(st.columns(3), _LANG_CODES):
        with _col:
            st.button(_c, key=f"lang_{_c.lower()}", on_click=_set_lang, args=(_c,), use_container_width=True)

    st.markdown("<br>", unsafe_allow_html=True)
    _lx = LOGIN_UI_TXT.get(st.session_state.lang, LOGIN_UI_TXT["AZE"])
    _is_in = bool(st.session_state.get("student_auth")) and st.session_state.get("student_auth") == st.session_state.get("fin_input")
    if not _is_in:   # yalnız giriş ekranında göstərilir; daxil olandan sonra yox
        st.write(f"<div style='text-align: center; font-size: 16px; margin-bottom: 8px; color: #064E3B; font-weight: 500;'>{_lx['intro_short']}</div>", unsafe_allow_html=True)
    _student_side_panels(st.session_state.lang)   # geniş ekranda yan boşluqları doldurur

    df = load_data(SHEET_URL)

    _setup_mode = bool(st.session_state.get("pw_setup_fin")) and st.session_state.get("pw_setup_fin") == st.session_state.get("fin_input")
    _logged_in = bool(st.session_state.student_auth) and st.session_state.student_auth == st.session_state.fin_input

    if not _logged_in and not _setup_mode:
        st.markdown("<style>.st-key-login_fin_in input::placeholder, .st-key-login_pw_in input::placeholder { text-transform: none !important; }</style>", unsafe_allow_html=True)
        st.markdown(f'<div class="info-note-container info-note-blue">{_lx["intro"]}</div>', unsafe_allow_html=True)
        render_pw_reveal("student_pw_show", st.session_state.lang)
        with st.form("student_login_form", clear_on_submit=False):
            _fin_in = st.text_input(_lx["user_label"], key="login_fin_in", placeholder=_lx["user_ph"])
            _pw_in = st.text_input(_lx["pw_label"], key="login_pw_in", placeholder=_lx["pw_ph"])   # yazılan hərflər görünsün
            _go = st.form_submit_button(_lx["btn"], use_container_width=True)
        if _go:
            load_data.refresh_async(SHEET_URL)
            _fin_try = str(_fin_in).strip().upper()
            _pw_try = str(_pw_in).strip()
            st.session_state.fin_input = _fin_try
            st.session_state.has_searched = True
            st.session_state.forgot_open = False
            st.session_state.login_msg = None
            st.session_state.login_fail_fin = None
            st.session_state.pw_setup_fin = None
            if not _fin_try:
                st.session_state.login_msg = ("empty", "")
            elif not student_has_access(_fin_try, df):
                st.session_state.login_msg = ("notfound", _fin_try)
            else:
                _, _brow_try = get_base_student(_fin_try)
                if student_needs_password_setup(_brow_try):
                    # İlk giriş: şifrə yerinə FİN (böyük-kiçik hərf fərqi nəzərə alınır)
                    if check_student_password(_fin_try, _pw_try, _brow_try):
                        st.session_state.pw_setup_fin = _fin_try
                        st.rerun()
                    else:
                        st.session_state.login_msg = ("first_wrong", _fin_try)
                elif check_student_password(_fin_try, _pw_try, _brow_try):
                    st.session_state.student_auth = _fin_try
                    st.session_state.welcome_toast = get_welcome_name(_brow_try) or ""
                    st.rerun()
                else:
                    st.session_state.login_msg = ("wrong", _fin_try)
                    st.session_state.login_fail_fin = _fin_try

    st.markdown('<div class="custom-divider"></div>', unsafe_allow_html=True)

    if not st.session_state.has_searched:
        _student_side_panels_inline(st.session_state.lang)   # telefon/planşetdə kartlar (kompüterdə yan sütunlar)
        render_notfound_table(df, t)

    if st.session_state.has_searched:
        fin_kod = st.session_state.fin_input
        if not fin_kod:
            st.warning(t["warn_empty"])
        elif st.session_state.student_auth != fin_kod:
            _render_login_stage(fin_kod, df, t, st.session_state.lang)
        elif st.session_state.new_req_open:
            if native_request_enabled(fin_kod):
                render_native_request_form(fin_kod, st.session_state.lang)
            else:
                render_new_request_soon(st.session_state.lang)
        else:
            _pc = st.session_state.get("pending_cancel")
            if _pc and _pc.get("fin") == fin_kod:
                st.session_state.pending_cancel = None
                _ok, _err = cancel_request_in_sheet(_pc["fin"], _pc["d"], _pc["t"])
                _tt = LANG_DICT[st.session_state.lang]
                st.session_state.cancel_flash = ("ok", _tt["cancel_ok"]) if _ok else ("err", _tt["cancel_err"].format(err=_err))
                load_data.clear()
                st.rerun()
            _pdoc = st.session_state.get("pw_doc")
            if _pdoc and _pdoc.get("fin") == fin_kod:   # şifrə təyin edildikdən sonra giriş sənədi
                render_pw_doc_card(_pdoc, st.session_state.lang)
            if st.session_state.get("welcome_toast") is not None:
                _wn = st.session_state.welcome_toast
                st.session_state.welcome_toast = None
                st.toast(WELCOME_TXT.get(st.session_state.lang, WELCOME_TXT["AZE"])[1 if _wn else 0].format(name=_wn), icon="👋")
            _pwarn = st.session_state.pop("pw_warn", None)
            if _pwarn:
                st.warning(_pwarn)
            _nr = NEWREQ_TXT.get(st.session_state.lang, NEWREQ_TXT["AZE"])
            _c_left, _c_right = st.columns([3, 2])
            with _c_left:
                st.button(LOGIN_UI_TXT.get(st.session_state.lang, LOGIN_UI_TXT["AZE"])["logout"], on_click=_student_logout, key="student_logout_btn", use_container_width=True)
            with _c_right:
                if st.button(_nr["btn"], key="new_req_btn", use_container_width=True):
                    st.session_state.new_req_open = True
                    st.rerun()
            # --- Azərbaycan bayramlarında xüsusi təbrik (yalnız giriş edilmiş tələbəyə) ---
            try:
                _hn = get_welcome_name(get_base_student(fin_kod)[1])
            except Exception:
                _hn = None
            render_holiday_greeting(st.session_state.lang, _hn)
            if df is not None and not df.empty:
                fin_column = find_fin_column(df)
                if fin_column is None:
                    st.error("Xəta: Cədvəldə FİN kod sütunu tapılmadı.")
                else:
                    df["Təmizlənmiş_FIN"] = df[fin_column].fillna("").astype(str).str.strip().str.upper()
                    netice_hamisi = df[df["Təmizlənmiş_FIN"] == fin_kod].copy()

                    if not netice_hamisi.empty:
                        gecerli_maska = netice_hamisi.apply(
                            lambda row: not is_fin_invalid_placeholder(get_column_value(row, ["Tələbənin S.A.A", "Tam ad", "Ad"])),
                            axis=1
                        )
                        netice = netice_hamisi[gecerli_maska].copy()
                    else:
                        netice = netice_hamisi

                    if not netice_hamisi.empty and netice.empty:
                        # Yanıb-sönən Xəbərdarlıq - Məlumat yoxdursa
                        render_alert_box(t["notfound_fin_exists_warning"].format(fin=fin_kod), icon="🚨", tone="blink-red")
                    elif not netice.empty:
                        st.markdown(f'<div class="info-note-container info-note-blue">{t["error_note"]}</div>', unsafe_allow_html=True)

                        def parse_to_datetime(val):
                            if val == "—" or pd.isna(val) or str(val).strip() == "": return pd.NaT
                            val_str = str(val).replace("Müraciətin qeydə alındığı tarix və saat:", "").strip()
                            return pd.to_datetime(val_str, dayfirst=True, errors='coerce')

                        def get_sort_time(row):
                            deyisme_vaxti = get_column_value(row, ["Müraciətin dəyişmə vaxtı", "Müraciətin dəyişmə vaxtı:"])
                            dt = parse_to_datetime(deyisme_vaxti)
                            if pd.notna(dt): return dt
                            qeydiyyat_vaxti = get_column_value(row, ["Müraciət qeydiyyat tarixi:", "Müraciət qeydiyyat tarixi", "Zaman damgası"])
                            return parse_to_datetime(qeydiyyat_vaxti)

                        netice["_vaxt_sort"] = netice.apply(get_sort_time, axis=1)
                        netice = netice.sort_values(by="_vaxt_sort", ascending=False, na_position='last')

                        ilk_setir = netice.iloc[0]
                        ad = get_column_value(ilk_setir, ["Tələbənin S.A.A", "Tam ad", "Ad"])
                        ixtisas = get_column_value(ilk_setir, ["İxtisas"])
                        seviyye = get_column_value(ilk_setir, ["Təhsil Səviyyəsi", "Təhsil Səviyyəsi:"])
                        qrup = get_column_value(ilk_setir, ["Qrup nömrəsi", "İxtisaslaşma", "Qrup"])
                        forma = get_column_value(ilk_setir, ["Təhsil forması"])
                        kurs = get_column_value(ilk_setir, ["Kurs", "Kursu", "Tədris ili"])
                        bolme = get_column_value(ilk_setir, ["Bölmə", "Sektor", "Tədris dili"])
                        odenis = get_column_value(ilk_setir, ["Ödəniş forması", "Dövlət/Ödənişli", "Maliyyələşmə", "Təhsilin əsası"])

                        is_magistr = "magistr" in str(seviyye).lower()
                        group_or_spec_label = t["spec_sub"] if is_magistr else t["group"]
                        group_emoji = "📝" if is_magistr else "👥"
                        
                        ad_lower = str(ad).lower()
                        if "oğlu" in ad_lower or "oglu" in ad_lower: student_avatar = "👨‍🎓"
                        elif "qızı" in ad_lower or "qizi" in ad_lower: student_avatar = "👩‍🎓"
                        else: student_avatar = "🧑‍🎓"
                        
                        st.markdown(student_flip_card_html(f'''
                        <div class="student-card">
                            <div class="student-card-avatar">{student_avatar}</div>
                            <div class="student-card-details">
                                <div class="student-name">{ad}</div>
                                <div class="student-fin-sub"><b>{t["fin"]}:</b> {fin_kod}</div>
                                <div class="student-info-row"><b>🎯 {t["spec"]}:</b> {ixtisas}</div>
                                <div class="student-info-row"><b>📚 {t["level"]}:</b> {seviyye} ({forma})</div>
                                <div class="student-info-row"><b>{group_emoji} {group_or_spec_label}:</b> {qrup}</div>
                                <div class="student-info-row"><b>📅 {t["course"]}:</b> {kurs}</div>
                                <div class="student-info-row"><b>🏛️ {t["section"]}:</b> {bolme}</div>
                                <div class="student-info-row"><b>🪙 {t["payment"]}:</b> {odenis}</div>
                            </div>
                        </div>
                        ''', st.session_state.lang), unsafe_allow_html=True)

                        _flash = st.session_state.pop("cancel_flash", None)
                        if _flash:
                            (st.success if _flash[0] == "ok" else st.error)(_flash[1])

                        # Aktiv / Tamamlanmış müraciətlər — iki sekmə (hər biri özü yenilənən blok)
                        _tab_active, _tab_done = st.tabs([t["active_req"], t["completed_req"]])
                        with _tab_active:
                            student_active_fragment(fin_kod, st.session_state.lang)
                        with _tab_done:
                            student_completed_fragment(fin_kod, st.session_state.lang)

                        # ================= OYUN GUŞƏSİ / GAME CORNER =================
                        st.markdown('<div class="custom-divider"></div>', unsafe_allow_html=True)
                        if (not is_magistr) and get_course_number(kurs) in MASTERS_PREP_COURSES:
                            render_masters_prep(kurs, st.session_state.lang)
                        else:
                            render_game_corner(kurs, is_magistr, st.session_state.lang)
                    else:
                        # Daxil olub, amma müraciəti yoxdur
                        render_no_request_block(fin_kod, t, st.session_state.lang)
            elif df is not None:
                render_no_request_block(fin_kod, t, st.session_state.lang)

# ----------------------------------------------------
# 2. İDARƏETMƏ PANELİ (ADMİN)
# ----------------------------------------------------
elif menu_secim == "İdarəetmə Paneli (Admin)":
    st.title("🛠️ İdarəetmə Paneli")
    
    if not st.session_state.admin_logged_in:
        st.info("Zəhmət olmasa admin panelinə daxil olmaq üçün şifrəni yazın.")
        admin_pass = st.text_input("Şifrə", type="password")
        if st.button("Daxil ol"):
            if admin_pass == "ad2340404min": 
                st.session_state.admin_logged_in = True
                st.rerun()
            else:
                st.error("❌ Yanlış şifrə!")
    else:
        st.success("✅ Sistemə uğurla daxil oldunuz.")
        if st.sidebar.button("🚪 Çıxış et"):
            st.session_state.admin_logged_in = False
            st.rerun()
            
        df_admin = load_data(SHEET_URL)
        
        if df_admin is not None and not df_admin.empty:
            col_a, col_b = st.columns([1, 1])
            with col_a: st.subheader("Ümumi Məlumat Bazası")
            with col_b:
                if st.button("🔄 Baza Məlumatlarını Yenilə (Cache Clear)"):
                    load_data.clear()
                    st.success("Məlumatlar uğurla yeniləndi!")
                    st.rerun()
            
            status_col = next((c for c in df_admin.columns if normalize_text(c) in ["müraciətinstatusu", "status"]), None)
            total_req = len(df_admin)
            ready_count = df_admin[df_admin[status_col].astype(str).str.lower().str.contains("hazır|ready|готов|hazırdı")].shape[0] if status_col else 0
            active_count = total_req - ready_count
                
            m1, m2, m3 = st.columns(3)
            m1.metric("Ümumi Müraciət", f"{total_req}")
            m2.metric("Hazır Olanlar", f"{ready_count}")
            m3.metric("Aktiv/Baxılanlar", f"{active_count}")
            st.write("---")

            doc_col = next((c for c in df_admin.columns if normalize_text(c) in ["müraciət", "sənədinnövü"]), None)
            if doc_col:
                st.write("### 📊 Sənəd Növləri Üzrə Statistika")
                counts = df_admin[doc_col].value_counts().reset_index()
                counts.columns = ['Sənəd Növü', 'Say']
                st.bar_chart(counts.set_index('Sənəd Növü'))
                st.write("---")
            
            qeyd_col = next((c for c in df_admin.columns if normalize_text(c) in ["müraciətqeydiyyattarixi", "zamandamgası"]), None)
            deyis_col = next((c for c in df_admin.columns if normalize_text(c) in ["müraciətindəyişməvaxtı"]), None)
            
            if qeyd_col and deyis_col and status_col:
                hazir_mask = df_admin[status_col].astype(str).str.lower().str.contains("hazır|ready|готов|hazırdı")
                df_hazir = df_admin[hazir_mask].copy()
                
                if not df_hazir.empty:
                    def parse_dates_for_diff(val):
                        if pd.isna(val) or str(val).strip() == "" or val == "—": return pd.NaT
                        clean_val = str(val).replace("Müraciətin qeydə alındığı tarix və saat:", "").strip()
                        return pd.to_datetime(clean_val, dayfirst=True, errors='coerce')
                        
                    df_hazir['start_dt'] = df_hazir[qeyd_col].apply(parse_dates_for_diff)
                    df_hazir['end_dt'] = df_hazir[deyis_col].apply(parse_dates_for_diff)
                    df_hazir['duration'] = df_hazir['end_dt'] - df_hazir['start_dt']
                    
                    df_hazir_valid = df_hazir.dropna(subset=['duration'])
                    if not df_hazir_valid.empty:
                        max_idx = df_hazir_valid['duration'].idxmax()
                        longest_row = df_hazir_valid.loc[max_idx]
                        max_days = longest_row['duration'].days
                        max_hours = longest_row['duration'].components.hours
                        
                        st.info(f"⏳ **Analiz: Ən çox vaxt aparan müraciət**\n\n"
                                f"- **Tələbə:** {get_column_value(longest_row, ['Tələbənin S.A.A', 'Tam ad', 'Ad'])}\n"
                                f"- **Sənəd növü:** {get_column_value(longest_row, ['Müraciət', 'Sənədin növü'])}\n"
                                f"- **Sərf olunan vaxt:** {max_days} gün, {max_hours} saat")
                        st.write("---")

            if doc_col:
                selected_doc = st.radio("Cədvəl Filteri:", ["Bütün Sənədlər", "Yalnız Transkriptlər (Transcript)"], horizontal=True)
                if selected_doc == "Yalnız Transkriptlər (Transcript)":
                    mask = df_admin[doc_col].astype(str).str.lower().str.contains("transkript|transcript")
                    display_df = df_admin[mask]
                else:
                    display_df = df_admin
            else:
                display_df = df_admin

            with st.expander("📂 Tələbə Məlumatları (Cədvəli Göstər/Gizlət)", expanded=False):
                st.dataframe(display_df, use_container_width=True)

            # Yalnız admin üçün: ləğv səbəbi sütununun tapılıb-tapılmadığını yoxlamaq üçün diaqnostika
            with st.expander("🔎 Ləğv səbəbi diaqnostikası (yalnız admin)", expanded=False):
                _rc = next((c for c in df_admin.columns if "sebeb" in normalize_az(c)), None) or \
                      next((c for c in df_admin.columns if "legv" in normalize_az(c) and "status" not in normalize_az(c)), None)
                st.write(f"Tapılan səbəb sütunu: **{_rc if _rc else 'TAPILMADI'}**")
                st.write(f"Statusu tapılan sütun: **{status_col if status_col else 'TAPILMADI'}**")
                if status_col:
                    _canc = df_admin[df_admin[status_col].astype(str).apply(is_cancelled_by_admin)]
                    st.write(f"'Müraciətiniz ləğv edildi.' statuslu müraciət sayı: **{len(_canc)}**")
                    if len(_canc) and _rc:
                        st.dataframe(_canc[[c for c in [_rc, status_col] if c]], use_container_width=True)
                st.caption("Cədvəlin oxunan sütun adları:")
                st.code(" | ".join(str(c) for c in df_admin.columns))
                _bdf = load_student_base()
                st.write(f"Baza vərəqi (**{STUDENT_BASE_SHEET}**): " + (f"oxundu, **{len(_bdf)}** tələbə (mənbə: `{_data_store().get('base_src', '?')}`)" if _bdf is not None else "**OXUNMADI** (tab adını yoxlayın)"))
                if _bdf is not None:
                    st.caption("Bazanın sütun adları:")
                    st.code(" | ".join(str(c) for c in _bdf.columns))
                    _chk = st.text_input("Konkret tələbənin FİN-i ilə yoxla:", key="diag_base_fin").strip().upper()
                    if _chk:
                        _ok, _brow = get_base_student(_chk)
                        if _brow is None:
                            st.warning("Bu FİN bazada tapılmadı.")
                        else:
                            st.caption("Bazadakı xam sətir:")
                            st.json({str(k): ("" if pd.isna(v) else str(v)) for k, v in _brow.items()})
                            st.caption("Portalın sahələrinə uyğunlaşma:")
                            st.json(get_base_student_fields(_brow))
                
            st.write("---")
            st.write("### 🥀 Ləğv edilmiş müraciətlər")
            if status_col:
                _fin_c = find_fin_column(df_admin)
                _canc_rows = []
                for _i, _r in df_admin.iterrows():
                    _st = str(get_column_value(_r, ["Müraciətin statusu", "Status"], default="")).strip()
                    _by_admin, _by_stu = is_cancelled_by_admin(_st), is_cancelled_by_student(_st)
                    if not (_by_admin or _by_stu):
                        continue
                    _tr = str(get_column_value(_r, ["Müraciət qeydiyyat tarixi:", "Müraciət qeydiyyat tarixi", "Zaman damgası"], default="")).replace("Müraciətin qeydə alındığı tarix və saat:", "").strip()
                    _canc_rows.append({
                        "Ləğv növü": "Administrasiya tərəfindən" if _by_admin else "Tələbə özü ləğv edib",
                        "Tələbə": get_column_value(_r, ["Tələbənin S.A.A", "Tam ad", "Ad"]),
                        "FİN Kod": str(_r[_fin_c]).strip().upper() if _fin_c is not None and pd.notna(_r[_fin_c]) else "—",
                        "Sənəd növü": get_column_value(_r, ["Müraciət", "Sənədin növü"]),
                        "Müraciət tarixi": _tr or "—",
                        "Status": _st,
                        "Ləğv səbəbi": (get_cancel_reason(_r) or "—") if _by_admin else "—",
                        "_dt": _exec_parse_dt(_tr),
                    })
                _n_admin = sum(1 for x in _canc_rows if x["Ləğv növü"].startswith("Administrasiya"))
                _n_stu = len(_canc_rows) - _n_admin
                _c1, _c2, _c3 = st.columns(3)
                _c1.metric("Cəmi ləğv edilmiş", len(_canc_rows))
                _c2.metric("Administrasiya tərəfindən", _n_admin)
                _c3.metric("Tələbə özü ləğv edib", _n_stu)
                if _canc_rows:
                    _flt = st.radio("Ləğv filteri:", ["Hamısı", "Administrasiya tərəfindən", "Tələbə özü ləğv edib"], horizontal=True, key="admin_cancel_filter")
                    _show = [x for x in _canc_rows if _flt == "Hamısı" or x["Ləğv növü"] == _flt]
                    _show.sort(key=lambda x: (pd.isna(x["_dt"]), x["_dt"] if pd.notna(x["_dt"]) else pd.Timestamp.min), reverse=True)
                    _cdf = pd.DataFrame(_show).drop(columns=["_dt"])
                    st.dataframe(_cdf, use_container_width=True)
                else:
                    st.info("Ləğv edilmiş müraciət yoxdur.")
            else:
                st.info("Status sütunu tapılmadı.")

            st.write("---")
            st.write("### 🚨 Problemli (Yanlış) FİN Kodlar")
            yanlis_fin_rows = get_notfound_rows(df_admin, limit=100)
            if yanlis_fin_rows:
                yanlis_df = pd.DataFrame(yanlis_fin_rows)
                yanlis_df.columns = ["Tarix Formatı", "Tarix", "Saat", "FİN Kod"]
                st.dataframe(yanlis_df[["Tarix", "Saat", "FİN Kod"]], use_container_width=True)
            else:
                st.info("Məlumat bazasında problemli FİN kod tapılmadı.")
        else:
            st.error("Məlumat cədvəlini yükləmək mümkün olmadı.")

elif menu_secim == EXEC_PAGE_NAME:
    render_exec_portal()

# --- DİNAMİK SAAT VƏ CANLI HƏFTƏ HESABLAMA (JAVASCRIPT) ---
# Düstur: =TEXT(TODAY();"dd.mm.yyyy") & " — " & IF(WEEKDAY(TODAY();2)>5;"Həftəsonu";IF(MOD(WEEKNUM(TODAY();2)-WEEKNUM(DATE(2026;9;14);2);2)=0;"Üst həftə";"Alt həftə"))
# Fragment-lər (canlı yenilənmə) dəstəklənirsə tam səhifə reload lazım deyil (o, axtarılmış FİN-i də sıfırlayırdı)
_HAS_FRAGMENT = bool(getattr(st, "fragment", None) or getattr(st, "experimental_fragment", None))
RELOAD_JS = "" if (menu_secim == EXEC_PAGE_NAME or _HAS_FRAGMENT) else "setTimeout(function(){ window.parent.location.reload(); }, 600000);"
js_code = f"""
<script>
function getWeekNumber(d) {{
    const copy = new Date(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()));
    const dayNum = copy.getUTCDay() || 7;
    copy.setUTCDate(copy.getUTCDate() + 4 - dayNum);
    const yearStart = new Date(Date.UTC(copy.getUTCFullYear(),0,1));
    return Math.ceil((((copy - yearStart) / 86400000) + 1)/7);
}}

function updateClock() {{
    const doc = window.parent.document;
    const badges = doc.getElementsByClassName("dynamic-clock-target");
    if (badges.length > 0) {{
        const now = new Date();
        const dd = String(now.getDate()).padStart(2, '0');
        const mm = String(now.getMonth() + 1).padStart(2, '0');
        const yyyy = now.getFullYear();

        let weekTypeStr = "";
        const day = now.getDay(); 
        if (day === 0 || day === 6) {{
            weekTypeStr = "{LANG_DICT[st.session_state.lang]['weekend']}";
        }} else {{
            const baseDate = new Date(2026, 8, 14); // 14.09.2026
            const currentWeek = getWeekNumber(now);
            const baseWeek = getWeekNumber(baseDate);
            
            if (Math.abs(currentWeek - baseWeek) % 2 === 0) {{
                weekTypeStr = "{LANG_DICT[st.session_state.lang]['upper_week']}";
            }} else {{
                weekTypeStr = "{LANG_DICT[st.session_state.lang]['lower_week']}";
            }}
        }}

        const finalText = "📅 " + dd + "." + mm + "." + yyyy + " — " + weekTypeStr;
        for (let i = 0; i < badges.length; i++) {{
            badges[i].innerText = finalText;
        }}
    }}
}}
setInterval(updateClock, 60000);
updateClock();
{RELOAD_JS}
</script>
"""
components.html(js_code, height=0, width=0)
