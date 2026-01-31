#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import random
import hashlib
import logging
from datetime import datetime
from pathlib import Path
import sqlite3

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)-7s | %(message)s',
    handlers=[
        logging.FileHandler("profile_manager.log", encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

BASE_DIR = Path("profiles")
BASE_DIR.mkdir(exist_ok=True)

DB_FILE = BASE_DIR / "browser_profiles.db"
PROXIES_FILE_DEFAULT = BASE_DIR / "proxies.txt"

def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('''
    CREATE TABLE IF NOT EXISTS profiles (
        id                          INTEGER PRIMARY KEY AUTOINCREMENT,
        proxy                       TEXT UNIQUE NOT NULL,
        user_agent                  TEXT,
        sec_ch_ua                   TEXT,
        accept_language             TEXT,
        viewport                    TEXT,
        is_mobile                   INTEGER DEFAULT 0,
        timezone                    TEXT,
        hardware_concurrency        INTEGER,
        device_memory_gb            INTEGER,
        webgl_vendor                TEXT,
        webgl_renderer              TEXT,
        fonts                       TEXT,
        exist                       INTEGER DEFAULT 0,
        last_used                   TEXT,
        launch_count                INTEGER DEFAULT 0,
        launch_success              INTEGER DEFAULT 0,
        launch_failed               INTEGER DEFAULT 0,
        created_at                  TEXT NOT NULL
    )
    ''')
    conn.commit()
    conn.close()

class ProfileManager:
    def __init__(self):
        init_db()

    def sync_proxies(self, filename=None):
        file_path = Path(filename or PROXIES_FILE_DEFAULT)
        if not file_path.exists():
            logger.warning(f"Файл {file_path} не найден")
            return 0

        with open(file_path, "r", encoding="utf-8") as f:
            lines = [line.strip() for line in f if line.strip() and ":" in line]

        normalized = set()
        for line in lines:
            parts = line.split(":")
            if len(parts) >= 2:
                proxy_key = f"{parts[0]}:{parts[1]}"
                normalized.add(proxy_key)

        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        c.execute("SELECT proxy FROM profiles")
        existing = {r[0] for r in c.fetchall()}

        added = 0
        for p in normalized:
            if p not in existing:
                c.execute(
                    "INSERT OR IGNORE INTO profiles (proxy, created_at, exist) VALUES (?, ?, 0)",
                    (p, datetime.utcnow().isoformat())
                )
                added += 1
        conn.commit()
        conn.close()

        logger.info(f"Синхронизация завершена. Добавлено: {added}")
        return added

    def create_missing_profiles(self, limit=50):
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        c.execute("""
            SELECT id, proxy FROM profiles
            WHERE user_agent IS NULL OR user_agent = ''
            ORDER BY id ASC LIMIT ?
        """, (limit,))
        rows = c.fetchall()

        if not rows:
            logger.info("Нет профилей для создания")
            conn.close()
            return 0

        created = 0
        for pid, proxy in rows:
            profile = self._generate_profile(proxy)
            c.execute('''
                UPDATE profiles SET
                    user_agent = ?,
                    sec_ch_ua = ?,
                    accept_language = ?,
                    viewport = ?,
                    is_mobile = ?,
                    timezone = ?,
                    hardware_concurrency = ?,
                    device_memory_gb = ?,
                    webgl_vendor = ?,
                    webgl_renderer = ?,
                    fonts = ?,
                    exist = 0,
                    created_at = ?
                WHERE id = ?
            ''', (
                profile["user_agent"], profile["sec_ch_ua"], profile["accept_language"],
                profile["viewport"], profile["is_mobile"], profile["timezone"],
                profile["hardware_concurrency"], profile["device_memory_gb"],
                profile["webgl_vendor"], profile["webgl_renderer"], profile["fonts"],
                profile["created_at"], pid
            ))
            created += 1
            logger.info(f"Создан профиль id={pid} для {proxy}")

        conn.commit()
        conn.close()
        return created

    def _generate_profile(self, proxy: str) -> dict:
        ua = random.choice([
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/115.0",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Linux; Android 14; SM-A546E) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.7559.110 Mobile Safari/537.36",
        ])

        is_mobile = "Mobile" in ua or "Android" in ua

        return {
            "proxy": proxy,
            "user_agent": ua,
            "sec_ch_ua": '"Google Chrome";v="122", "Chromium";v="122", "Not:A-Brand";v="99"',
            "accept_language": "uk-UA,uk;q=0.9,ru;q=0.8,en;q=0.7",
            "viewport": "1920×1080" if not is_mobile else "390×844",
            "is_mobile": 1 if is_mobile else 0,
            "timezone": "Europe/Kyiv",
            "hardware_concurrency": random.choice([4, 8, 12]),
            "device_memory_gb": random.choice([8, 16]),
            "webgl_vendor": "Google Inc. (Intel)",
            "webgl_renderer": "ANGLE (Intel, Intel(R) UHD Graphics, Direct3D11 vs_5_0 ps_5_0)",
            "fonts": "Arial, Helvetica, sans-serif",
            "created_at": datetime.utcnow().isoformat(),
        }