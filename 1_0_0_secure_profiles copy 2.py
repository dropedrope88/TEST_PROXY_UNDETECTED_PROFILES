#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Генератор 10 разнообразных максимально согласованных браузерных профилей 2026
Читает прокси из текстового файла → создаёт 10 профилей → сохраняет в SQLite + CSV + JSON
"""

import sqlite3
import random
import json
import csv
import os
import sys
import hashlib
from datetime import datetime
from pathlib import Path
from typing import List, Dict

# =============================================================================
#  Пути и настройки
# =============================================================================
BASE_DIR = Path("profiles")#.parent#
BASE_DIR.mkdir(exist_ok=True)

PROXIES_FILE     = BASE_DIR / "proxies.txt"
DB_FILE          = BASE_DIR / "browser_profiles.db"
CSV_EXPORT       = BASE_DIR / "profiles_10.csv"
JSON_EXPORT      = BASE_DIR / "profiles_10.json"

WANTED_PROFILES  = 10

# =============================================================================
#  Реалистичные данные (2026)
# =============================================================================

BROWSER_WEIGHTS = {
    "Chrome":          0.695,
    "Safari":          0.158,
    "Edge":            0.052,
    "Firefox":         0.028,
    "SamsungInternet": 0.023,
    "Opera":           0.017,
    "Other":           0.027,
}

UA_TEMPLATES = {
    "chrome_win": [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{v}.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{v}.0.0.0 Safari/537.36 Edg/{v}.0.0.0",
    ],
    "chrome_mac": [
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{v}.0.0.0 Safari/537.36",
    ],
    "chrome_android": [
        "Mozilla/5.0 (Linux; Android 14; SM-A546E) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{v}.0.7559.110 Mobile Safari/537.36",
        "Mozilla/5.0 (Linux; Android 15; Pixel 9) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{v}.0.7559.110 Mobile Safari/537.36",
        "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{v}.0.0.0 Mobile Safari/537.36",
    ],
    "safari_ios": [
        "Mozilla/5.0 (iPhone; CPU iPhone OS 18_{m} like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.{n} Mobile/15E148 Safari/604.1",
    ],
    "firefox": [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:{v}.0) Gecko/20100101 Firefox/{v}.0",
    ],
}

CHROME_DESKTOP_V = [143, 144, 145]
CHROME_MOBILE_V  = [143, 144, 145]

VIEWPORTS_DESKTOP = ["1920×1080", "1366×768", "1440×900", "1536×864"]
VIEWPORTS_MOBILE  = ["390×844", "414×896", "428×926", "360×800", "412×915"]

HARDWARE_CORES    = [4, 6, 8, 12, 16]
HARDWARE_WEIGHTS  = [2, 4, 5, 3, 1]

DEVICE_MEMORY     = [8, 12, 16]
MEMORY_WEIGHTS    = [3, 5, 2]

WEBGL_PAIRS = [
    ("Google Inc. (Intel)",         "ANGLE (Intel, Intel(R) UHD Graphics 770, Direct3D11 vs_5_0 ps_5_0)"),
    ("Google Inc. (NVIDIA)",        "ANGLE (NVIDIA GeForce RTX 3060, Direct3D11 vs_5_0 ps_5_0)"),
    ("Google Inc. (AMD)",           "ANGLE (AMD Radeon RX 6700 XT, Direct3D11 vs_5_0 ps_5_0)"),
    ("Apple Inc.",                  "Apple GPU"),
]

FONT_SETS = [
    "Arial, Helvetica, sans-serif",
    "Segoe UI, Roboto, Oxygen, Ubuntu, Cantarell, Fira Sans",
    "Times New Roman, Times, serif",
    "Courier New, Courier, monospace",
    "Georgia, serif",
]


# =============================================================================
#  Генерация одного согласованного профиля
# =============================================================================

def generate_profile(proxy_str: str) -> Dict:
    # 1. Выбор браузера
    browser = random.choices(list(BROWSER_WEIGHTS.keys()), weights=list(BROWSER_WEIGHTS.values()), k=1)[0]

    # 2. User-Agent
    if browser == "Chrome":
        if random.random() < 0.62:
            # мобильный
            tpl = random.choice(UA_TEMPLATES["chrome_android"])
            v = random.choice(CHROME_MOBILE_V)
            ua = tpl.format(v=v)
            is_mobile = True
        else:
            # десктоп
            tpl = random.choice(UA_TEMPLATES["chrome_win"] + UA_TEMPLATES["chrome_mac"])
            v = random.choice(CHROME_DESKTOP_V)
            ua = tpl.format(v=v)
            is_mobile = False

    elif browser == "Safari":
        tpl = random.choice(UA_TEMPLATES["safari_ios"])
        m = random.randint(0, 7)
        n = random.choice([17, 18])
        ua = tpl.format(m=m, n=n)
        is_mobile = True

    elif browser == "Firefox":
        tpl = random.choice(UA_TEMPLATES["firefox"])
        v = random.randint(130, 148)
        ua = tpl.format(v=v)
        is_mobile = False

    else:
        # fallback
        ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/144.0.0.0 Safari/537.36"
        is_mobile = False

    # 3. Client Hints
    ch_ua = f'"Google Chrome";v="144", "Chromium";v="144", "Not:A-Brand";v="99"' if "Chrome" in ua else \
            f'"Microsoft Edge";v="144", "Chromium";v="144", "Not:A-Brand";v="99"' if "Edg" in ua else \
            '"Chromium";v="144", "Not:A-Brand";v="99"'

    # 4. Остальные параметры
    viewport = random.choice(VIEWPORTS_MOBILE if is_mobile else VIEWPORTS_DESKTOP)
    cores    = random.choices(HARDWARE_CORES, weights=HARDWARE_WEIGHTS, k=1)[0]
    memory   = random.choices(DEVICE_MEMORY, weights=MEMORY_WEIGHTS, k=1)[0]
    vendor, renderer = random.choice(WEBGL_PAIRS)
    fonts    = random.choice(FONT_SETS)

    profile = {
        "proxy"                     : proxy_str,
        "user_agent"                : ua,
        "sec_ch_ua"                 : ch_ua,
        "sec_ch_ua_platform"        : "Windows" if "Win" in ua else "macOS" if "Mac" in ua else "Android" if "Android" in ua else "iOS",
        "accept_language"           : random.choice([
            "uk-UA,uk;q=0.9,ru;q=0.8,en;q=0.7",
            "ru-RU,ru;q=0.9,uk;q=0.8,en;q=0.7",
            "en-US,en;q=0.9",
        ]),
        "viewport"                  : viewport,
        "is_mobile"                 : 1 if is_mobile else 0,
        "timezone"                  : random.choice(["Europe/Kyiv", "Europe/Kiev"]),
        "hardware_concurrency"      : cores,
        "device_memory_gb"          : memory,
        "webgl_vendor"              : vendor,
        "webgl_renderer"            : renderer,
        "fonts"                     : fonts,
        "do_not_track"              : random.choice(["1", "unspecified"]),
        "notifications_permission"  : random.choices(["default", "denied", "granted"], weights=[6,3,1], k=1)[0],
        "max_touch_points"          : 0 if not is_mobile else random.choice([1,5]),
        "created_at"                : datetime.now().isoformat(),
        "fingerprint"               : "",
    }

    # Хэш для дедупликации
    raw = "".join(str(v) for v in profile.values() if v is not None)
    profile["fingerprint"] = hashlib.sha256(raw.encode("utf-8")).hexdigest()

    return profile


# =============================================================================
#  Чтение прокси из файла
# =============================================================================

def load_proxies() -> List[str]:
    if not PROXIES_FILE.exists():
        print(f"\nФайл {PROXIES_FILE} не найден.")
        print("Создайте файл и запишите туда прокси (по одному на строку)")
        print("Пример:")
        print("45.67.89.12:5432:user123:pass456")
        print("185.220.101.15:8080:login:secret")
        sys.exit(1)

    with open(PROXIES_FILE, encoding="utf-8") as f:
        lines = [line.strip() for line in f if line.strip() and ":" in line]

    if len(lines) < WANTED_PROFILES:
        print(f"В файле всего {len(lines)} прокси, а нужно минимум {WANTED_PROFILES}")
        sys.exit(1)

    random.shuffle(lines)
    return lines[:WANTED_PROFILES]


# =============================================================================
#  SQLite — создание таблицы и сохранение
# =============================================================================

def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()

    c.execute('''
    CREATE TABLE IF NOT EXISTS profiles (
        id                          INTEGER PRIMARY KEY AUTOINCREMENT,
        proxy                       TEXT UNIQUE NOT NULL,
        user_agent                  TEXT NOT NULL,
        sec_ch_ua                   TEXT,
        sec_ch_ua_platform          TEXT,
        accept_language             TEXT,
        viewport                    TEXT,
        is_mobile                   INTEGER,
        timezone                    TEXT,
        hardware_concurrency        INTEGER,
        device_memory_gb            INTEGER,
        webgl_vendor                TEXT,
        webgl_renderer              TEXT,
        fonts                       TEXT,
        do_not_track                TEXT,
        notifications_permission    TEXT,
        max_touch_points            INTEGER,
        created_at                  TEXT NOT NULL,
        fingerprint                 TEXT
    )
    ''')

    conn.commit()
    conn.close()


def save_to_sqlite(profile: Dict):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    try:
        c.execute('''
        INSERT OR IGNORE INTO profiles (
            proxy, user_agent, sec_ch_ua, sec_ch_ua_platform, accept_language, viewport,
            is_mobile, timezone, hardware_concurrency, device_memory_gb,
            webgl_vendor, webgl_renderer, fonts, do_not_track,
            notifications_permission, max_touch_points, created_at, fingerprint
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        ''', (
            profile["proxy"], profile["user_agent"], profile["sec_ch_ua"], profile["sec_ch_ua_platform"],
            profile["accept_language"], profile["viewport"], profile["is_mobile"], profile["timezone"],
            profile["hardware_concurrency"], profile["device_memory_gb"],
            profile["webgl_vendor"], profile["webgl_renderer"], profile["fonts"],
            profile["do_not_track"], profile["notifications_permission"], profile["max_touch_points"],
            profile["created_at"], profile["fingerprint"]
        ))
        conn.commit()
    except sqlite3.IntegrityError:
        print(f"Прокси {profile['proxy']} уже существует в базе → пропуск")
    finally:
        conn.close()


# =============================================================================
#  Экспорт в CSV и JSON
# =============================================================================

def export_csv():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT * FROM profiles ORDER BY id DESC LIMIT ?", (WANTED_PROFILES,))
    rows = c.fetchall()
    columns = [d[0] for d in c.description]

    with open(CSV_EXPORT, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(columns)
        writer.writerows(rows)

    conn.close()
    print(f"Экспортировано в CSV: {CSV_EXPORT}")


def export_json():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT * FROM profiles ORDER BY id DESC LIMIT ?", (WANTED_PROFILES,))
    rows = c.fetchall()
    columns = [d[0] for d in c.description]

    data = [dict(zip(columns, row)) for row in rows]

    with open(JSON_EXPORT, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    conn.close()
    print(f"Экспортировано в JSON: {JSON_EXPORT}")


# =============================================================================
#  Главная логика
# =============================================================================

def main():
    print("\nГенератор 10 разнообразных браузерных профилей 2026")
    print("───────────────────────────────────────────────\n")

    init_db()

    proxies = load_proxies()
    print(f"Найдено прокси: {len(proxies)} шт.")

    

    # ЧТО ОСТАНЕТСЯ
    _export = {'sql': True, 'csv': True, 'json': True, 'txt': True}

    if _export['sql'] == True:
        for i, proxy_line in enumerate(proxies[:WANTED_PROFILES], 1):
            profile = generate_profile(proxy_line)
            save_to_sqlite(profile)
            print(f"[{i:2d}]  {proxy_line:28}  {profile['user_agent'][:68]}...")

    if _export['csv'] == True:
        export_csv()
    
    if _export["json"] == True:
        export_json()

    if _export['txt'] == False:
        #import os
        os.remove(PROXIES_FILE)

    all_skip = True
    for x in _export.items():
        if x[1] == False:
            all_skip = False
            break

    if all_skip == False:

        print(f"\nГотово! 10 профилей сохранены в:")
    
    if _export['sql'] == True:
        print(f"  • SQLite → {DB_FILE}")
    if _export['csv'] == True:
        print(f"  • CSV    → {CSV_EXPORT}")
    if _export["json"] == True:
        print(f"  • JSON   → {JSON_EXPORT}")


if __name__ == "__main__":
    main()