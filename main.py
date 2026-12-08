import ctypes
import json
import os
import sys
import threading
import urllib.error
import urllib.request
import webbrowser
import winreg
from ctypes import wintypes
from pathlib import Path
from tkinter import messagebox

import customtkinter as ctk
import pyperclip


APP_NAME = "PasteHub"
APP_VERSION = "1.3.0"
GITHUB_REPOSITORY = "Akimitssu/PasteHub"


def app_data_dir() -> Path:
    path = Path(os.getenv("APPDATA", Path.home())) / APP_NAME
    path.mkdir(parents=True, exist_ok=True)
    return path


DATA_FILE = app_data_dir() / "data.json"


DEFAULT_DATA = {
    "categories": []
}


user32 = ctypes.windll.user32

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
VK_SPACE = 0x20
VK_CONTROL = 0x11
VK_V = 0x56
WM_HOTKEY = 0x0312
HOTKEY_ID = 1
KEYEVENTF_KEYUP = 0x0002
WM_RELOAD_HOTKEY = 0x8001

SETTINGS_FILE = app_data_dir() / "settings.json"
DEFAULT_SETTINGS = {
    "hotkey": "Ctrl + Alt + Space",
    "theme": "Фиолетовая"
}

THEMES = {
    "Фиолетовая": {
        "mode": "dark", "bg": "#070814", "card": "#121425", "input": "#101321",
        "surface": "#191B2D", "surface_hover": "#2F2057", "border": "#312653",
        "accent": "#5C2DCA", "accent_hover": "#8B5CFF", "accent_soft": "#3D1F79",
        "accent_text": "#A070FF", "text": "#F5F2FF", "on_accent": "#FFFFFF", "muted": "#A9A3C7",
        "danger": "#7C273B", "danger_hover": "#B83D5A", "paste": "#1A7CA8",
        "paste_hover": "#5AD1FF"
    },
    "Розовая": {
        "mode": "dark", "bg": "#160B13", "card": "#24121F", "input": "#1E101A",
        "surface": "#301727", "surface_hover": "#5A2448", "border": "#5C294D",
        "accent": "#B83280", "accent_hover": "#E85CA5", "accent_soft": "#70204F",
        "accent_text": "#FF83C2", "text": "#FFF2F8", "on_accent": "#FFFFFF", "muted": "#D8A8C2",
        "danger": "#8C293D", "danger_hover": "#C94962", "paste": "#8C3AAE",
        "paste_hover": "#C875E8"
    },
    "Зелёная": {
        "mode": "dark", "bg": "#07120D", "card": "#102019", "input": "#0C1A14",
        "surface": "#152B21", "surface_hover": "#24573F", "border": "#285540",
        "accent": "#198754", "accent_hover": "#32B978", "accent_soft": "#155E3D",
        "accent_text": "#57D996", "text": "#F0FFF7", "on_accent": "#FFFFFF", "muted": "#A4CBB6",
        "danger": "#7C323A", "danger_hover": "#B84A56", "paste": "#187D78",
        "paste_hover": "#42BDB5"
    },
    "Белая": {
        "mode": "light", "bg": "#F4F6FA", "card": "#FFFFFF", "input": "#F7F8FC",
        "surface": "#ECEFF5", "surface_hover": "#DDE4F2", "border": "#D5DAE5",
        "accent": "#4969D8", "accent_hover": "#6381E8", "accent_soft": "#DDE5FF",
        "accent_text": "#3454C5", "text": "#171A24", "on_accent": "#FFFFFF", "muted": "#626A7C",
        "danger": "#C74759", "danger_hover": "#DF6070", "paste": "#16849A",
        "paste_hover": "#25A9C2"
    },
    "Чёрная": {
        "mode": "dark", "bg": "#000000", "card": "#0B0B0B", "input": "#111111",
        "surface": "#181818", "surface_hover": "#2A2A2A", "border": "#303030",
        "accent": "#3D3D3D", "accent_hover": "#5A5A5A", "accent_soft": "#242424",
        "accent_text": "#E2E2E2", "text": "#FFFFFF", "on_accent": "#FFFFFF", "muted": "#AAAAAA",
        "danger": "#702B35", "danger_hover": "#A54250", "paste": "#315D6B",
        "paste_hover": "#4B8496"
    }
}


