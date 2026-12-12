import re
from playwright.sync_api import sync_playwright

URL = "https://25faizmuracietformasi.streamlit.app/"

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page()
    page.goto(URL, wait_until="networkidle", timeout=90000)

    # Tətbiq yuxudadırsa, oyatma düyməsini bas
    wake_button = page.get_by_role("button", name=re.compile("get this app back up", re.I))
    if wake_button.count() > 0:
        print("App yuxudadır, oyadılır...")
        wake_button.first.click()

    # Tətbiqin tam yüklənməsi üçün gözlə
    page.wait_for_timeout(30000)
    print("Səhifə başlığı:", page.title())
    browser.close()
