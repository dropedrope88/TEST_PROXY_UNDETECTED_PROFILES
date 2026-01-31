#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Финальный генератор профилей браузеров для прокси (2026)
- Реалистичные UA с весами (Chrome ~68-71%, Safari ~15%, Edge ~5-7%, etc.)
- Широкий набор вариантов (desktop/mobile, разные версии, устройства)
- Региональная адаптация (Accept-Language, Timezone)
- Уникальность региона по профилю (опционально отключается)
- Полный набор параметров для fingerprint (viewport, sec-ch-ua, is_mobile)
- SQLite база + экспорт CSV/JSON
- Логирование, обработка ошибок, статистика
"""

import sqlite3
import random
import json
import csv
import os
import sys
import time
import hashlib
import requests
from datetime import datetime
from typing import List, Dict, Optional

# ─── Константы ────────────────────────────────────────────────────────────────
DB_FILE = "secure_browser_profiles.db"
PROXIES_FILE = "proxies.txt"                # или укажи ссылку Webshare
EXPORT_CSV = "profiles_export.csv"
EXPORT_JSON = "profiles_export.json"
LOG_FILE = "profile_gen.log"

MAX_PROFILES = 10000
USE_REGION_UNIQUE = True                    # True = один регион на прокси

# ─── Реалистичные веса браузеров (2025-2026, StatCounter + Cloudflare Radar) ──
BROWSER_WEIGHTS = {
    "Chrome": 0.71,        # ~71% глобально
    "Safari": 0.148,       # ~14.8%
    "Edge":   0.046,       # ~4.6%
    "Firefox": 0.0225,     # ~2.25%
    "SamsungInternet": 0.019,
    "Opera": 0.018,
    "Other": 0.0165,
}

# Версии Chrome (самые актуальные на январь 2026)
CHROME_VER_DESK = [143, 144, 145]
CHROME_VER_MOB  = [143, 144, 145]

# ─── Шаблоны User-Agent (расширенный набор) ────────────────────────────────
UA_TEMPLATES = {
    # Chrome Desktop Windows — самая большая группа
    "chrome_win": [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{v}.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{v}.0.0.0 Safari/537.36 Edg/{v}.0.0.0",
        "Mozilla/5.0 (Windows NT 10.0; WOW64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{v}.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{v}.0.{build}.0 Safari/537.36",
    ],
    # Chrome macOS
    "chrome_mac": [
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{v}.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{v}.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 15_0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{v}.0.0.0 Safari/537.36",
    ],
    # Chrome Linux
    "chrome_linux": [
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{v}.0.0.0 Safari/537.36",
        "Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:1.0) Gecko/20100101 Chrome/{v}.0.0.0",
    ],
    # Chrome Android Mobile — ~40%+ трафика
    "chrome_android": [
        "Mozilla/5.0 (Linux; Android 14; SM-A546E) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{v}.0.7559.110 Mobile Safari/537.36",
        "Mozilla/5.0 (Linux; Android 15; Pixel 9) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{v}.0.7559.110 Mobile Safari/537.36",
        "Mozilla/5.0 (Linux; Android 14; SM-G991B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{v}.0.0.0 Mobile Safari/537.36",
        "Mozilla/5.0 (Linux; Android 15; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{v}.0.0.0 Mobile Safari/537.36",
        "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{v}.0.0.0 Mobile Safari/537.36",
        "Mozilla/5.0 (Linux; Android 15; SM-S928B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{v}.0.0.0 Mobile Safari/537.36",
    ],
    # Safari iOS
    "safari_ios": [
        "Mozilla/5.0 (iPhone; CPU iPhone OS 18_{m} like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.{n} Mobile/15E148 Safari/604.1",
        "Mozilla/5.0 (iPad; CPU OS 18_{m} like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.{n} Mobile/15E148 Safari/604.1",
        "Mozilla/5.0 (iPhone; CPU iPhone OS 17_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.6 Mobile/15E148 Safari/604.1",
    ],
    # Edge
    "edge_win": [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{v}.0.0.0 Safari/537.36 Edg/{v}.0.3719.104",
    ],
    # Firefox
    "firefox": [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:{v}.0) Gecko/20100101 Firefox/{v}.0",
        "Mozilla/5.0 (Android 15; Mobile; rv:{v}.0) Gecko/{v}.0 Firefox/{v}.0",
    ],
    # Samsung Internet
    "samsung": [
        "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) SamsungBrowser/27.0 Chrome/115.0.0.0 Mobile Safari/537.36",
    ],
}

# ─── Региональные пресеты (можно расширить) ────────────────────────────────
REGIONS = {
    "UA": {
        "tz": "Europe/Kyiv",
        "langs": [
            "uk-UA,uk;q=0.9,ru;q=0.8,en-US;q=0.7,en;q=0.6",
            "ru-RU,ru;q=0.9,uk;q=0.8,en;q=0.7",
        ],
        "ua_boost": {"chrome_android": 1.3, "safari_ios": 0.85},
    },
    "US": {
        "tz": ["America/New_York", "America/Los_Angeles", "America/Chicago"],
        "langs": ["en-US,en;q=0.9", "en-US,en;q=0.8,es;q=0.6"],
        "ua_boost": {"chrome_win": 1.45},
    },
    "GB": {
        "tz": "Europe/London",
        "langs": ["en-GB,en;q=0.9"],
        "ua_boost": {"chrome_win": 1.1, "safari_ios": 1.2},
    },
    "DE": {
        "tz": "Europe/Berlin",
        "langs": ["de-DE,de;q=0.9,en;q=0.8"],
        "ua_boost": {"chrome_win": 1.25},
    },
    # Добавляй сколько нужно...
}

VIEWPORTS_DESKTOP = ["1920x1080", "1366x768", "1440x900", "1536x864", "2560x1440"]
VIEWPORTS_MOBILE  = ["390x844", "414x896", "428x926", "360x800", "412x915", "393x873"]

SEC_CH_UA_VARIANTS = [
    '"Google Chrome";v="144", "Chromium";v="144", "Not:A-Brand";v="99"',
    '"Chromium";v="144", "Not:A-Brand";v="8", "Google Chrome";v="144"',
    '"Google Chrome";v="143", "Chromium";v="143", "Not:A-Brand";v="99"',
    '"Microsoft Edge";v="144", "Chromium";v="144", "Not:A-Brand";v="99"',
]

# ─── Утилиты ────────────────────────────────────────────────────────────────

def log(msg: str, level: str = "INFO"):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] [{level}] {msg}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def weighted_choice(choices: Dict[str, float]) -> str:
    keys = list(choices.keys())
    weights = [choices[k] for k in keys]
    return random.choices(keys, weights=weights, k=1)[0]


def generate_ua(region_key: str = "UA") -> str:
    region = REGIONS.get(region_key, REGIONS["UA"])

    probs = BROWSER_WEIGHTS.copy()
    for cat, boost in region.get("ua_boost", {}).items():
        if cat in probs:
            probs[cat] *= boost

    total = sum(probs.values())
    probs = {k: v / total for k, v in probs.items()}

    browser = weighted_choice(probs)

    if browser == "Chrome":
        if random.random() < 0.62:  # мобильный чаще
            tpl = random.choice(UA_TEMPLATES["chrome_android"])
            v = random.choice(CHROME_VER_MOB)
            build = random.randint(7000, 8000)
            return tpl.format(v=v, build=build)
        else:
            cat = random.choices(
                ["chrome_win", "chrome_mac", "chrome_linux"],
                weights=[0.70, 0.22, 0.08], k=1
            )[0]
            tpl = random.choice(UA_TEMPLATES[cat])
            v = random.choice(CHROME_VER_DESK)
            return tpl.format(v=v)

    if browser == "Safari":
        tpl = random.choice(UA_TEMPLATES["safari_ios"])
        major = random.choice([18, 17])
        minor = random.randint(0, 7)
        return tpl.format(m=major, n=minor)

    if browser == "Edge":
        tpl = random.choice(UA_TEMPLATES["edge_win"])
        v = random.choice(CHROME_VER_DESK)
        return tpl.format(v=v)

    if browser == "Firefox":
        tpl = random.choice(UA_TEMPLATES["firefox"])
        v = random.randint(130, 148)
        return tpl.format(v=v)

    if browser == "SamsungInternet":
        return random.choice(UA_TEMPLATES["samsung"])

    # fallback
    return "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/144.0.0.0 Safari/537.36"


def is_mobile(ua: str) -> bool:
    return any(x in ua.lower() for x in ["mobile", "android", "iphone", "ipad"])


def get_viewport(is_mob: bool) -> str:
    return random.choice(VIEWPORTS_MOBILE if is_mob else VIEWPORTS_DESKTOP)


def get_sec_ch_ua(ua: str) -> str:
    if "Chrome" in ua and "Edg" not in ua:
        return random.choice(SEC_CH_UA_VARIANTS[:3])
    if "Edg" in ua:
        return SEC_CH_UA_VARIANTS[3]
    return random.choice(SEC_CH_UA_VARIANTS)


# ─── База данных ─────────────────────────────────────────────────────────────

def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS profiles (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            proxy           TEXT UNIQUE NOT NULL,
            ua              TEXT NOT NULL,
            accept_lang     TEXT,
            sec_ch_ua       TEXT,
            viewport        TEXT,
            is_mobile       INTEGER,
            timezone        TEXT,
            region          TEXT,
            created         TEXT NOT NULL,
            fingerprint_sha TEXT,
            exist           INTEGER DEFAULT 0
        )
    ''')
    conn.commit()
    conn.close()
    log("База создана / проверена")


def save_profile(p: Dict):
    fp_raw = p["ua"] + p["accept_lang"] + p["sec_ch_ua"] + p["viewport"] + p["timezone"]
    fp_hash = hashlib.sha256(fp_raw.encode('utf-8')).hexdigest()[:32]

    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    try:
        c.execute('''
            INSERT INTO profiles
            (proxy, ua, accept_lang, sec_ch_ua, viewport, is_mobile, timezone, region, created, fingerprint_sha, exist)
            VALUES (?,?,?,?,?,?,?,?,?,?,0)
        ''', (
            p["proxy"], p["ua"], p["accept_lang"], p["sec_ch_ua"],
            p["viewport"], p["is_mobile"], p["timezone"], p["region"],
            p["created"], fp_hash
        ))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        log(f"Дубликат прокси: {p['proxy']}", "WARN")
        return False
    finally:
        conn.close()


# ─── Загрузка прокси ────────────────────────────────────────────────────────

def load_proxies() -> List[Dict]:
    if PROXIES_FILE.startswith("http"):
        try:
            r = requests.get(PROXIES_FILE, timeout=15)
            r.raise_for_status()
            lines = r.text.strip().split("\n")
            log(f"Загружено {len(lines)} строк по ссылке")
        except Exception as e:
            log(f"Ошибка загрузки ссылки: {e}", "ERROR")
            return []
    else:
        if not os.path.exists(PROXIES_FILE):
            log(f"Файл {PROXIES_FILE} не найден", "ERROR")
            return []
        with open(PROXIES_FILE, encoding="utf-8") as f:
            lines = [l.strip() for l in f if l.strip()]

    proxies = []
    for line in lines:
        parts = line.split(":")
        if len(parts) < 2: continue
        ip_port = f"{parts[0]}:{parts[1]}"
        auth = ":".join(parts[2:]) if len(parts) > 2 else ""
        proxies.append({"proxy": ip_port, "auth": auth, "raw": line})

    log(f"Распознано прокси: {len(proxies)}")
    return proxies


# ─── Главная функция ────────────────────────────────────────────────────────

def main():
    log("Старт генерации профилей")
    init_db()

    proxies = load_proxies()
    if not proxies:
        log("Нет прокси → выход", "ERROR")
        return

    used_regions = set()
    count_saved = 0
    start = time.time()

    for proxy in proxies:
        if count_saved >= MAX_PROFILES:
            break

        avail_regions = [k for k in REGIONS if not USE_REGION_UNIQUE or k not in used_regions]
        if not avail_regions:
            region_key = "UA"
        else:
            region_key = random.choice(avail_regions)
            if USE_REGION_UNIQUE:
                used_regions.add(region_key)

        ua_str = generate_ua(region_key)
        is_mob_flag = is_mobile(ua_str)

        profile = {
            "proxy": proxy["proxy"],
            "ua": ua_str,
            "accept_lang": random.choice(REGIONS[region_key]["langs"]),
            "sec_ch_ua": get_sec_ch_ua(ua_str),
            "viewport": get_viewport(is_mob_flag),
            "is_mobile": 1 if is_mob_flag else 0,
            "timezone": random.choice(REGIONS[region_key]["tz"])
                        if isinstance(REGIONS[region_key]["tz"], list)
                        else REGIONS[region_key]["tz"],
            "region": region_key,
            "created": datetime.utcnow().isoformat(),
        }

        if save_profile(profile):
            count_saved += 1

        if count_saved % 100 == 0 and count_saved > 0:
            elapsed = time.time() - start
            log(f"Сохранено {count_saved} | {elapsed:.1f} сек | {count_saved/elapsed:.1f} проф/с")

    total_time = time.time() - start
    log(f"Завершено. Сохранено: {count_saved} профилей за {total_time:.1f} сек")

    # Экспорт
    if count_saved > 0:
        conn = sqlite3.connect(DB_FILE)
        cur = conn.cursor()
        cur.execute("SELECT * FROM profiles")
        rows = cur.fetchall()
        cols = [d[0] for d in cur.description]

        # CSV
        with open(EXPORT_CSV, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(cols)
            writer.writerows(rows)
        log(f"Экспорт CSV: {EXPORT_CSV}")

        # JSON
        data = [dict(zip(cols, row)) for row in rows]
        with open(EXPORT_JSON, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        log(f"Экспорт JSON: {EXPORT_JSON}")

        conn.close()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        log("Остановлено пользователем", "WARN")
    except Exception as e:
        log(f"Критическая ошибка: {e}", "ERROR")