class PasteHub(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title(APP_NAME)
        self.geometry("1220x760")
        self.minsize(960, 600)

        ctk.set_default_color_theme("dark-blue")

        self.settings = self.load_settings()
        self.colors = THEMES[self.settings["theme"]]
        ctk.set_appearance_mode(self.colors["mode"])
        self.data = self.load_data()
        self.selected_category_index = None
        self.selected_template_index = None
        self.navigation_area = "categories"
        self.visible_template_indices = []
        self.category_widgets = {}
        self.template_widgets = {}
        self.template_widget_pool = []
        self.search_refresh_job = None

        self.hotkey_thread_id = None
        self.configure(fg_color=self.colors["bg"])

        self.build_ui()
        self.bind_keyboard_navigation()
        self.update_navigation_highlight()
        self.select_first_template()

        self.protocol("WM_DELETE_WINDOW", self.hide_window)

        threading.Thread(target=self.register_hotkeys, daemon=True).start()

    # =========================
    # DATA
    # =========================

    def load_settings(self):
        settings = DEFAULT_SETTINGS.copy()
        try:
            if SETTINGS_FILE.exists():
                with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                    saved = json.load(f)
                if isinstance(saved, dict):
                    settings.update(saved)
        except Exception:
            pass

        if settings.get("theme") not in THEMES:
            settings["theme"] = DEFAULT_SETTINGS["theme"]
        try:
            self.parse_hotkey(settings.get("hotkey", ""))
        except ValueError:
            settings["hotkey"] = DEFAULT_SETTINGS["hotkey"]
        return settings

    def save_settings(self):
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(self.settings, f, ensure_ascii=False, indent=2)

    def load_data(self):
        if not DATA_FILE.exists():
            self.save_data(DEFAULT_DATA)
            return json.loads(json.dumps(DEFAULT_DATA, ensure_ascii=False))

        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)

            if "Categories" in data and "categories" not in data:
                data = {
                    "categories": [
                        {
                            "name": cat.get("Name", "Без названия"),
                            "templates": [
                                {
                                    "title": tpl.get("Title", "Без названия"),
                                    "text": tpl.get("Text", "")
                                }
                                for tpl in cat.get("Templates", [])
                            ]
                        }
                        for cat in data.get("Categories", [])
                    ]
                }
                self.save_data(data)

            if "categories" not in data or not isinstance(data["categories"], list):
                data = json.loads(json.dumps(DEFAULT_DATA, ensure_ascii=False))
                self.save_data(data)

            return data

        except Exception:
            self.save_data(DEFAULT_DATA)
            return json.loads(json.dumps(DEFAULT_DATA, ensure_ascii=False))

    def save_data(self, data=None):
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(data or self.data, f, ensure_ascii=False, indent=2)

    # =========================
    # UI
    # =========================

    def build_ui(self):
        self.grid_columnconfigure(0, weight=0, minsize=290)
        self.grid_columnconfigure(1, weight=0, minsize=330)
        self.grid_columnconfigure(2, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self.header = ctk.CTkFrame(self, fg_color=self.colors["bg"], corner_radius=0)
        self.header.grid(row=0, column=0, columnspan=3, sticky="ew", padx=18, pady=(18, 12))
        self.header.grid_columnconfigure(1, weight=1)

        self.logo = ctk.CTkLabel(
            self.header,
            text="▣  PasteHub",
            font=("Segoe UI", 28, "bold"),
            text_color=self.colors["text"]
        )
        self.logo.grid(row=0, column=0, sticky="w")

        self.search_var = ctk.StringVar()
        self.search_var.trace_add("write", self.schedule_templates_refresh)

        self.search = ctk.CTkEntry(
            self.header,
            textvariable=self.search_var,
            placeholder_text="Поиск шаблонов...",
            height=46,
            fg_color=self.colors["input"],
            border_color=self.colors["border"],
            text_color=self.colors["text"],
            placeholder_text_color=self.colors["muted"],
            corner_radius=12,
            font=("Segoe UI", 15)
        )
        self.search.grid(row=0, column=1, sticky="ew", padx=36)

        self.hotkey_label = ctk.CTkLabel(
            self.header,
            text=self.settings["hotkey"],
            font=("Segoe UI", 13),
            text_color=self.colors["muted"]
        )
        self.hotkey_label.grid(row=0, column=2, sticky="e", padx=(0, 18))

        self.settings_btn = ctk.CTkButton(
            self.header,
            text="⚙  Настройки",
            command=self.open_settings,
            height=40,
            width=132,
            corner_radius=10,
            font=("Segoe UI", 14),
            text_color=self.colors["on_accent"],
            fg_color=self.colors["accent"],
            hover_color=self.colors["accent_hover"]
        )
        self.settings_btn.grid(row=0, column=3, sticky="e")

        self.categories_card = self.card(self)
        self.categories_card.grid(row=1, column=0, sticky="nsew", padx=(18, 8), pady=(0, 18))
        self.categories_card.grid_rowconfigure(1, weight=1)
        self.categories_card.grid_columnconfigure(0, weight=1)

        self.section_title(self.categories_card, "КАТЕГОРИИ").grid(
            row=0, column=0, sticky="ew", padx=18, pady=(18, 10)
        )

        self.categories_list = ctk.CTkScrollableFrame(
            self.categories_card,
            fg_color="transparent",
            scrollbar_button_color=self.colors["border"],
            scrollbar_button_hover_color=self.colors["accent_hover"]
        )
        self.categories_list.grid(row=1, column=0, sticky="nsew", padx=12)

        category_buttons = ctk.CTkFrame(self.categories_card, fg_color="transparent")
        category_buttons.grid(row=2, column=0, sticky="ew", padx=18, pady=18)
        category_buttons.grid_columnconfigure((0, 1, 2), weight=1)

        self.add_category_btn = self.neon_button(
            category_buttons,
            "+ Категория",
            self.add_category,
            color=self.colors["accent"],
            hover=self.colors["accent_hover"]
        )
        self.add_category_btn.grid(row=0, column=0, sticky="ew", padx=(0, 6))

        self.rename_category_btn = self.neon_button(
            category_buttons,
            "Переименовать",
            self.rename_category,
            color=self.colors["surface"],
            hover=self.colors["surface_hover"]
        )
        self.rename_category_btn.grid(row=0, column=1, sticky="ew", padx=(6, 0))

        self.delete_category_btn = self.neon_button(
            category_buttons,
            "Удалить",
            self.delete_category,
            color=self.colors["danger"],
            hover=self.colors["danger_hover"]
        )
        self.delete_category_btn.grid(row=0, column=2, sticky="ew", padx=(6, 0))

        self.templates_card = self.card(self)
        self.templates_card.grid(row=1, column=1, sticky="nsew", padx=8, pady=(0, 18))
        self.templates_card.grid_rowconfigure(1, weight=1)
        self.templates_card.grid_columnconfigure(0, weight=1)

        top_templates = ctk.CTkFrame(self.templates_card, fg_color="transparent")
        top_templates.grid(row=0, column=0, sticky="ew", padx=18, pady=(18, 10))
        top_templates.grid_columnconfigure(0, weight=1)

        self.section_title(top_templates, "ШАБЛОНЫ").grid(row=0, column=0, sticky="w")

        self.add_template_btn = self.small_icon_button(top_templates, "+", self.add_template)
        self.add_template_btn.grid(row=0, column=1, padx=(8, 0))

        self.templates_list = ctk.CTkScrollableFrame(
            self.templates_card,
            fg_color="transparent",
            scrollbar_button_color=self.colors["border"],
            scrollbar_button_hover_color=self.colors["accent_hover"]
        )
        self.templates_list.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 12))

        bottom_template_buttons = ctk.CTkFrame(self.templates_card, fg_color="transparent")
        bottom_template_buttons.grid(row=2, column=0, sticky="ew", padx=18, pady=(0, 18))
        bottom_template_buttons.grid_columnconfigure((0, 1, 2), weight=1)

        self.rename_btn = self.neon_button(
            bottom_template_buttons,
            "Переименовать",
            self.rename_selected,
            color=self.colors["surface"],
            hover=self.colors["surface_hover"]
        )
        self.rename_btn.grid(row=0, column=0, sticky="ew", padx=(0, 6))

        self.move_btn = self.neon_button(
            bottom_template_buttons,
            "Переместить",
            self.move_selected_template,
            color=self.colors["surface"],
            hover=self.colors["surface_hover"]
        )
        self.move_btn.grid(row=0, column=1, sticky="ew", padx=6)

        self.delete_btn = self.neon_button(
            bottom_template_buttons,
            "Удалить",
            self.delete_selected,
            color=self.colors["danger"],
            hover=self.colors["danger_hover"]
        )
        self.delete_btn.grid(row=0, column=2, sticky="ew", padx=(6, 0))

        self.editor_card = self.card(self)
        self.editor_card.grid(row=1, column=2, sticky="nsew", padx=(8, 18), pady=(0, 18))
        self.editor_card.grid_columnconfigure(0, weight=1)
        self.editor_card.grid_rowconfigure(5, weight=1)

        self.breadcrumbs = ctk.CTkLabel(
            self.editor_card,
            text="Выберите шаблон",
            font=("Segoe UI", 14),
            text_color=self.colors["accent_text"],
            anchor="w"
        )
        self.breadcrumbs.grid(row=0, column=0, sticky="ew", padx=22, pady=(22, 8))

        self.label(self.editor_card, "НАЗВАНИЕ").grid(
            row=1, column=0, sticky="ew", padx=22, pady=(12, 6)
        )

        self.title_var = ctk.StringVar()

        self.title_entry = ctk.CTkEntry(
            self.editor_card,
            textvariable=self.title_var,
            height=52,
            fg_color=self.colors["input"],
            border_color=self.colors["border"],
            text_color=self.colors["text"],
            corner_radius=12,
            font=("Segoe UI", 17)
        )
        self.title_entry.grid(row=2, column=0, sticky="ew", padx=22, pady=(0, 16))

        self.label(self.editor_card, "ТЕКСТ / КОМАНДА / ПАРОЛЬ").grid(
            row=3, column=0, sticky="ew", padx=22, pady=(0, 6)
        )

        self.textbox = ctk.CTkTextbox(
            self.editor_card,
            fg_color=self.colors["input"],
            border_color=self.colors["border"],
            border_width=1,
            text_color=self.colors["text"],
            corner_radius=12,
            font=("Consolas", 16),
            wrap="word"
        )
        self.textbox.grid(row=5, column=0, sticky="nsew", padx=22)
        self.textbox.bind("<Double-Button-1>", lambda event: self.paste_selected())

        self.actions = ctk.CTkFrame(self.editor_card, fg_color="transparent")
        self.actions.grid(row=6, column=0, sticky="ew", padx=22, pady=22)
        self.actions.grid_columnconfigure((0, 1, 2), weight=1)

        self.save_btn = self.neon_button(
            self.actions,
            "Сохранить",
            self.save_selected,
            color=self.colors["accent"],
            hover=self.colors["accent_hover"]
        )
        self.save_btn.grid(row=0, column=0, sticky="ew", padx=(0, 8))

        self.copy_btn = self.neon_button(
            self.actions,
            "Копировать",
            self.copy_selected,
            color=self.colors["surface"],
            hover=self.colors["surface_hover"]
        )
        self.copy_btn.grid(row=0, column=1, sticky="ew", padx=8)

        self.paste_btn = self.neon_button(
            self.actions,
            "Вставить",
            self.paste_selected,
            color=self.colors["paste"],
            hover=self.colors["paste_hover"]
        )
        self.paste_btn.grid(row=0, column=2, sticky="ew", padx=(8, 0))

        self.status = ctk.CTkLabel(
            self,
            text="Tab — категории/шаблоны | ↑ ↓ — выбор | Enter — вставить шаблон",
            text_color=self.colors["muted"],
            font=("Segoe UI", 13),
            anchor="w"
        )
        self.status.grid(row=2, column=0, columnspan=2, sticky="ew", padx=(24, 12), pady=(0, 14))

        self.update_btn = ctk.CTkButton(
            self,
            text=f"↻  Проверить обновление  ·  v{APP_VERSION}",
            command=self.check_for_updates,
            height=34,
            width=270,
            anchor="e",
            fg_color="transparent",
            hover_color=self.colors["surface"],
            border_width=0,
            text_color=self.colors["muted"],
            font=("Segoe UI", 12)
        )
        self.update_btn.grid(row=2, column=2, sticky="e", padx=(12, 24), pady=(0, 14))

    def card(self, parent):
        return ctk.CTkFrame(
            parent,
            fg_color=self.colors["card"],
            border_color=self.colors["border"],
            border_width=1,
            corner_radius=18
        )

    def section_title(self, parent, text):
        return ctk.CTkLabel(
            parent,
            text=text,
            font=("Segoe UI", 14, "bold"),
            text_color=self.colors["muted"],
            anchor="w"
        )

    def label(self, parent, text):
        return ctk.CTkLabel(
            parent,
            text=text,
            font=("Segoe UI", 13, "bold"),
            text_color=self.colors["muted"],
            anchor="w"
        )

    def neon_button(self, parent, text, command, color=None, hover=None):
        button_color = color or self.colors["accent"]
        return ctk.CTkButton(
            parent,
            text=text,
            command=command,
            height=46,
            fg_color=button_color,
            hover_color=hover or self.colors["accent_hover"],
            text_color=(self.colors["text"] if button_color == self.colors["surface"]
                        else self.colors["on_accent"]),
            corner_radius=12,
            border_width=1,
            border_color=self.colors["accent_hover"],
            font=("Segoe UI", 14, "bold")
        )

    def small_icon_button(self, parent, text, command):
        return ctk.CTkButton(
            parent,
            text=text,
            command=command,
            width=38,
            height=38,
            fg_color=self.colors["surface"],
            hover_color=self.colors["accent"],
            text_color=self.colors["text"],
            corner_radius=10,
            border_width=1,
            border_color=self.colors["border"],
            font=("Segoe UI", 20, "bold")
        )

    def refresh_categories(self):
        for widget in self.categories_list.winfo_children():
            widget.destroy()

        self.category_widgets = {}

        for index, category in enumerate(self.data["categories"]):
            count = len(category.get("templates", []))
            selected = index == self.selected_category_index

            item = ctk.CTkFrame(
                self.categories_list,
                fg_color=self.colors["accent"] if selected else "transparent",
                border_width=1 if selected else 0,
                border_color=self.colors["accent_hover"],
                corner_radius=12
            )
            item.pack(fill="x", padx=0, pady=5)
            item.grid_columnconfigure(0, weight=1)

            name_label = ctk.CTkLabel(
                item,
                text=category.get("name", "Без названия"),
                anchor="w",
                justify="left",
                wraplength=185,
                text_color=self.colors["on_accent"] if selected else self.colors["text"],
                font=("Segoe UI", 15, "bold" if selected else "normal")
            )
            name_label.grid(row=0, column=0, sticky="ew", padx=(14, 8), pady=12)

            count_label = ctk.CTkLabel(
                item,
                text=str(count),
                width=34,
                height=28,
                fg_color=self.colors["accent_soft"] if selected else self.colors["surface"],
                corner_radius=10,
                text_color=self.colors["text"],
                font=("Segoe UI", 13, "bold")
            )
            count_label.grid(row=0, column=1, sticky="e", padx=(0, 12), pady=12)

            self.category_widgets[index] = (item, name_label, count_label)

            item.bind("<Button-1>", lambda e, i=index: self.select_category(i))
            name_label.bind("<Button-1>", lambda e, i=index: self.select_category(i))
            count_label.bind("<Button-1>", lambda e, i=index: self.select_category(i))

        self.refresh_templates()

    def update_category_styles(self):
        for index, widgets in self.category_widgets.items():
            item, name_label, count_label = widgets
            selected = index == self.selected_category_index
            item.configure(
                fg_color=self.colors["accent"] if selected else "transparent",
                border_width=1 if selected else 0
            )
            name_label.configure(
                text_color=self.colors["on_accent"] if selected else self.colors["text"],
                font=("Segoe UI", 15, "bold" if selected else "normal")
            )
            count_label.configure(
                fg_color=self.colors["accent_soft"] if selected else self.colors["surface"]
            )

    def schedule_templates_refresh(self, *_):
        if self.search_refresh_job is not None:
            self.after_cancel(self.search_refresh_job)
        self.search_refresh_job = self.after(120, self.refresh_templates)

    def refresh_templates(self):
        self.search_refresh_job = None
        self.template_widgets = {}
        for button in self.template_widget_pool:
            button.pack_forget()

        query = self.search_var.get().strip().lower()
        self.visible_template_indices = []

        if self.selected_category_index is None:
            return

        templates = self.data["categories"][self.selected_category_index].get("templates", [])

        visible_items = []
        for index, item in enumerate(templates):
            title = item.get("title", "")
            text = item.get("text", "")

            if query and query not in title.lower() and query not in text.lower():
                continue

            self.visible_template_indices.append(index)
            visible_items.append((index, title))

        for position, (index, title) in enumerate(visible_items):
            selected = index == self.selected_template_index

            if position < len(self.template_widget_pool):
                btn = self.template_widget_pool[position]
                btn.configure(
                    text=f">_   {title}",
                    command=lambda i=index: self.select_template(i),
                    fg_color=self.colors["accent_soft"] if selected else self.colors["surface"],
                    hover_color=self.colors["surface_hover"],
                    border_color=self.colors["accent_hover"] if selected else self.colors["border"],
                    text_color=self.colors["text"],
                    font=("Segoe UI", 14, "bold" if selected else "normal")
                )
            else:
                btn = ctk.CTkButton(
                    self.templates_list,
                    text=f">_   {title}",
                    command=lambda i=index: self.select_template(i),
                    height=58,
                    anchor="w",
                    fg_color=self.colors["accent_soft"] if selected else self.colors["surface"],
                    hover_color=self.colors["surface_hover"],
                    border_width=1,
                    border_color=self.colors["accent_hover"] if selected else self.colors["border"],
                    corner_radius=12,
                    text_color=self.colors["text"],
                    font=("Segoe UI", 14, "bold" if selected else "normal")
                )
                self.template_widget_pool.append(btn)
            btn.pack(fill="x", padx=0, pady=6)
            self.template_widgets[index] = btn

    def update_template_styles(self):
        for index, btn in self.template_widgets.items():
            selected = index == self.selected_template_index
            btn.configure(
                fg_color=self.colors["accent_soft"] if selected else self.colors["surface"],
                border_color=self.colors["accent_hover"] if selected else self.colors["border"],
                font=("Segoe UI", 14, "bold" if selected else "normal")
            )

    def select_first_template(self):
        if not self.data["categories"]:
            return

        self.selected_category_index = 0

        if self.data["categories"][0].get("templates"):
            self.selected_template_index = 0

        self.refresh_categories()
        self.load_selected_to_editor()

    def select_category(self, index):
        self.save_selected(silent=True)

        self.selected_category_index = index
        self.selected_template_index = None
        self.navigation_area = "categories"
        self.update_navigation_highlight()

        templates = self.data["categories"][index].get("templates", [])

        if templates:
            self.selected_template_index = 0

        self.update_category_styles()
        self.refresh_templates()
        self.load_selected_to_editor()

    def select_template(self, index):
        self.save_selected(silent=True)

        self.selected_template_index = index
        self.navigation_area = "templates"
        self.update_navigation_highlight()
        self.update_template_styles()
        self.load_selected_to_editor()

    def get_selected_template(self):
        if self.selected_category_index is None or self.selected_template_index is None:
            return None

        try:
            return self.data["categories"][self.selected_category_index]["templates"][self.selected_template_index]
        except Exception:
            return None

    def load_selected_to_editor(self):
        item = self.get_selected_template()

        if not item:
            self.title_var.set("")
            self.textbox.delete("1.0", "end")
            self.breadcrumbs.configure(text="Выберите шаблон")
            return

        category = self.data["categories"][self.selected_category_index]["name"]
        title = item.get("title", "")

        self.breadcrumbs.configure(text=f"{category}  ›  {title}")
        self.title_var.set(title)

        self.textbox.delete("1.0", "end")
        self.textbox.insert("1.0", item.get("text", ""))

    def save_selected(self, silent=False):
        item = self.get_selected_template()

        if not item:
            return

        title = self.title_var.get().strip() or "Без названия"
        text = self.textbox.get("1.0", "end-1c")
        changed = item.get("title", "") != title or item.get("text", "") != text

        item["title"] = title
        item["text"] = text

        if changed:
            self.save_data()

        if changed and self.search_var.get().strip():
            self.refresh_templates()
        elif changed and self.selected_template_index in self.template_widgets:
            self.template_widgets[self.selected_template_index].configure(text=f">_   {title}")

        category = self.data["categories"][self.selected_category_index]["name"]
        self.breadcrumbs.configure(text=f"{category}  ›  {title}")

        if not silent:
            self.status.configure(text="Сохранено")

    def copy_selected(self):
        self.save_selected(silent=True)

        item = self.get_selected_template()

        if not item:
            return

        pyperclip.copy(item.get("text", ""))
        self.status.configure(text="Скопировано")

    def paste_selected(self):
        self.save_selected(silent=True)

        item = self.get_selected_template()

        if not item:
            return

        text = item.get("text", "")

        if not text:
            return

        pyperclip.copy(text)
        self.withdraw()
        self.after(180, self.do_paste)

    def do_paste(self):
        user32.keybd_event(VK_CONTROL, 0, 0, 0)
        user32.keybd_event(VK_V, 0, 0, 0)
        user32.keybd_event(VK_V, 0, KEYEVENTF_KEYUP, 0)
        user32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0)

        self.status.configure(text="Вставлено")

    # =========================
    # UPDATES
    # =========================

    def check_for_updates(self):
        if not GITHUB_REPOSITORY:
            messagebox.showinfo(
                "Проверка обновлений",
                "Репозиторий GitHub ещё не настроен.",
                parent=self
            )
            return

        self.update_btn.configure(state="disabled", text="Проверяю обновления…")
        self.status.configure(text="Проверяю наличие новой версии…")
        threading.Thread(target=self.fetch_latest_release, daemon=True).start()

    def fetch_latest_release(self):
        url = f"https://api.github.com/repos/{GITHUB_REPOSITORY}/releases/latest"
        request = urllib.request.Request(
            url,
            headers={
                "Accept": "application/vnd.github+json",
                "User-Agent": f"{APP_NAME}/{APP_VERSION}"
            }
        )

        try:
            with urllib.request.urlopen(request, timeout=12) as response:
                release = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            message = "Релизы пока не опубликованы" if error.code == 404 else f"Ошибка GitHub: {error.code}"
            self.after(0, lambda: self.finish_update_check(error=message))
            return
        except Exception as error:
            self.after(0, lambda: self.finish_update_check(error=f"Не удалось проверить обновления: {error}"))
            return

        latest_version = str(release.get("tag_name", "")).lstrip("vV")
        download_url = release.get("html_url", f"https://github.com/{GITHUB_REPOSITORY}/releases/latest")

        for asset in release.get("assets", []):
            if str(asset.get("name", "")).lower().endswith(".exe"):
                download_url = asset.get("browser_download_url", download_url)
                break

        self.after(0, lambda: self.finish_update_check(latest_version, download_url))

    @staticmethod
    def version_tuple(version):
        try:
            return tuple(int(part) for part in version.split("."))
        except (TypeError, ValueError):
            return (0,)

    def finish_update_check(self, latest_version="", download_url="", error=""):
        self.update_btn.configure(
            state="normal",
            text=f"↻  Проверить обновление  ·  v{APP_VERSION}"
        )

        if error:
            self.status.configure(text=error)
            messagebox.showwarning("Проверка обновлений", error, parent=self)
            return

        if self.version_tuple(latest_version) > self.version_tuple(APP_VERSION):
            self.status.configure(text=f"Доступна новая версия: v{latest_version}")
            if messagebox.askyesno(
                "Доступно обновление",
                f"Доступна версия v{latest_version}.\nСейчас установлена v{APP_VERSION}.\n\nСкачать обновление?",
                parent=self
            ):
                webbrowser.open(download_url)
        else:
            self.status.configure(text=f"Установлена актуальная версия v{APP_VERSION}")
            messagebox.showinfo(
                "Проверка обновлений",
                f"У вас установлена актуальная версия v{APP_VERSION}.",
                parent=self
            )

    def add_category(self):
        name = self.ask_dialog("Новая категория", "Название категории:")

        if not name:
            return

        self.data["categories"].append({
            "name": name,
            "templates": []
        })

        self.selected_category_index = len(self.data["categories"]) - 1
        self.selected_template_index = None

        self.save_data()
        self.refresh_categories()
        self.load_selected_to_editor()

    def add_template(self):
        if self.selected_category_index is None:
            return

        title = self.ask_dialog("Новый шаблон", "Название шаблона:")

        if not title:
            return

        category = self.data["categories"][self.selected_category_index]

        category.setdefault("templates", []).append({
            "title": title,
            "text": ""
        })

        self.selected_template_index = len(category["templates"]) - 1

        self.save_data()
        self.refresh_categories()
        self.load_selected_to_editor()

    def move_selected_template(self):
        item = self.get_selected_template()
        if item is None or self.selected_category_index is None:
            messagebox.showinfo(
                "Переместить шаблон",
                "Сначала выберите шаблон.",
                parent=self
            )
            return

        targets = [
            (index, category.get("name", "Без названия"))
            for index, category in enumerate(self.data["categories"])
            if index != self.selected_category_index
        ]
        if not targets:
            messagebox.showinfo(
                "Переместить шаблон",
                "Создайте ещё одну категорию, чтобы переместить шаблон.",
                parent=self
            )
            return

        self.save_selected(silent=True)
        source_index = self.selected_category_index
        template_index = self.selected_template_index
        title = item.get("title", "Без названия")
        labels = [f"{name}  ·  {index + 1}" for index, name in targets]
        target_by_label = {label: index for label, (index, _) in zip(labels, targets)}

        dialog = ctk.CTkToplevel(self)
        dialog.title("Переместить шаблон")
        dialog.geometry("440x230")
        dialog.resizable(False, False)
        dialog.configure(fg_color=self.colors["bg"])
        dialog.transient(self)
        dialog.grab_set()

        ctk.CTkLabel(
            dialog,
            text=f"Куда переместить «{title}»?",
            font=("Segoe UI", 16, "bold"),
            text_color=self.colors["text"],
            anchor="w"
        ).pack(fill="x", padx=24, pady=(24, 10))

        selected_target = ctk.StringVar(value=labels[0])
        target_menu = ctk.CTkOptionMenu(
            dialog,
            values=labels,
            variable=selected_target,
            height=44,
            fg_color=self.colors["surface"],
            button_color=self.colors["accent"],
            button_hover_color=self.colors["accent_hover"],
            text_color=self.colors["text"],
            dropdown_fg_color=self.colors["card"],
            dropdown_hover_color=self.colors["surface_hover"],
            dropdown_text_color=self.colors["text"],
            font=("Segoe UI", 14)
        )
        target_menu.pack(fill="x", padx=24)

        buttons = ctk.CTkFrame(dialog, fg_color="transparent")
        buttons.pack(fill="x", padx=24, pady=24)

        def confirm_move():
            target_index = target_by_label[selected_target.get()]
            source = self.data["categories"][source_index]
            moved_item = source["templates"].pop(template_index)
            self.data["categories"][target_index].setdefault("templates", []).append(moved_item)

            remaining = source.get("templates", [])
            self.selected_category_index = source_index
            self.selected_template_index = min(template_index, len(remaining) - 1) if remaining else None
            self.navigation_area = "templates"

            self.save_data()
            dialog.destroy()
            self.refresh_categories()
            self.update_navigation_highlight()
            self.load_selected_to_editor()
            target_name = self.data["categories"][target_index].get("name", "Без названия")
            self.status.configure(text=f"Шаблон «{title}» перемещён в «{target_name}»")

        ctk.CTkButton(
            buttons,
            text="Отмена",
            command=dialog.destroy,
            width=100,
            height=40,
            fg_color=self.colors["surface"],
            hover_color=self.colors["surface_hover"]
        ).pack(side="right")
        ctk.CTkButton(
            buttons,
            text="Переместить",
            command=confirm_move,
            width=130,
            height=40,
            fg_color=self.colors["accent"],
            hover_color=self.colors["accent_hover"]
        ).pack(side="right", padx=(0, 8))

        dialog.bind("<Return>", lambda event: confirm_move())
        dialog.bind("<Escape>", lambda event: dialog.destroy())
        target_menu.focus_set()

    def rename_category(self):
        if self.selected_category_index is None:
            return

        category = self.data["categories"][self.selected_category_index]

        new_name = self.ask_dialog(
            "Переименовать категорию",
            "Новое название категории:",
            category.get("name", "")
        )

        if not new_name:
            return

        category["name"] = new_name

        self.save_data()
        self.refresh_categories()
        self.load_selected_to_editor()
        self.status.configure(text="Категория переименована")

    def delete_category(self):
        if self.selected_category_index is None:
            return

        category = self.data["categories"][self.selected_category_index]
        name = category.get("name", "Без названия")
        templates_count = len(category.get("templates", []))

        details = f"\nВместе с ней будут удалены шаблоны: {templates_count}." if templates_count else ""
        if not messagebox.askyesno(
            "Удалить категорию",
            f"Удалить категорию «{name}»?{details}",
            parent=self
        ):
            return

        deleted_index = self.selected_category_index
        self.data["categories"].pop(deleted_index)

        if self.data["categories"]:
            self.selected_category_index = min(deleted_index, len(self.data["categories"]) - 1)
            templates = self.data["categories"][self.selected_category_index].get("templates", [])
            self.selected_template_index = 0 if templates else None
        else:
            self.selected_category_index = None
            self.selected_template_index = None

        self.navigation_area = "categories"
        self.save_data()
        self.refresh_categories()
        self.load_selected_to_editor()
        self.status.configure(text=f"Категория «{name}» удалена")

    # =========================
    # KEYBOARD NAVIGATION
    # =========================

    def bind_keyboard_navigation(self):
        self.bind("<Tab>", self.switch_navigation_area)
        self.bind("<Shift-Tab>", self.switch_navigation_area)
        self.bind("<Up>", lambda event: self.move_selection(-1))
        self.bind("<Down>", lambda event: self.move_selection(1))
        self.bind("<Left>", lambda event: self.set_navigation_area("categories"))
        self.bind("<Right>", lambda event: self.set_navigation_area("templates"))
        self.bind("<Return>", self.activate_selection)

    def is_editing_text(self):
        focused = self.focus_get()
        editors = (self.search, self.title_entry, self.textbox)

        while focused is not None:
            if focused in editors:
                return True
            focused = getattr(focused, "master", None)

        return False

    def switch_navigation_area(self, event=None):
        target = "templates" if self.navigation_area == "categories" else "categories"
        return self.set_navigation_area(target, force=True)

    def set_navigation_area(self, area, force=False):
        if self.is_editing_text() and not force:
            return None

        self.navigation_area = area
        self.update_navigation_highlight()

        if area == "categories":
            if self.selected_category_index is None and self.data["categories"]:
                self.select_category(0)
            self.status.configure(text="Навигация: категории | ↑ ↓ — выбор | Tab/→ — шаблоны")
        else:
            if self.selected_category_index is None:
                return "break"
            if self.selected_template_index not in self.visible_template_indices:
                if self.visible_template_indices:
                    self.select_template(self.visible_template_indices[0])
            self.status.configure(text="Навигация: шаблоны | ↑ ↓ — выбор | Enter — вставить")

        self.focus_set()
        return "break"

    def update_navigation_highlight(self):
        if not hasattr(self, "categories_card") or not hasattr(self, "templates_card"):
            return

        active_color = self.colors["accent_text"]
        inactive_color = self.colors["border"]

        self.categories_card.configure(
            border_color=active_color if self.navigation_area == "categories" else inactive_color,
            border_width=2 if self.navigation_area == "categories" else 1
        )
        self.templates_card.configure(
            border_color=active_color if self.navigation_area == "templates" else inactive_color,
            border_width=2 if self.navigation_area == "templates" else 1
        )

    def move_selection(self, direction):
        if self.is_editing_text():
            return None

        if self.navigation_area == "categories":
            count = len(self.data["categories"])
            if not count:
                return "break"
            current = self.selected_category_index if self.selected_category_index is not None else 0
            self.select_category((current + direction) % count)
        else:
            if not self.visible_template_indices:
                return "break"
            try:
                position = self.visible_template_indices.index(self.selected_template_index)
            except ValueError:
                position = 0 if direction > 0 else len(self.visible_template_indices) - 1
            else:
                position = (position + direction) % len(self.visible_template_indices)
            self.select_template(self.visible_template_indices[position])

        return "break"

    def activate_selection(self, event=None):
        if self.is_editing_text():
            return None
        if self.navigation_area == "templates" and self.get_selected_template():
            self.paste_selected()
            return "break"
        return None

    def rename_selected(self):
        if self.selected_template_index is not None:
            item = self.get_selected_template()

            if not item:
                return

            new_title = self.ask_dialog(
                "Переименовать шаблон",
                "Новое название:",
                item.get("title", "")
            )

            if not new_title:
                return

            item["title"] = new_title

        elif self.selected_category_index is not None:
            self.rename_category()
            return

        self.save_data()
        self.refresh_categories()
        self.load_selected_to_editor()

    def delete_selected(self):
        if self.selected_template_index is not None and self.selected_category_index is not None:
            category = self.data["categories"][self.selected_category_index]
            category["templates"].pop(self.selected_template_index)

            if category["templates"]:
                self.selected_template_index = min(
                    self.selected_template_index,
                    len(category["templates"]) - 1
                )
            else:
                self.selected_template_index = None

        elif self.selected_category_index is not None:
            self.data["categories"].pop(self.selected_category_index)

            if self.data["categories"]:
                self.selected_category_index = min(
                    self.selected_category_index,
                    len(self.data["categories"]) - 1
                )

                templates = self.data["categories"][self.selected_category_index]["templates"]
                self.selected_template_index = 0 if templates else None
            else:
                self.selected_category_index = None
                self.selected_template_index = None

        self.save_data()
        self.refresh_categories()
        self.load_selected_to_editor()

    def ask_dialog(self, title, label, default=""):
        dialog = ctk.CTkToplevel(self)
        dialog.title(title)
        dialog.geometry("420x190")
        dialog.resizable(False, False)
        dialog.configure(fg_color=self.colors["bg"])
        dialog.transient(self)
        dialog.grab_set()

        result = {"value": None}

        ctk.CTkLabel(
            dialog,
            text=label,
            font=("Segoe UI", 15, "bold"),
            text_color=self.colors["text"]
        ).pack(anchor="w", padx=22, pady=(22, 8))

        entry = ctk.CTkEntry(
            dialog,
            height=42,
            fg_color=self.colors["input"],
            border_color=self.colors["border"],
            text_color=self.colors["text"],
            corner_radius=12,
            font=("Segoe UI", 15)
        )
        entry.pack(fill="x", padx=22)
        entry.insert(0, default)
        entry.focus()

        buttons = ctk.CTkFrame(dialog, fg_color="transparent")
        buttons.pack(fill="x", padx=22, pady=20)

        def ok():
            value = entry.get().strip()
            if value:
                result["value"] = value
            dialog.destroy()

        def cancel():
            dialog.destroy()

        ctk.CTkButton(
            buttons,
            text="ОК",
            command=ok,
            width=90,
            height=38,
            fg_color=self.colors["accent"],
            hover_color=self.colors["accent_hover"],
            corner_radius=10
        ).pack(side="right", padx=(8, 0))

        ctk.CTkButton(
            buttons,
            text="Отмена",
            command=cancel,
            width=100,
            height=38,
            fg_color=self.colors["surface"],
            hover_color=self.colors["surface_hover"],
            corner_radius=10
        ).pack(side="right")

        dialog.wait_window()
        return result["value"]

    # =========================
    # SETTINGS
    # =========================

    @staticmethod
    def parse_hotkey(value):
        parts = [part.strip() for part in value.split("+") if part.strip()]
        modifier_names = {
            "ctrl": (MOD_CONTROL, "Ctrl"), "control": (MOD_CONTROL, "Ctrl"),
            "alt": (MOD_ALT, "Alt"), "shift": (MOD_SHIFT, "Shift"),
            "win": (MOD_WIN, "Win"), "windows": (MOD_WIN, "Win")
        }
        modifiers = 0
        display_modifiers = []
        key_name = None

        for part in parts:
            normalized = part.lower()
            if normalized in modifier_names:
                flag, display = modifier_names[normalized]
                if not modifiers & flag:
                    modifiers |= flag
                    display_modifiers.append(display)
            elif key_name is None:
                key_name = part.upper()
            else:
                raise ValueError("Укажите одну основную клавишу")

        if not modifiers:
            raise ValueError("Добавьте Ctrl, Alt, Shift или Win")
        if not key_name:
            raise ValueError("Добавьте основную клавишу")

        if len(key_name) == 1 and (key_name.isalpha() or key_name.isdigit()):
            vk = ord(key_name)
        elif key_name == "SPACE":
            vk, key_name = VK_SPACE, "Space"
        elif key_name.startswith("F") and key_name[1:].isdigit() and 1 <= int(key_name[1:]) <= 12:
            vk = 0x6F + int(key_name[1:])
        else:
            raise ValueError("Основная клавиша: A–Z, 0–9, F1–F12 или Space")

        return modifiers, vk, " + ".join(display_modifiers + [key_name])

    def open_settings(self):
        dialog = ctk.CTkToplevel(self)
        dialog.title("Настройки PasteHub")
        dialog.geometry("500x480")
        dialog.resizable(False, False)
        dialog.configure(fg_color=self.colors["bg"])
        dialog.transient(self)
        dialog.grab_set()
        dialog.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            dialog, text="Настройки", font=("Segoe UI", 24, "bold"),
            text_color=self.colors["text"]
        ).grid(row=0, column=0, sticky="w", padx=28, pady=(26, 18))

        settings_card = self.card(dialog)
        settings_card.grid(row=1, column=0, sticky="ew", padx=28)
        settings_card.grid_columnconfigure(0, weight=1)

        self.label(settings_card, "ГОРЯЧАЯ КЛАВИША ОТКРЫТИЯ / СКРЫТИЯ").grid(
            row=0, column=0, sticky="w", padx=20, pady=(18, 6)
        )
        hotkey_var = ctk.StringVar(value=self.settings["hotkey"])
        hotkey_entry = ctk.CTkEntry(
            settings_card, textvariable=hotkey_var, height=44,
            fg_color=self.colors["input"], border_color=self.colors["border"],
            text_color=self.colors["text"], font=("Segoe UI", 15)
        )
        hotkey_entry.grid(row=1, column=0, sticky="ew", padx=20)
        ctk.CTkLabel(
            settings_card, text="Пример: Ctrl + Shift + P · клавиши A–Z, 0–9, F1–F12, Space",
            text_color=self.colors["muted"], font=("Segoe UI", 11)
        ).grid(row=2, column=0, sticky="w", padx=20, pady=(4, 14))

        self.label(settings_card, "ТЕМА").grid(row=3, column=0, sticky="w", padx=20, pady=(0, 6))
        theme_var = ctk.StringVar(value=self.settings["theme"])
        theme_menu = ctk.CTkOptionMenu(
            settings_card, variable=theme_var, values=list(THEMES), height=42,
            fg_color=self.colors["accent"], button_color=self.colors["accent"],
            button_hover_color=self.colors["accent_hover"], text_color=self.colors["on_accent"],
            dropdown_fg_color=self.colors["card"], dropdown_text_color=self.colors["text"],
            dropdown_hover_color=self.colors["surface_hover"]
        )
        theme_menu.grid(row=4, column=0, sticky="ew", padx=20, pady=(0, 14))

        autostart_var = ctk.BooleanVar(value=self.is_autostart_enabled())
        ctk.CTkCheckBox(
            settings_card, text="Запускать PasteHub вместе с Windows",
            variable=autostart_var, height=28, font=("Segoe UI", 14),
            text_color=self.colors["text"], fg_color=self.colors["accent"],
            hover_color=self.colors["accent_hover"], border_color=self.colors["border"]
        ).grid(row=5, column=0, sticky="w", padx=20, pady=(0, 18))

        error_label = ctk.CTkLabel(
            dialog, text="", text_color=self.colors["danger_hover"], font=("Segoe UI", 12)
        )
        error_label.grid(row=2, column=0, sticky="w", padx=30, pady=(6, 0))

        buttons = ctk.CTkFrame(dialog, fg_color="transparent")
        buttons.grid(row=3, column=0, sticky="e", padx=28, pady=14)

        def apply():
            try:
                _, _, normalized_hotkey = self.parse_hotkey(hotkey_var.get())
            except ValueError as e:
                error_label.configure(text=str(e))
                return

            theme_changed = theme_var.get() != self.settings["theme"]
            self.settings["hotkey"] = normalized_hotkey
            self.settings["theme"] = theme_var.get()
            self.save_settings()
            self.set_autostart(autostart_var.get())
            self.reload_hotkey()
            dialog.destroy()

            if theme_changed:
                self.apply_theme()
            else:
                self.hotkey_label.configure(text=normalized_hotkey)
                self.status.configure(text="Настройки сохранены")

        ctk.CTkButton(
            buttons, text="Отмена", command=dialog.destroy, width=100, height=40,
            fg_color=self.colors["surface"], hover_color=self.colors["surface_hover"]
        ).pack(side="left", padx=(0, 8))
        ctk.CTkButton(
            buttons, text="Сохранить", command=apply, width=120, height=40,
            fg_color=self.colors["accent"], hover_color=self.colors["accent_hover"]
        ).pack(side="left")

    def apply_theme(self):
        self.save_selected(silent=True)
        self.colors = THEMES[self.settings["theme"]]
        ctk.set_appearance_mode(self.colors["mode"])
        if self.search_refresh_job is not None:
            self.after_cancel(self.search_refresh_job)
            self.search_refresh_job = None
        for widget in self.winfo_children():
            widget.destroy()
        self.category_widgets = {}
        self.template_widgets = {}
        self.template_widget_pool = []
        self.configure(fg_color=self.colors["bg"])
        self.build_ui()
        self.update_navigation_highlight()
        self.refresh_categories()
        self.load_selected_to_editor()
        self.status.configure(text=f"Тема «{self.settings['theme']}» применена")

    def reload_hotkey(self):
        if self.hotkey_thread_id:
            user32.PostThreadMessageW(self.hotkey_thread_id, WM_RELOAD_HOTKEY, 0, 0)

    def register_hotkeys(self):
        self.hotkey_thread_id = ctypes.windll.kernel32.GetCurrentThreadId()

        def register_current():
            modifiers, vk, display = self.parse_hotkey(self.settings["hotkey"])
            ok = user32.RegisterHotKey(None, HOTKEY_ID, modifiers, vk)
            if not ok:
                self.after(0, lambda: self.status.configure(
                    text=f"Не удалось зарегистрировать {display}: сочетание уже занято"
                ))
            return ok

        register_current()

        msg = wintypes.MSG()

        while True:
            result = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)

            if result == 0:
                break

            if msg.message == WM_HOTKEY and msg.wParam == HOTKEY_ID:
                self.after(0, self.toggle_window)
            elif msg.message == WM_RELOAD_HOTKEY:
                user32.UnregisterHotKey(None, HOTKEY_ID)
                register_current()

            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

    def toggle_window(self):
        if self.state() == "withdrawn" or not self.winfo_viewable():
            self.deiconify()
            self.lift()
            self.focus_force()
        else:
            self.withdraw()

    def hide_window(self):
        self.withdraw()

    def is_autostart_enabled(self):
        try:
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Run",
                0,
                winreg.KEY_READ
            )

            value, _ = winreg.QueryValueEx(key, APP_NAME)
            key.Close()

            return bool(value)

        except Exception:
            return False

    def set_autostart(self, enabled):
        try:
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Run",
                0,
                winreg.KEY_SET_VALUE
            )

            if enabled:
                exe = sys.executable
                script_path = os.path.abspath(__file__)

                if exe.lower().endswith("python.exe") or exe.lower().endswith("pythonw.exe"):
                    command = f'"{exe}" "{script_path}"'
                else:
                    command = f'"{exe}"'

                winreg.SetValueEx(
                    key,
                    APP_NAME,
                    0,
                    winreg.REG_SZ,
                    command
                )

                self.status.configure(text="Автозапуск включён")

            else:
                try:
                    winreg.DeleteValue(key, APP_NAME)
                except FileNotFoundError:
                    pass

                self.status.configure(text="Автозапуск выключен")

            key.Close()

        except Exception as e:
            self.status.configure(text=f"Ошибка автозапуска: {e}")


if __name__ == "__main__":
    app = PasteHub()
    app.mainloop()
