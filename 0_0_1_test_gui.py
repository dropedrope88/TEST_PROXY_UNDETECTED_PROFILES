#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import tkinter as tk
from tkinter import ttk, messagebox
import threading
import sqlite3
from pathlib import Path

from profile_manager import ProfileManager
from profile_runner import ProfileRunner

manager = ProfileManager()

DB_FILE = Path("profiles") / "browser_profiles.db"

class ProfileGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Профили 2026")
        self.root.geometry("650x500")  # уменьшено в ~1.8 раза
        self.root.resizable(False, False)

        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        self.tab_data = ttk.Frame(self.notebook)
        self.notebook.add(self.tab_data, text="Таблица")

        self.tab_profiles = ttk.Frame(self.notebook)
        self.notebook.add(self.tab_profiles, text="Профили")

        self._build_data_tab()
        self._build_profiles_tab()

        self.profile_cards = {}  # {pid: dict виджетов}
        self.refresh_all()

    def _load_profiles(self):
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        c.execute("SELECT id, proxy, user_agent, exist, launch_success, launch_failed FROM profiles ORDER BY id")
        rows = c.fetchall()
        conn.close()
        return rows

    def _build_data_tab(self):
        frame = ttk.Frame(self.tab_data)
        frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        columns = ("ID", "Proxy", "UA", "Exist", "Success", "Failed")
        self.tree = ttk.Treeview(frame, columns=columns, show="headings", height=12)
        for col in columns:
            self.tree.heading(col, text=col)
        self.tree.column("UA", width=250)
        self.tree.pack(fill=tk.BOTH, expand=True)

        btn_frame = ttk.Frame(frame)
        btn_frame.pack(pady=8)

        ttk.Button(btn_frame, text="Обновить", command=self.refresh_all).pack(side=tk.LEFT, padx=4)
        ttk.Button(btn_frame, text="Sync proxies", command=self.sync_action).pack(side=tk.LEFT, padx=4)
        ttk.Button(btn_frame, text="Создать недостающие", command=self.create_action).pack(side=tk.LEFT, padx=4)
        ttk.Button(btn_frame, text="Запустить выбранные", command=self.launch_selected).pack(side=tk.LEFT, padx=4)

    def _build_profiles_tab(self):
        self.canvas = tk.Canvas(self.tab_profiles, bg="#f8f8f8")
        self.scrollbar = ttk.Scrollbar(self.tab_profiles, orient="vertical", command=self.canvas.yview)
        self.scrollable_frame = ttk.Frame(self.canvas)

        self.scrollable_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        )

        self.canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")

        self.profile_cards = {}

    def refresh_all(self):
        self.refresh_data_tab()
        self.refresh_profiles_tab()

    def refresh_data_tab(self):
        self.tree.delete(*self.tree.get_children())
        profiles = self._load_profiles()
        if not profiles:
            self.tree.insert("", "end", values=("", "База пуста", "", "", "", ""))
        else:
            for row in profiles:
                self.tree.insert("", "end", values=row)

    def refresh_profiles_tab(self):
        for widget in self.scrollable_frame.winfo_children():
            widget.destroy()
        self.profile_cards.clear()

        profiles = self._load_profiles()
        if not profiles:
            tk.Label(self.scrollable_frame, text="База пуста. Добавьте прокси.", fg="gray").pack(pady=40)
            return

        for row in profiles:
            pid, proxy, ua, exist, success, failed = row

            card = ttk.LabelFrame(self.scrollable_frame, text=f"ID {pid} | {proxy[:30]}...", width=620, height=180)
            card.pack(fill=tk.X, padx=8, pady=8, expand=False)
            card.pack_propagate(False)

            # Левый блок: кнопка + чекбоксы
            left = ttk.Frame(card, width=150)
            left.pack(side=tk.LEFT, padx=10, pady=10, fill=tk.Y)

            btn_text = "Запустить" if exist == 0 else "Остановить"
            btn = ttk.Button(left, text=btn_text, width=15, command=lambda p=pid: self.toggle_profile(p))
            btn.pack(anchor="w", pady=6)

            use_proxy_var = tk.BooleanVar(value=True)
            cb_proxy = ttk.Checkbutton(left, text="Исп. прокси", variable=use_proxy_var)
            cb_proxy.pack(anchor="w")

            bg_thread_var = tk.BooleanVar(value=False)
            cb_bg = ttk.Checkbutton(left, text="Фоновый поток", variable=bg_thread_var)
            cb_bg.pack(anchor="w")

            # Правый блок: статус + сворачиваемая панель
            right = ttk.Frame(card)
            right.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=10)

            status_text = f"Exist: {exist} | S: {success} | F: {failed}"
            status_label = ttk.Label(right, text=status_text, foreground="green" if exist else "gray")
            status_label.pack(anchor="w", pady=6)

            if exist == 0:
                ttk.Label(right, text="Выключен", foreground="gray", font=("Arial", 11, "italic")).pack(anchor="center", pady=40)
            else:
                # Панель инструментов (2/3 ширины)
                tool_frame = ttk.Frame(right)
                tool_frame.pack(fill=tk.BOTH, expand=True, pady=5)

                ttk.Label(tool_frame, text="URL:").pack(side=tk.LEFT, padx=4)
                url_entry = ttk.Entry(tool_frame, width=28)
                url_entry.insert(0, "https://whoerip.com")
                url_entry.pack(side=tk.LEFT, padx=4)

                method_var = tk.StringVar(value="css")
                ttk.Label(tool_frame, text="Метод:").pack(side=tk.LEFT, padx=4)
                ttk.Combobox(tool_frame, textvariable=method_var, values=["css", "xpath", "text", "id", "name"], width=10, state="readonly").pack(side=tk.LEFT, padx=4)

                ttk.Button(tool_frame, text="Скриншот", command=lambda p=pid: self.take_screenshot(p)).pack(side=tk.LEFT, padx=4)
                ttk.Button(tool_frame, text="Обновить", command=self.refresh_all).pack(side=tk.LEFT, padx=4)
                ttk.Button(tool_frame, text="Логи", command=lambda p=pid: self.show_logs(p)).pack(side=tk.LEFT, padx=4)

            self.profile_cards[pid] = {
                "btn": btn,
                "use_proxy_cb": cb_proxy,
                "bg_thread_cb": cb_bg,
                "use_proxy_var": use_proxy_var,
                "bg_thread_var": bg_thread_var,
                "status": status_label,
                "url_entry": url_entry if exist else None,
            }

    def toggle_profile(self, profile_id):
        card = self.profile_cards.get(profile_id)
        if not card:
            return

        if card["btn"]["text"] == "Запустить":
            use_proxy = card["use_proxy_var"].get()
            bg_thread = card["bg_thread_var"].get()

            # Блокируем чекбоксы
            card["use_proxy_cb"].config(state="disabled")
            card["bg_thread_cb"].config(state="disabled")

            card["btn"]["text"] = "Остановить"

            def run():
                runner = ProfileRunner(profile_id)
                runner.run()
                self.root.after(0, self.refresh_all)

            if bg_thread:
                threading.Thread(target=run, daemon=True).start()
            else:
                run()
        else:
            card["btn"]["text"] = "Запустить"
            card["use_proxy_cb"].config(state="normal")
            card["bg_thread_cb"].config(state="normal")
            messagebox.showinfo("Остановка", f"Профиль {profile_id} остановлен (симуляция)")

    def take_screenshot(self, profile_id):
        messagebox.showinfo("Скриншот", f"Скриншот профиля {profile_id} сохранён (симуляция)")

    def show_logs(self, profile_id):
        messagebox.showinfo("Логи", f"Логи профиля {profile_id}:\n(заглушка)")

    def sync_action(self):
        added = manager.sync_proxies()
        messagebox.showinfo("Синхронизация", f"Добавлено: {added}")
        self.refresh_all()

    def create_action(self):
        created = manager.create_missing_profiles()
        messagebox.showinfo("Создание", f"Создано: {created}")
        self.refresh_all()

    def launch_selected(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showwarning("Выбор", "Выберите профили")
            return

        ids = [int(self.tree.item(item)["values"][0]) for item in selected]

        def run_thread():
            for pid in ids:
                runner = ProfileRunner(pid)
                runner.run()
            self.root.after(0, self.refresh_all)

        threading.Thread(target=run_thread, daemon=True).start()
        messagebox.showinfo("Запуск", f"Запущено {len(ids)} профилей")

if __name__ == "__main__":
    root = tk.Tk()
    app = ProfileGUI(root)
    root.mainloop()