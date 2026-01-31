#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import asyncio
import random
import time
import logging
from datetime import datetime
import sqlite3
from pathlib import Path

from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeoutError
from playwright_stealth import stealth_async

logger = logging.getLogger(__name__)

DB_FILE = Path("profilesNEON") / "browser_profiles.db"
MAX_RETRIES = 3

def human_move_mouse(page, start_x: float, start_y: float, end_x: float, end_y: float):
    import numpy as np
    steps = 40
    t = np.linspace(0, 1, steps)
    cp1_x = start_x + random.uniform(-120, 120)
    cp1_y = start_y + random.uniform(-180, 180)
    cp2_x = end_x + random.uniform(-120, 120)
    cp2_y = end_y + random.uniform(-180, 180)

    path = []
    for ti in t:
        x = (1-ti)**3 * start_x + 3*(1-ti)**2*ti * cp1_x + 3*(1-ti)*ti**2 * cp2_x + ti**3 * end_x
        y = (1-ti)**3 * start_y + 3*(1-ti)**2*ti * cp1_y + 3*(1-ti)*ti**2 * cp2_y + ti**3 * end_y
        path.append((x, y))

    for x, y in path:
        page.mouse.move(x, y)
        time.sleep(random.uniform(0.007, 0.028))


class ProfileRunner:
    def __init__(self, profile_id: int):
        self.profile_id = profile_id
        self.success = False
        self.reason = ""

    def run(self, url: str = "https://whoerip.com", timeout: int = 60):
        asyncio.run(self._async_run(url, timeout))

    async def _async_run(self, url, timeout):
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        c.execute("SELECT proxy, user_agent, accept_language, viewport FROM profiles WHERE id = ?", (self.profile_id,))
        row = c.fetchone()
        conn.close()

        if not row:
            self.reason = "Профиль не найден"
            logger.error(self.reason)
            return

        proxy, ua, accept_lang, viewport_str = row
        width, height = map(int, viewport_str.split("×"))

        attempt = 0
        while attempt < MAX_RETRIES and not self.success:
            attempt += 1
            logger.info(f"[Попытка {attempt}/{MAX_RETRIES}] Профиль {self.profile_id} | proxy: {proxy}")

            try:
                async with async_playwright() as p:
                    browser = await p.chromium.launch(
                        headless=True,
                        proxy={"server": f"http://{proxy}"}
                    )

                    context = await browser.new_context(
                        user_agent=ua,
                        viewport={"width": width, "height": height},
                        locale=accept_lang.split(",")[0].strip(),
                        timezone_id="Europe/Kyiv",
                        ignore_https_errors=True,
                    )

                    await stealth_async(context)

                    page = await context.new_page()

                    await page.goto(url, timeout=timeout*1000, wait_until="domcontentloaded")

                    await asyncio.sleep(random.uniform(1.5, 4.5))
                    await human_move_mouse(page, 200, 300, 900, 650)
                    await page.evaluate("window.scrollBy(0, window.innerHeight * 0.6)")

                    screenshot_path = Path(f"session_{self.profile_id}_{int(time.time())}.png")
                    await page.screenshot(path=screenshot_path)
                    logger.info(f"Скриншот: {screenshot_path}")

                    self.success = True

            except Exception as e:
                self.reason = str(e)
                logger.error(f"Ошибка: {e}")
                await asyncio.sleep(random.uniform(5, 15))

            finally:
                if 'browser' in locals():
                    await browser.close()

        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        if self.success:
            c.execute("""
                UPDATE profiles SET
                    exist = 1,
                    last_used = ?,
                    launch_count = launch_count + 1,
                    launch_success = launch_success + 1
                WHERE id = ?
            """, (datetime.utcnow().isoformat(), self.profile_id))
        else:
            c.execute("UPDATE profiles SET launch_failed = launch_failed + 1 WHERE id = ?", (self.profile_id,))
        conn.commit()
        conn.close()

        logger.info(f"Профиль {self.profile_id} → {'успех' if self.success else 'провал'} ({self.reason})")