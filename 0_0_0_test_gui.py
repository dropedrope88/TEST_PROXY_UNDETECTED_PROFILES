#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import tkinter as tk
from tkinter import ttk, messagebox
import threading
import sqlite3
from run_menager import ProfileManager
from run_profiles import ProfileRunner

from run_menager import DB_FILE

manager = ProfileManager()

class ProfileGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Управление профилями 2026")
        self.root.geometry("1200x800")

        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # Вкладка 1: Таблица данных
        self.tab_data = ttk.Frame(self.notebook)
        self.notebook.add(self.tab_data, text="Данные")

        # Вкладка 2: Карточки профилей
        self.tab_profiles = ttk.Frame(self.notebook)
        self.notebook.add(self.tab_profiles, text="Профили")

        self._build_data_tab()
        self._build_profiles_tab()

        self.refresh_all()

    def _build_data_tab(self):
        frame = ttk.Frame(self.tab_data)
        frame.pack(fill=tk.BOTH, expand=True)

        columns = ("ID", "Proxy", "UA", "Exist", "Success", "Failed")
        self.tree = ttk.Treeview(frame, columns=columns, show="headings")
        for col in columns:
            self.tree.heading(col, text=col)
        self.tree.column("UA", width=350)
        self.tree.pack(fill=tk.BOTH, expand=True)

        btn_frame = ttk.Frame(frame)
        btn_frame.pack(pady=10)

        ttk.Button(btn_frame, text="Обновить", command=self.refresh_all).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Sync proxies.txt", command=self.sync_action).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Создать недостающие", command=self.create_action).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Запустить выбранные", command=self.launch_selected).pack(side=tk.LEFT, padx=5)

    def _build_profiles_tab(self):
        self.canvas = tk.Canvas(self.tab_profiles)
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

        btn_frame = ttk.Frame(self.tab_profiles)
        btn_frame.pack(pady=10)

        ttk.Button(btn_frame, text="Обновить карточки", command=self.refresh_all).pack(side=tk.LEFT, padx=5)

        self.profile_frames = {}  # для обновления карточек

    def refresh_all(self):
        self.refresh_data_tab()
        self.refresh_profiles_tab()

    def refresh_data_tab(self):
        self.tree.delete(*self.tree.get_children())
        for row in load_profiles():
            self.tree.insert("", "end", values=row)

    def refresh_profiles_tab(self):
        # Очистка старых карточек
        for widget in self.scrollable_frame.winfo_children():
            widget.destroy()
        self.profile_frames.clear()

        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        c.execute("SELECT id, proxy, exist, launch_success, launch_failed FROM profiles ORDER BY id")
        rows = c.fetchall()
        conn.close()

        for row in rows:
            pid, proxy, exist, success, failed = row

            card = ttk.LabelFrame(self.scrollable_frame, text=f"ID: {pid} | Proxy: {proxy}")
            card.pack(fill=tk.X, padx=5, pady=5)

            status_text = f"Exist: {exist} | Success: {success} | Failed: {failed}"
            ttk.Label(card, text=status_text).pack(anchor="w", padx=5)

            btn_launch = ttk.Button(card, text="Запустить", command=lambda p=pid: self.launch_single(p))
            btn_launch.pack(side=tk.LEFT, padx=5, pady=5)

            self.profile_frames[pid] = card

    def launch_single(self, profile_id):
        def run_thread():
            runner = ProfileRunner(profile_id)
            runner.run()
            self.root.after(0, self.refresh_all)  # обновляем GUI после завершения

        threading.Thread(target=run_thread, daemon=True).start()
        messagebox.showinfo("Запуск", f"Профиль {profile_id} запущен в фоне")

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

def load_profiles():
    import sqlite3
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT id, proxy, user_agent, exist, launch_success, launch_failed FROM profiles ORDER BY id")
    rows = c.fetchall()
    conn.close()
    return rows

if __name__ == "__main__":
    root = tk.Tk()
    app = ProfileGUI(root)
    root.mainloop()