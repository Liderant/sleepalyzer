from logic import *
from model import *

import tkinter as tk
from tkinter import messagebox, filedialog
import tkinter.font as tkfont
import tkinter.ttk as ttk

import customtkinter as ctk

import threading
from datetime import datetime

import json
import os

from sklearn.model_selection import train_test_split
from sklearn.multioutput import MultiOutputRegressor

# ---------- Инициализация Matplotlib для встраивания в Tkinter ----------
try:
    import matplotlib
    matplotlib.use("TkAgg")
    # Настройка цветовой схемы графиков под темную тему
    matplotlib.rcParams.update({
        "figure.facecolor": "#1a1a1a",
        "axes.facecolor":   "#242424",
        "axes.edgecolor":   "#555555",
        "axes.labelcolor":  "white",
        "xtick.color":      "white",
        "ytick.color":      "white",
        "text.color":       "white",
        "grid.color":       "#555555",
        "legend.facecolor": "#242424",
        "legend.edgecolor": "#555555",
    })
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    HAS_MATPLOTLIB = True
except Exception:
    HAS_MATPLOTLIB = False

# ---------- Константы ----------
# Признаки (X) и целевая переменная (Y)
TIME_FEATURES    = ["woke_up"]       # Время подъема
NUMERIC_FEATURES = ["sleep_quality"] # Качество сна (0-10)
TARGET_COLUMN    = "went_to_bed"     # Время отхода ко сну (целевая переменная)
REQUIRED_COLUMNS = [TARGET_COLUMN] + TIME_FEATURES + NUMERIC_FEATURES
DEFAULT_CSV = "sleep_log.csv"

# Минимум записей для обучения: 5 — ровно столько,
# чтобы train_test_split(test_size=1) дал 4 train + 1 test
MIN_RECORDS = 5

EMPTY_TABLE_COLUMNS = [
    "number", "went_to_bed", "woke_up", "sleep_quality", "duration_h",
]

CONFIG_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "sleep_app_config.json")
FONT_MIN, FONT_MAX, FONT_DEFAULT = 8, 24, 11

# Цветовая палитра приложения
COLOR_BG         = "#1a1a1a"
COLOR_FRAME      = "#242424"
COLOR_FRAME_ALT  = "#2b2b2b"
COLOR_ACCENT     = "#1f538d"
COLOR_ACCENT_HOV = "#2563b0"
COLOR_TEXT       = "#e0e0e0"
COLOR_TEXT_DIM   = "#8a8a8a"
COLOR_DANGER     = "#b03a3a"
COLOR_DANGER_HOV = "#c94a4a"
COLOR_SUCCESS    = "#2ea043"


# ---------- Работа с конфигурацией ----------
def load_config():
    """Загружает настройки пользователя (размер шрифта, последний прогноз) из JSON."""
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def save_config(cfg):
    """Сохраняет настройки пользователя в JSON."""
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

class SleepApp:
    """Главный класс приложения, управляющий UI и бизнес-логикой."""
    def __init__(self, root):
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("dark-blue")

        self.root = root
        self.root.title("Прогноз времени отхода ко сну")
        self.root.geometry("960x960")
        self.root.configure(fg_color=COLOR_BG)

        cfg = load_config()
        self.font_size = int(cfg.get("font_size", FONT_DEFAULT))
        self._last_width = 0

        # Состояние приложения
        self.csv_path = cfg.get("last_csv_path", DEFAULT_CSV)
        self.df = None
        self.model = None
        self.test_mae = None
        self.training = False
        self.sort_col = None
        self.sort_asc = True

        # Инициализация шрифтов
        self.font_normal = ctk.CTkFont(size=self.font_size)
        self.font_bold   = ctk.CTkFont(size=self.font_size, weight="bold")
        self.font_title  = ctk.CTkFont(size=self.font_size + 2, weight="bold")
        self.font_mono   = ctk.CTkFont(size=self.font_size, family="Courier New")

        # Построение интерфейса
        self._build_ui()
        self._restore_state(cfg)
        self._apply_font_size(self.font_size)
        
        # Обработчики событий окна
        self.root.bind("<Configure>", self._on_root_configure)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        
        # Запуск обучения в фоновом режиме после инициализации UI
        self.root.after(100, self._train_async)

    # ---------- Хелперы интерфейса ----------
    def _labeled_frame(self, parent, title):
        """Создает рамку с заголовком для группировки элементов."""
        outer = ctk.CTkFrame(parent, fg_color=COLOR_FRAME)
        ctk.CTkLabel(outer, text=title, font=self.font_bold,
                     anchor="w", text_color=COLOR_TEXT).pack(
            fill="x", padx=12, pady=(8, 4))
        inner = ctk.CTkFrame(outer, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=12, pady=(0, 10))
        return outer, inner
    
    def _remember_csv_path(self, path):
        """Запоминает путь к последнему CSV и сохраняет его в конфиг."""
        self.csv_path = path
        self.file_var.set(path)
        cfg = load_config()
        cfg["last_csv_path"] = path
        save_config(cfg)

    # ---------- Интерфейс: верхняя панель и вкладки ----------
    def _build_ui(self):
        # Верхняя панель с настройками шрифта
        top = ctk.CTkFrame(self.root, fg_color=COLOR_FRAME)
        top.pack(fill="x", padx=10, pady=(10, 0))

        ctk.CTkLabel(top, text="Размер шрифта:", font=self.font_normal,
                     text_color=COLOR_TEXT).pack(side="left", padx=(12, 4), pady=8)

        self.font_size_var = tk.StringVar(value=str(self.font_size))
        self.font_size_cb = ctk.CTkComboBox(
            top,
            values=[str(x) for x in range(FONT_MIN, FONT_MAX + 1)],
            variable=self.font_size_var,
            state="readonly",
            width=80,
            font=self.font_normal,
            command=lambda _v=None: self._on_font_size_change())
        self.font_size_cb.pack(side="left", pady=8)

        # Строка статуса (ошибки, процесс обучения, результаты)
        status_frame = ctk.CTkFrame(self.root, fg_color="transparent")
        status_frame.pack(fill="x", padx=10, pady=(6, 0))
        self.status_var = tk.StringVar(value="Инициализация...")
        self.status_label = tk.Label(
            status_frame, textvariable=self.status_var,
            bg=COLOR_BG, fg="#5aa9ff", justify="left", anchor="w",
            font=self.font_normal)
        self.status_label.pack(fill="x")

        # Панель загрузки данных
        file_frame = ctk.CTkFrame(self.root, fg_color=COLOR_FRAME)
        file_frame.pack(fill="x", padx=10, pady=(6, 8))

        ctk.CTkLabel(file_frame, text="Данные", font=self.font_bold,
                     anchor="w", text_color=COLOR_TEXT).pack(
            fill="x", padx=12, pady=(8, 4))

        top_row = ctk.CTkFrame(file_frame, fg_color="transparent")
        top_row.pack(fill="x", padx=12, pady=(0, 4))

        self.file_var = tk.StringVar(value=self.csv_path)
        self.file_entry = ctk.CTkEntry(
            top_row, textvariable=self.file_var, state="disabled",
            font=self.font_normal)
        self.file_entry.pack(side="left", fill="x", expand=True)

        self.create_btn = ctk.CTkButton(
            top_row, text="Создать пустую таблицу…", width=180,
            font=self.font_normal,
            fg_color=COLOR_ACCENT, hover_color=COLOR_ACCENT_HOV,
            command=self._create_empty_csv)
        self.create_btn.pack(side="left", padx=(6, 0))

        self.load_btn = ctk.CTkButton(
            top_row, text="Загрузить CSV…", width=130,
            font=self.font_normal,
            fg_color=COLOR_ACCENT, hover_color=COLOR_ACCENT_HOV,
            command=self._choose_file)
        self.load_btn.pack(side="left", padx=(6, 0))

        self.retrain_btn = ctk.CTkButton(
            top_row, text="Обучить заново", width=130,
            font=self.font_normal,
            fg_color=COLOR_ACCENT, hover_color=COLOR_ACCENT_HOV,
            command=self._train_async)
        self.retrain_btn.pack(side="left", padx=(6, 0))

        self.file_hint_label = tk.Label(
            file_frame,
            text=(f"Обязательные столбцы: {', '.join(REQUIRED_COLUMNS)}  "
                  f"(время в ЧЧ:ММ, качество 0–10, минимум {MIN_RECORDS} записей)"),
            bg=COLOR_FRAME, fg=COLOR_TEXT_DIM,
            justify="left", anchor="w", font=self.font_normal)
        self.file_hint_label.pack(fill="x", padx=12, pady=(0, 8))

        # Вкладки
        self.tabview = ctk.CTkTabview(
            self.root, fg_color=COLOR_FRAME,
            segmented_button_selected_color=COLOR_ACCENT,
            segmented_button_selected_hover_color=COLOR_ACCENT_HOV,
            command=self._on_tab_change)
        self.tabview.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        tab_main = self.tabview.add("Прогноз")
        tab_journal = self.tabview.add("Журнал")
        tab_stats = self.tabview.add("Статистика")
        tab_charts = self.tabview.add("Графики")

        self._build_main_tab(tab_main)
        self._build_journal_tab(tab_journal)
        self._build_stats_tab(tab_stats)
        self._build_charts_tab(tab_charts)

    # ---------- Вкладка "Прогноз" ----------
    def _build_main_tab(self, parent):
        parent.configure(fg_color="transparent")
        parent.columnconfigure(0, weight=1, uniform="col")
        parent.columnconfigure(1, weight=1, uniform="col")

        # Блок добавления новой записи
        add_frame, add_inner = self._labeled_frame(parent, "Добавить запись о сне")
        add_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 6))

        col1 = ctk.CTkFrame(add_inner, fg_color="transparent")
        col1.pack(fill="x")
        col1.columnconfigure(1, weight=1)

        ctk.CTkLabel(col1, text="Отход (ЧЧ:ММ):", font=self.font_normal,
                     anchor="w", text_color=COLOR_TEXT).grid(
            row=0, column=0, sticky="w", pady=3)
        self.new_went_var = tk.StringVar(value="23:00")
        ctk.CTkEntry(col1, textvariable=self.new_went_var, width=100,
                     font=self.font_normal).grid(
            row=0, column=1, sticky="ew", padx=(6, 0))

        ctk.CTkLabel(col1, text="Подъём (ЧЧ:ММ):", font=self.font_normal,
                     anchor="w", text_color=COLOR_TEXT).grid(
            row=1, column=0, sticky="w", pady=3)
        self.new_woke_var = tk.StringVar(value="07:00")
        ctk.CTkEntry(col1, textvariable=self.new_woke_var, width=100,
                     font=self.font_normal).grid(
            row=1, column=1, sticky="ew", padx=(6, 0))

        ctk.CTkLabel(col1, text="Качество (0–10):", font=self.font_normal,
                     anchor="w", text_color=COLOR_TEXT).grid(
            row=2, column=0, sticky="w", pady=3)
        self.new_quality_var = tk.StringVar(value="")
        ctk.CTkEntry(col1, textvariable=self.new_quality_var, width=100,
                     font=self.font_normal).grid(
            row=2, column=1, sticky="ew", padx=(6, 0))

        self.retrain_after_add_var = tk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            add_inner, text="Переобучить после добавления/правки",
            variable=self.retrain_after_add_var,
            font=self.font_normal,
            text_color=COLOR_TEXT).pack(anchor="w", pady=(10, 0))

        self.add_btn = ctk.CTkButton(
            add_inner, text="Добавить запись",
            font=self.font_normal,
            fg_color=COLOR_ACCENT, hover_color=COLOR_ACCENT_HOV,
            command=self._add_record)
        self.add_btn.pack(fill="x", pady=(8, 0))

        # Блок прогноза
        predict_frame, predict_inner = self._labeled_frame(parent, "Прогноз")
        predict_frame.grid(row=0, column=1, sticky="nsew", padx=(6, 0))

        col2 = ctk.CTkFrame(predict_inner, fg_color="transparent")
        col2.pack(fill="x")
        col2.columnconfigure(1, weight=1)

        ctk.CTkLabel(col2, text="Проснуться (ЧЧ:ММ):",
                     font=self.font_normal, anchor="w",
                     text_color=COLOR_TEXT).grid(
            row=0, column=0, sticky="w", pady=3)
        self.wake_var = tk.StringVar(value="07:00")
        ctk.CTkEntry(col2, textvariable=self.wake_var, width=100,
                     font=self.font_normal).grid(
            row=0, column=1, sticky="ew", padx=(6, 0))

        ctk.CTkLabel(col2, text="Качество (0–10):",
                     font=self.font_normal, anchor="w",
                     text_color=COLOR_TEXT).grid(
            row=1, column=0, sticky="w", pady=3)
        self.quality_var = tk.StringVar(value="")
        ctk.CTkEntry(col2, textvariable=self.quality_var, width=100,
                     font=self.font_normal).grid(
            row=1, column=1, sticky="ew", padx=(6, 0))

        self.predict_btn = ctk.CTkButton(
            predict_inner, text="Рекомендовать",
            font=self.font_normal, state="disabled",
            fg_color=COLOR_SUCCESS, hover_color="#3cb854",
            command=self._predict)
        self.predict_btn.pack(fill="x", pady=(8, 0))

        # Блок результата
        result_frame, result_inner = self._labeled_frame(
            parent, "Результат (24-часовой формат)")
        result_frame.grid(row=1, column=0, columnspan=2, sticky="ew",
                          pady=(8, 0))
        self.result_var = tk.StringVar(value="—")
        self.result_label = ctk.CTkLabel(
            result_inner, textvariable=self.result_var,
            justify="left", anchor="w", font=self.font_normal,
            text_color=COLOR_TEXT)
        self.result_label.pack(fill="x")

    # ---------- Вкладка "Журнал" ----------
    def _build_journal_tab(self, parent):
        parent.configure(fg_color="transparent")
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(1, weight=1)

        # Панель фильтров
        filter_frame = ctk.CTkFrame(parent, fg_color=COLOR_FRAME_ALT)
        filter_frame.grid(row=0, column=0, sticky="ew", pady=(0, 6))

        ctk.CTkLabel(filter_frame, text="Качество:", font=self.font_normal,
                     text_color=COLOR_TEXT).pack(side="left", padx=(10, 4), pady=8)
        self.filter_qmin_var = tk.StringVar(value="")
        ctk.CTkEntry(filter_frame, textvariable=self.filter_qmin_var,
                     width=50, font=self.font_normal).pack(side="left")
        ctk.CTkLabel(filter_frame, text="—", font=self.font_normal,
                     text_color=COLOR_TEXT).pack(side="left", padx=2)
        self.filter_qmax_var = tk.StringVar(value="")
        ctk.CTkEntry(filter_frame, textvariable=self.filter_qmax_var,
                     width=50, font=self.font_normal).pack(side="left")

        ctk.CTkLabel(filter_frame, text="   Длит., ч:", font=self.font_normal,
                     text_color=COLOR_TEXT).pack(side="left", padx=(10, 4))
        self.filter_dmin_var = tk.StringVar(value="")
        ctk.CTkEntry(filter_frame, textvariable=self.filter_dmin_var,
                     width=50, font=self.font_normal).pack(side="left")
        ctk.CTkLabel(filter_frame, text="—", font=self.font_normal,
                     text_color=COLOR_TEXT).pack(side="left", padx=2)
        self.filter_dmax_var = tk.StringVar(value="")
        ctk.CTkEntry(filter_frame, textvariable=self.filter_dmax_var,
                     width=50, font=self.font_normal).pack(side="left")

        ctk.CTkButton(filter_frame, text="Применить", width=90,
                      font=self.font_normal,
                      fg_color=COLOR_ACCENT, hover_color=COLOR_ACCENT_HOV,
                      command=self._refresh_journal).pack(side="left", padx=(10, 0))
        ctk.CTkButton(filter_frame, text="Сброс", width=80,
                      font=self.font_normal,
                      fg_color=COLOR_FRAME, hover_color="#3a3a3a",
                      command=self._reset_filters).pack(side="left", padx=(6, 10))

        # Таблица с записями (Treeview)
        tree_container = ctk.CTkFrame(parent, fg_color=COLOR_FRAME_ALT)
        tree_container.grid(row=1, column=0, sticky="nsew")
        tree_container.columnconfigure(0, weight=1)
        tree_container.rowconfigure(0, weight=1)

        self._setup_tree_style()

        columns = ("number", "went", "woke", "duration", "quality")
        headers = {"number": "№", "went": "Отход", "woke": "Подъём",
                   "duration": "Длит., ч", "quality": "Качество"}
        widths  = {"number": 60, "went": 100, "woke": 100,
                   "duration": 100, "quality": 90}

        self.tree = ttk.Treeview(
            tree_container, columns=columns, show="headings",
            height=12, selectmode="extended")
        for col in columns:
            self.tree.heading(col, text=headers[col],
                              command=lambda c=col: self._sort_by(c))
            self.tree.column(col, width=widths[col], anchor="center")

        vsb = ctk.CTkScrollbar(tree_container, command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew",
                       padx=(6, 0), pady=6)
        vsb.grid(row=0, column=1, sticky="ns", padx=(0, 6), pady=6)

        # Кнопки управления записями
        btns_frame = ctk.CTkFrame(parent, fg_color="transparent")
        btns_frame.grid(row=2, column=0, sticky="ew", pady=(6, 0))

        self.edit_btn = ctk.CTkButton(
            btns_frame, text="Редактировать", width=140,
            font=self.font_normal,
            fg_color=COLOR_ACCENT, hover_color=COLOR_ACCENT_HOV,
            command=self._edit_selected)
        self.edit_btn.pack(side="left")

        self.delete_btn = ctk.CTkButton(
            btns_frame, text="Удалить", width=100,
            font=self.font_normal,
            fg_color=COLOR_DANGER, hover_color=COLOR_DANGER_HOV,
            command=self._delete_selected)
        self.delete_btn.pack(side="left", padx=(6, 0))

        ctk.CTkLabel(
            btns_frame, text="(двойной клик по строке — редактировать)",
            font=self.font_normal, text_color=COLOR_TEXT_DIM).pack(
            side="left", padx=(12, 0))

        self.tree.bind("<Double-1>", lambda e: self._edit_selected())

    def _setup_tree_style(self):
        """Настраивает стиль таблицы Treeview под темную тему."""
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except Exception:
            pass
        try:
            family = self.font_normal.cget("family") or "Segoe UI"
        except Exception:
            family = "Segoe UI"
        size = self.font_size
        style.configure("Treeview",
                        background=COLOR_FRAME_ALT,
                        foreground=COLOR_TEXT,
                        fieldbackground=COLOR_FRAME_ALT,
                        rowheight=max(24, size * 2 + 8),
                        borderwidth=0,
                        font=(family, size))
        style.configure("Treeview.Heading",
                        background=COLOR_ACCENT,
                        foreground="white",
                        borderwidth=0,
                        font=(family, size, "bold"))
        style.map("Treeview",
                  background=[("selected", COLOR_ACCENT)],
                  foreground=[("selected", "white")])

    # ---------- Вкладка "Статистика" ----------
    def _build_stats_tab(self, parent):
        parent.configure(fg_color="transparent")
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(0, weight=1)

        self.stats_text = ctk.CTkTextbox(
            parent, wrap="word", font=self.font_mono,
            fg_color=COLOR_FRAME_ALT, text_color=COLOR_TEXT, border_width=0)
        self.stats_text.grid(row=0, column=0, sticky="nsew")
        self.stats_text.configure(state="disabled")
        self._set_stats_text("Нет данных — загрузите CSV или создайте пустую таблицу.")

    def _set_stats_text(self, text):
        """Обновляет текстовое поле статистики."""
        if not hasattr(self, "stats_text"):
            return
        self.stats_text.configure(state="normal")
        self.stats_text.delete("1.0", "end")
        self.stats_text.insert("1.0", text)
        self.stats_text.configure(state="disabled")

    # ---------- Вкладка "Графики" ----------
    def _build_charts_tab(self, parent):
        parent.configure(fg_color="transparent")

        if not HAS_MATPLOTLIB:
            ctk.CTkLabel(
                parent,
                text="Для графиков установите matplotlib:\n\npip install matplotlib",
                font=self.font_normal, text_color="#ff6b6b",
                justify="left").pack(pady=40)
            self.fig = None
            self.canvas = None
            return

        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(1, weight=1)

        # Выпадающий список выбора типа графика
        sel_frame = ctk.CTkFrame(parent, fg_color="transparent")
        sel_frame.grid(row=0, column=0, sticky="ew", pady=(0, 6))

        ctk.CTkLabel(sel_frame, text="Тип графика:",
                     font=self.font_normal, text_color=COLOR_TEXT).pack(side="left")

        self.chart_type_var = tk.StringVar(value="Время отхода")
        combo = ctk.CTkComboBox(
            sel_frame, variable=self.chart_type_var, state="readonly",
            values=["Время отхода", "Длительность", "Качество",
                    "Факт vs прогноз"],
            width=200, font=self.font_normal,
            command=lambda _v=None: self._draw_chart())
        combo.pack(side="left", padx=(6, 0))

        # Контейнер для графика
        canvas_frame = ctk.CTkFrame(parent, fg_color=COLOR_FRAME_ALT)
        canvas_frame.grid(row=1, column=0, sticky="nsew")
        canvas_frame.columnconfigure(0, weight=1)
        canvas_frame.rowconfigure(0, weight=1)

        self.fig = Figure(figsize=(7, 4.5), dpi=100, facecolor="#1a1a1a")
        self.canvas = FigureCanvasTkAgg(self.fig, master=canvas_frame)
        self.canvas.get_tk_widget().configure(
            bg="#1a1a1a", highlightthickness=0)
        self.canvas.get_tk_widget().grid(row=0, column=0, sticky="nsew",
                                          padx=6, pady=6)
        self._draw_chart()

    def _draw_chart(self):
        """Отрисовывает выбранный тип графика."""
        if not HAS_MATPLOTLIB or self.fig is None:
            return
        self.fig.clear()
        ax = self.fig.add_subplot(111)

        if self.df is None or len(self.df) == 0:
            ax.text(0.5, 0.5, "Нет данных", ha="center", va="center",
                    transform=ax.transAxes)
            ax.set_xticks([]); ax.set_yticks([])
            self.canvas.draw()
            return

        chart_type = (self.chart_type_var.get()
                      if hasattr(self, "chart_type_var") else "Время отхода")
        df = self.df

        try:
            if chart_type == "Время отхода":
                went_h = df[TARGET_COLUMN].apply(parse_time_to_hours).values
                y = shift_for_plot(went_h) # Сдвигаем для непрерывности графика
                x = np.arange(len(y))
                ax.plot(x, y, marker="o", linestyle="-",
                        color="#4a9eff", markersize=6)
                ax.set_xlabel("Запись #")
                ax.set_ylabel("Время отхода")
                ax.set_title("Динамика времени отхода ко сну")
                self._apply_hour_ticks(ax, y)
                ax.grid(True, alpha=0.3)

            elif chart_type == "Длительность":
                if "duration_h" in df.columns and df["duration_h"].notna().any():
                    y = df["duration_h"].astype(float).fillna(0).values
                else:
                    went = df[TARGET_COLUMN].apply(parse_time_to_hours).values
                    woke = df[TIME_FEATURES[0]].apply(parse_time_to_hours).values
                    y = (woke - went) % 24.0
                x = np.arange(len(y))
                ax.plot(x, y, marker="o", linestyle="-",
                        color="#3cb854", markersize=6)
                ax.axhline(8, color="orange", linestyle="--", label="8 ч") # Норма 8 часов
                ax.set_xlabel("Запись #")
                ax.set_ylabel("Длительность, ч")
                ax.set_title("Динамика длительности сна")
                ax.grid(True, alpha=0.3)
                ax.legend()

            elif chart_type == "Качество":
                y = df[NUMERIC_FEATURES[0]].astype(float).values
                x = np.arange(len(y))
                ax.plot(x, y, marker="o", linestyle="-",
                        color="#a371f7", markersize=6)
                ax.set_ylim(0, 10)
                ax.set_xlabel("Запись #")
                ax.set_ylabel("Качество (0–10)")
                ax.set_title("Динамика качества сна")
                ax.grid(True, alpha=0.3)

            elif chart_type == "Факт vs прогноз":
                if self.model is None:
                    ax.text(0.5, 0.5, "Обучите модель для прогноза",
                            ha="center", va="center", transform=ax.transAxes)
                    ax.set_xticks([]); ax.set_yticks([])
                else:
                    # Делаем предсказание для всех записей, чтобы сравнить с фактом
                    went_h = df[TARGET_COLUMN].apply(parse_time_to_hours).values
                    woke_h = df[TIME_FEATURES[0]].apply(parse_time_to_hours).values
                    quality = df[NUMERIC_FEATURES[0]].astype(float).values
                    
                    # Подготовка признаков (sin/cos для времени подъема)
                    woke_angle = to_angle(woke_h)
                    X = np.column_stack([np.sin(woke_angle),
                                         np.cos(woke_angle), quality])
                    
                    # Получаем предсказания (sin и cos целевой переменной)
                    pred = self.model.predict(X)
                    went_h_pred = from_sincos(pred[:, 0], pred[:, 1])

                    xs = shift_for_plot(went_h)
                    ys = shift_for_plot(went_h_pred)
                    all_vals = np.concatenate([xs, ys])
                    lo = max(int(np.floor(all_vals.min())) - 1, 12)
                    hi = int(np.ceil(all_vals.max())) + 1

                    # Точечный график факт vs прогноз
                    ax.scatter(xs, ys, alpha=0.7, color="#4a9eff",
                               edgecolors="white", s=50)
                    # Идеальная линия y = x
                    ax.plot([lo, hi], [lo, hi], "r--", label="45°")
                    ax.set_xlim(lo, hi); ax.set_ylim(lo, hi)
                    ax.set_xticks(range(lo, hi + 1))
                    ax.set_xticklabels([f"{(t % 24):02d}" for t in range(lo, hi + 1)])
                    ax.set_yticks(range(lo, hi + 1))
                    ax.set_yticklabels([f"{(t % 24):02d}" for t in range(lo, hi + 1)])
                    ax.set_xlabel("Факт (час)")
                    ax.set_ylabel("Прогноз (час)")
                    ax.set_title("Факт vs прогноз времени отхода")
                    ax.grid(True, alpha=0.3)
                    ax.legend()

            self.fig.tight_layout()
            self.canvas.draw()
        except Exception:
            ax.clear()
            ax.text(0.5, 0.5, "Не удалось построить график",
                    ha="center", va="center", transform=ax.transAxes)
            self.canvas.draw()

    def _apply_hour_ticks(self, ax, hours_plot):
        """Настраивает подписи оси Y в формате часов (00, 01, ... 23)."""
        lo = max(int(np.floor(np.min(hours_plot))) - 1, 12)
        hi = int(np.ceil(np.max(hours_plot))) + 1
        ax.set_yticks(range(lo, hi + 1))
        ax.set_yticklabels([f"{(t % 24):02d}" for t in range(lo, hi + 1)])

    # ---------- Фильтры и сортировка ----------
    def _apply_filters(self, df):
        """Применяет фильтры по качеству и длительности к DataFrame."""
        if df is None or len(df) == 0:
            return df
        mask = pd.Series(True, index=df.index)

        # Фильтр по качеству
        qmin = self._safe_float(self.filter_qmin_var.get())
        qmax = self._safe_float(self.filter_qmax_var.get())
        if qmin is not None:
            mask &= df[NUMERIC_FEATURES[0]] >= qmin
        if qmax is not None:
            mask &= df[NUMERIC_FEATURES[0]] <= qmax

        # Фильтр по длительности
        if "duration_h" in df.columns:
            dur = df["duration_h"]
        else:
            went = df[TARGET_COLUMN].apply(parse_time_to_hours)
            woke = df[TIME_FEATURES[0]].apply(parse_time_to_hours)
            dur = (woke - went) % 24.0
        dmin = self._safe_float(self.filter_dmin_var.get())
        dmax = self._safe_float(self.filter_dmax_var.get())
        if dmin is not None:
            mask &= dur >= dmin
        if dmax is not None:
            mask &= dur <= dmax
        return df[mask]

    @staticmethod
    def _safe_float(s):
        """Безопасно преобразует строку в float. Возвращает None при ошибке."""
        try:
            s = str(s).strip()
            return float(s) if s else None
        except Exception:
            return None

    def _sort_by(self, col):
        """Обрабатывает клик по заголовку таблицы для сортировки."""
        if self.sort_col == col:
            self.sort_asc = not self.sort_asc
        else:
            self.sort_col = col
            self.sort_asc = True
        self._refresh_journal()

    def _reset_filters(self):
        """Сбрасывает все фильтры и сортировку."""
        for v in (self.filter_qmin_var, self.filter_qmax_var,
                  self.filter_dmin_var, self.filter_dmax_var):
            v.set("")
        self.sort_col = None
        self.sort_asc = True
        self._refresh_journal()

    def _refresh_journal(self):
        """Обновляет таблицу в соответствии с фильтрами и сортировкой."""
        if not hasattr(self, "tree"):
            return
        for item in self.tree.get_children():
            self.tree.delete(item)
        if self.df is None or len(self.df) == 0:
            self._update_headings()
            return

        df_view = self._apply_filters(self.df)

        # Сортировка
        if self.sort_col and len(df_view) > 0:
            try:
                if self.sort_col == "number":
                    key = (df_view["number"] if "number" in df_view.columns
                           else pd.Series(df_view.index + 1, index=df_view.index))
                elif self.sort_col == "went":
                    key = df_view[TARGET_COLUMN].apply(parse_time_to_hours)
                elif self.sort_col == "woke":
                    key = df_view[TIME_FEATURES[0]].apply(parse_time_to_hours)
                elif self.sort_col == "duration":
                    if "duration_h" in df_view.columns:
                        key = df_view["duration_h"]
                    else:
                        key = (df_view[TIME_FEATURES[0]].apply(parse_time_to_hours)
                               - df_view[TARGET_COLUMN].apply(parse_time_to_hours)
                               ) % 24.0
                elif self.sort_col == "quality":
                    key = df_view[NUMERIC_FEATURES[0]]
                else:
                    key = pd.Series(range(len(df_view)), index=df_view.index)
                df_view = df_view.assign(_k=key).sort_values(
                    "_k", ascending=self.sort_asc).drop(columns="_k")
            except Exception:
                pass

        # Заполнение таблицы
        for idx, row in df_view.iterrows():
            number = row.get("number", idx + 1)
            if pd.isna(number):
                number = idx + 1
            try:
                number = int(number)
            except Exception:
                number = idx + 1

            went = row.get(TARGET_COLUMN, "")
            woke = row.get(TIME_FEATURES[0], "")

            dur_raw = row.get("duration_h", None)
            if dur_raw is not None and not pd.isna(dur_raw):
                try:
                    dur = f"{float(dur_raw):.2f}"
                except Exception:
                    dur = str(dur_raw)
            else:
                try:
                    dur = f"{duration_between(parse_time_to_hours(went), parse_time_to_hours(woke)):.2f}"
                except Exception:
                    dur = "—"

            qual = row.get(NUMERIC_FEATURES[0], "")
            if pd.isna(qual):
                qual = ""
            else:
                try:
                    qual = f"{float(qual):g}"
                except Exception:
                    qual = str(qual)

            self.tree.insert("", "end", iid=str(idx),
                             values=(number, went, woke, dur, qual))

        self._update_headings()

    def _update_headings(self):
        """Обновляет заголовки таблицы, добавляя стрелки сортировки."""
        base = {"number": "№", "went": "Отход", "woke": "Подъём",
                "duration": "Длит., ч", "quality": "Качество"}
        for col, title in base.items():
            if self.sort_col == col:
                arrow = " ▲" if self.sort_asc else " ▼"
                self.tree.heading(col, text=title + arrow)
            else:
                self.tree.heading(col, text=title)

    # ---------- Статистика ----------
    def _refresh_stats(self):
        """Рассчитывает и выводит описательную статистику по данным."""
        if self.df is None or len(self.df) == 0:
            self._set_stats_text("Нет данных — добавьте первую запись.")
            return

        df = self.df.dropna(subset=REQUIRED_COLUMNS).reset_index(drop=True)
        if len(df) == 0:
            self._set_stats_text("Все записи содержат NaN — статистика недоступна.")
            return

        went_h = df[TARGET_COLUMN].apply(parse_time_to_hours).values
        woke_h = df[TIME_FEATURES[0]].apply(parse_time_to_hours).values

        if "duration_h" in df.columns:
            dur = df["duration_h"].dropna().astype(float).values
            if len(dur) == 0:
                dur = (woke_h - went_h) % 24.0
        else:
            dur = (woke_h - went_h) % 24.0

        qual = df[NUMERIC_FEATURES[0]].dropna().astype(float).values

        def circ_mean(h):
            """Вычисляет циклическое среднее для времени (чтобы 23:00 и 01:00 давали 00:00, а не 12:00)."""
            a = to_angle(h)
            return float(from_sincos(np.mean(np.sin(a)), np.mean(np.cos(a))))

        lines = []
        lines.append(f"Всего записей: {len(df)}")
        if len(df) < MIN_RECORDS:
            lines.append(f"(минимум для обучения: {MIN_RECORDS})")
        elif len(df) < 20:
            lines.append("(мало данных — прогноз может быть неточным)")
        lines.append("")
        lines.append(f"Среднее время отхода: {hours_to_hhmm(circ_mean(went_h))}")
        lines.append(f"Среднее время подъёма: {hours_to_hhmm(circ_mean(woke_h))}")
        lines.append("")
        lines.append("Длительность сна (ч):")
        lines.append(f"  мин:       {dur.min():.2f}")
        lines.append(f"  макс:      {dur.max():.2f}")
        lines.append(f"  среднее:   {dur.mean():.2f}")
        lines.append(f"  медиана:   {float(np.median(dur)):.2f}")
        lines.append(f"  ст.откл.:  {dur.std():.2f}")
        lines.append("")

        if len(qual) > 0:
            lines.append("Качество сна (0–10):")
            lines.append(f"  мин:       {qual.min():g}")
            lines.append(f"  макс:      {qual.max():g}")
            lines.append(f"  среднее:   {qual.mean():.2f}")
            lines.append(f"  медиана:   {float(np.median(qual)):.2f}")
            lines.append("")
            lines.append("Распределение качества:")
            counts = {}
            for q in qual:
                k = int(round(q))
                counts[k] = counts.get(k, 0) + 1
            max_c = max(counts.values()) if counts else 1
            for k in sorted(counts):
                bar = "█" * max(1, int(round(counts[k] / max_c * 25))) # Простая ASCII-гистограмма
                lines.append(f"  {k:2d}: {bar} {counts[k]}")

        self._set_stats_text("\n".join(lines))

    def _refresh_all(self):
        """Обновляет все визуальные компоненты (журнал, статистику, графики)."""
        self._refresh_journal()
        self._refresh_stats()
        self._draw_chart()

    # ---------- Восстановление состояния при запуске ----------
    def _restore_state(self, cfg):
        last_csv = cfg.get("last_csv_path", "")
        if last_csv:
            self.csv_path = last_csv
            self.file_var.set(last_csv)
        """Восстанавливает последний ввод пользователя из конфига."""
        last_wake = cfg.get("last_wake", "")
        last_quality = cfg.get("last_quality", "")
        last_result = cfg.get("last_result", "")
        last_time = cfg.get("last_result_time", "")
        if last_wake:
            self.wake_var.set(last_wake)
        if last_quality:
            self.quality_var.set(last_quality)
        if last_result:
            header = (f"[сохранённый прогноз от {last_time}]\n"
                      if last_time else "[сохранённый прогноз]\n")
            self.result_var.set(header + last_result)

    def _on_close(self):
        """Действия при закрытии приложения: сохраняем настройки и уничтожаем окно."""
        cfg = load_config()
        cfg["font_size"] = self.font_size
        cfg["last_csv_path"] = self.csv_path
        save_config(cfg)
        self.root.destroy()

    def _on_tab_change(self):
        """Обработчик переключения вкладок. Перерисовывает график при переходе на соответствующую вкладку."""
        try:
            if self.tabview.get() == "Графики":
                self._draw_chart()
        except Exception:
            pass

    # ---------- Управление шрифтом ----------
    def _on_font_size_change(self):
        """Обработчик изменения размера шрифта из выпадающего списка."""
        try:
            size = int(self.font_size_var.get())
        except ValueError:
            return
        size = max(FONT_MIN, min(FONT_MAX, size))
        if size == self.font_size:
            return
        self.font_size = size
        self._apply_font_size(size)
        cfg = load_config()
        cfg["font_size"] = size
        save_config(cfg)

    def _apply_font_size(self, size):
        """Применяет новый размер шрифта ко всем компонентам интерфейса и перестраивает окно."""
        size = int(size)
        self.font_normal.configure(size=size)
        self.font_bold.configure(size=size)
        self.font_title.configure(size=size + 2)
        self.font_mono.configure(size=size)

        self._setup_tree_style()
        try:
            self.status_label.configure(font=self.font_normal)
            self.file_hint_label.configure(font=self.font_normal)
        except Exception:
            pass

        self._update_wraplengths()

        # Подгоняем размер окна под новый шрифт
        self.root.update_idletasks()
        req_w = self.root.winfo_reqwidth()
        req_h = self.root.winfo_reqheight()
        cur_w = self.root.winfo_width() or req_w
        cur_h = self.root.winfo_height() or req_h
        self.root.geometry(f"{max(req_w, cur_w)}x{max(req_h, cur_h)}")

    def _update_wraplengths(self, width=None):
        """Обновляет длину переноса текста для длинных меток (статус, подсказки)."""
        w = (width if width is not None else self.root.winfo_width()) - 40
        w = max(w, 260)
        for attr in ("status_label", "file_hint_label"):
            lbl = getattr(self, attr, None)
            if lbl is not None:
                try:
                    lbl.configure(wraplength=w)
                except Exception:
                    pass

    def _on_root_configure(self, event):
        """Обработчик изменения размера окна для адаптивного переноса текста."""
        if event.widget is not self.root or event.width == self._last_width:
            return
        self._last_width = event.width
        self._update_wraplengths(width=event.width)

    # ---------- Блокировка интерфейса во время обучения ----------
    def _set_busy(self, busy: bool):
        """Блокирует/разблокирует кнопки во время фонового обучения модели."""
        self.training = busy
        state = "disabled" if busy else "normal"
        self.load_btn.configure(state=state)
        self.retrain_btn.configure(state=state)
        self.create_btn.configure(state=state)
        self.add_btn.configure(state=state)
        if hasattr(self, "edit_btn"):   self.edit_btn.configure(state=state)
        if hasattr(self, "delete_btn"): self.delete_btn.configure(state=state)
        if busy or self.model is None:
            self.predict_btn.configure(state="disabled")
        else:
            self.predict_btn.configure(state="normal")

    # ---------- Создание пустой таблицы ----------
    def _create_empty_csv(self):
        """Создает новый пустой CSV-файл с необходимыми столбцами."""
        if self.training:
            return
        path = filedialog.asksaveasfilename(
            title="Создать пустую таблицу сна",
            defaultextension=".csv",
            initialdir=os.path.dirname(os.path.abspath(__file__)) or ".",
            initialfile="sleep_log.csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
        )
        if not path:
            return

        try:
            empty_df = pd.DataFrame(columns=EMPTY_TABLE_COLUMNS)
            empty_df.to_csv(path, index=False)
        except Exception as e:
            messagebox.showerror("Ошибка создания файла", str(e))
            return

        self._remember_csv_path(path)
        self.df = empty_df
        self.sort_col = None
        self.sort_asc = True
        self._reset_filters()

        self._refresh_all()
        self.status_var.set(
            f"Создана пустая таблица: {path}\n"
            f"Столбцы: {', '.join(EMPTY_TABLE_COLUMNS)}\n"
            f"Добавьте записи — обучение начнётся с {MIN_RECORDS} строк."
        )

    # ---------- Загрузка файла и запуск обучения ----------
    def _choose_file(self):
        """Открывает диалог выбора CSV-файла и запускает обучение."""
        if self.training:
            return
        path = filedialog.askopenfilename(
            title="Выберите CSV с данными",
            initialdir=os.path.dirname(os.path.abspath(__file__)) or ".",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
        )
        if not path:
            return
        self._train_async(path)

    def _train_async(self, path=None):
        """Запускает обучение модели в отдельном потоке, чтобы не блокировать интерфейс."""
        if self.training:
            return
        path = path or self.csv_path

        if not os.path.exists(path):
            if self.model is None:
                self.status_var.set(
                    f"Файл «{path}» не найден.\n"
                    f"Создайте пустую таблицу или загрузите существующий CSV."
                )
            else:
                self.status_var.set(
                    f"Файл «{path}» не найден. Оставлена прежняя модель."
                )
            return

        self._set_busy(True)
        self.status_var.set(f"Обучение на {path}...")

        # Предварительная загрузка данных для отображения в UI
        try:
            df_preview = pd.read_csv(path).dropna(
                subset=REQUIRED_COLUMNS).reset_index(drop=True)
            self.df = df_preview
            self._refresh_all()
        except Exception:
            pass

        # Запускаем тяжелую работу в отдельном потоке
        threading.Thread(target=self._train, args=(path,), daemon=True).start()

    def _train(self, path):
        """
        Основная функция обучения модели.
        Выполняется в фоновом потоке.
        """
        try:
            df = pd.read_csv(path)

            # Валидация столбцов
            missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
            if missing:
                raise ValueError(
                    "В файле нет нужных столбцов:\n  " + ", ".join(missing) +
                    "\n\nТребуются:\n  " + ", ".join(REQUIRED_COLUMNS))

            before = len(df)
            df = df.dropna(subset=REQUIRED_COLUMNS).reset_index(drop=True)
            dropped = before - len(df)
            n = len(df)
            if n < MIN_RECORDS:
                raise ValueError(
                    f"Слишком мало строк: {n}. "
                    f"Нужно хотя бы {MIN_RECORDS}. "
                    f"Добавьте ещё записи и нажмите «Обучить заново».")

            # Парсинг времени в дробные часы
            df["_went_h"] = df[TARGET_COLUMN].apply(parse_time_to_hours)
            df["_woke_h"] = df[TIME_FEATURES[0]].apply(parse_time_to_hours)

            # Инженерия признаков:
            # Время подъема переводим в sin/cos, чтобы модель понимала цикличность.
            # Качество оставляем как есть.
            woke_angle = to_angle(df["_woke_h"].values)
            quality = df[NUMERIC_FEATURES].to_numpy(dtype=float).reshape(-1, 1)
            X = np.hstack([
                np.sin(woke_angle).reshape(-1, 1),
                np.cos(woke_angle).reshape(-1, 1),
                quality,
            ])

            # Целевую переменную (время отхода) тоже переводим в sin/cos.
            # Модель будет предсказывать два числа (sin и cos), а затем мы восстановим время.
            went_angle = to_angle(df["_went_h"].values)
            Y = np.stack([np.sin(went_angle), np.cos(went_angle)], axis=1)

            # Гарантируем хотя бы 1 тестовую запись
            test_size = max(1, int(round(0.2 * n)))
            X_tr, X_te, Y_tr, Y_te = train_test_split(
                X, Y, test_size=test_size, random_state=42)

            # Создаем и обучаем модель (MultiOutputRegressor для двух целей: sin и cos)
            base = build_estimator(n)
            model = MultiOutputRegressor(base)
            model.fit(X_tr, Y_tr)

            # Оценка качества на тестовой выборке
            pred = model.predict(X_te)
            y_pred_h = from_sincos(pred[:, 0], pred[:, 1])
            y_true_h = from_sincos(Y_te[:, 0], Y_te[:, 1])
            # Используем циклическую абсолютную ошибку (MAE в часах)
            mae = float(circular_abs_error(y_pred_h, y_true_h).mean())

            # Передаем результаты обратно в главный поток
            self.root.after(
                0, lambda: self._on_trained(path, df, model, mae, dropped))

        except Exception as e:
            err = str(e)
            self.root.after(0, lambda: self._on_train_error(err))

    def _on_trained(self, path, df, model, mae, dropped):
        """Колбэк успешного завершения обучения (выполняется в главном потоке)."""
        self._remember_csv_path(path)
        self.df = df
        self.model = model
        self.test_mae = mae
        self._set_busy(False)

        quality_note = ""
        if len(df) < 20:
            quality_note = "  (мало данных, MAE завышен)"
        msg = (f"Готово: {path}\n"
               f"Строк: {len(df)}, Test circular MAE: {mae:.2f} ч{quality_note}")
        if dropped:
            msg += f" (пропущено {dropped} строк с NaN)"
        self.status_var.set(msg)

        # Заполняем поля качества медианным значением, если они пустые
        med_q = float(df[NUMERIC_FEATURES[0]].median())
        if not self.quality_var.get().strip():
            self.quality_var.set(f"{med_q:g}")
        if not self.new_quality_var.get().strip():
            self.new_quality_var.set(f"{med_q:g}")

        self._refresh_all()

    def _on_train_error(self, err):
        """Колбэк ошибки обучения."""
        had_model = self.model is not None
        self._set_busy(False)
        self.status_var.set(
            "Ошибка загрузки — оставлена прежняя модель."
            if had_model else
            f"Модель не обучена: {err}"
        )
        self._refresh_all()
        # «Слишком мало строк» — ожидаемо, без всплывающего окна
        if "Слишком мало строк" not in err:
            messagebox.showerror("Ошибка обучения", err)

    # ---------- Сохранение изменений в CSV ----------
    def _save_current_df(self):
        """Сохраняет текущий DataFrame в CSV-файл."""
        try:
            self.df.to_csv(self.csv_path, index=False)
            return True
        except Exception as e:
            messagebox.showerror("Ошибка сохранения", str(e))
            return False

    # ---------- Переобучение после изменений ----------
    def _maybe_retrain(self, base_msg):
        """Запускает переобучение, если включена галочка и достаточно данных."""
        if not self.retrain_after_add_var.get():
            self.status_var.set(base_msg)
            return
        if len(self.df) >= MIN_RECORDS:
            self.status_var.set(base_msg)
            self._train_async()
        else:
            self.status_var.set(
                base_msg + f" (обучение с {MIN_RECORDS} записей, "
                           f"сейчас {len(self.df)})"
            )

    # ---------- Редактирование записи ----------
    def _edit_selected(self):
        """Открывает диалоговое окно для редактирования выбранной записи."""
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Редактирование", "Выберите запись.")
            return
        if len(sel) > 1:
            messagebox.showinfo("Редактирование",
                                "Выберите одну запись для правки.")
            return
        try:
            idx = int(sel[0])
        except Exception:
            return
        if idx not in self.df.index:
            return
        row = self.df.loc[idx]

        # Создание модального окна
        dlg = ctk.CTkToplevel(self.root)
        dlg.title("Редактировать запись")
        dlg.geometry("360x280")
        dlg.transient(self.root)
        dlg.grab_set()
        dlg.configure(fg_color=COLOR_BG)

        went_var = tk.StringVar(value=str(row[TARGET_COLUMN]))
        woke_var = tk.StringVar(value=str(row[TIME_FEATURES[0]]))
        qual_var = tk.StringVar(value=f"{float(row[NUMERIC_FEATURES[0]]):g}")

        frm = ctk.CTkFrame(dlg, fg_color=COLOR_FRAME)
        frm.pack(fill="both", expand=True, padx=12, pady=12)
        frm.columnconfigure(1, weight=1)

        ctk.CTkLabel(frm, text="Отход (ЧЧ:ММ):", font=self.font_normal,
                     anchor="w", text_color=COLOR_TEXT).grid(
            row=0, column=0, sticky="w", padx=10, pady=(10, 4))
        ctk.CTkEntry(frm, textvariable=went_var, width=120,
                     font=self.font_normal).grid(
            row=0, column=1, sticky="ew", padx=(0, 10), pady=(10, 4))

        ctk.CTkLabel(frm, text="Подъём (ЧЧ:ММ):", font=self.font_normal,
                     anchor="w", text_color=COLOR_TEXT).grid(
            row=1, column=0, sticky="w", padx=10, pady=4)
        ctk.CTkEntry(frm, textvariable=woke_var, width=120,
                     font=self.font_normal).grid(
            row=1, column=1, sticky="ew", padx=(0, 10), pady=4)

        ctk.CTkLabel(frm, text="Качество (0–10):", font=self.font_normal,
                     anchor="w", text_color=COLOR_TEXT).grid(
            row=2, column=0, sticky="w", padx=10, pady=4)
        ctk.CTkEntry(frm, textvariable=qual_var, width=120,
                     font=self.font_normal).grid(
            row=2, column=1, sticky="ew", padx=(0, 10), pady=4)

        def save():
            """Валидирует и сохраняет изменения в DataFrame."""
            try:
                went_h = hhmm_to_hours(went_var.get())
                woke_h = hhmm_to_hours(woke_var.get())
                quality = float(qual_var.get())
                if not (0 <= quality <= 10):
                    raise ValueError("Качество должно быть 0–10.")
            except Exception as e:
                messagebox.showerror("Ошибка", str(e), parent=dlg)
                return

            self.df.loc[idx, TARGET_COLUMN]       = hours_to_hhmm(went_h)
            self.df.loc[idx, TIME_FEATURES[0]]    = hours_to_hhmm(woke_h)
            self.df.loc[idx, NUMERIC_FEATURES[0]] = quality
            if "duration_h" in self.df.columns:
                self.df.loc[idx, "duration_h"] = round(
                    duration_between(went_h, woke_h), 2)

            if not self._save_current_df():
                return

            dlg.destroy()
            self._refresh_all()
            self._maybe_retrain(f"Запись #{idx+1} обновлена.")

        btns = ctk.CTkFrame(frm, fg_color="transparent")
        btns.grid(row=3, column=0, columnspan=2, sticky="ew",
                  padx=10, pady=(14, 10))
        ctk.CTkButton(
            btns, text="Сохранить", font=self.font_normal,
            fg_color=COLOR_SUCCESS, hover_color="#3cb854",
            command=save).pack(side="left", expand=True, fill="x")
        ctk.CTkButton(
            btns, text="Отмена", font=self.font_normal,
            fg_color=COLOR_FRAME_ALT, hover_color="#3a3a3a",
            command=dlg.destroy).pack(side="left", expand=True,
                                      fill="x", padx=(6, 0))

    # ---------- Удаление записей ----------
    def _delete_selected(self):
        """Удаляет выбранные записи из DataFrame и CSV."""
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Удаление", "Выберите запись(и).")
            return
        try:
            indices = [int(x) for x in sel]
        except Exception:
            return
        n = len(indices)
        if not messagebox.askyesno(
                "Удаление",
                f"Удалить {n} запись(ей)?\nДействие необратимо."):
            return

        self.df = self.df.drop(indices).reset_index(drop=True)
        if not self._save_current_df():
            return

        self._refresh_all()
        self._maybe_retrain(
            f"Удалено записей: {n}. Осталось: {len(self.df)}.")

    # ---------- Добавление записи ----------
    def _add_record(self):
        """Добавляет новую запись из полей ввода в DataFrame и сохраняет в CSV."""
        try:
            went_h = hhmm_to_hours(self.new_went_var.get())
            woke_h = hhmm_to_hours(self.new_woke_var.get())
            q_str = self.new_quality_var.get().strip()
            if not q_str:
                raise ValueError("Укажите качество сна (0–10).")
            quality = float(q_str)
            if not (0 <= quality <= 10):
                raise ValueError("Качество сна должно быть в диапазоне 0–10.")
        except Exception as e:
            messagebox.showerror("Ошибка ввода", str(e))
            return

        path = self.csv_path
        try:
            if os.path.exists(path):
                df = pd.read_csv(path)
            else:
                df = pd.DataFrame(columns=EMPTY_TABLE_COLUMNS)
        except Exception as e:
            messagebox.showerror("Ошибка чтения", str(e))
            return

        new_row = {
            TARGET_COLUMN:       hours_to_hhmm(went_h),
            TIME_FEATURES[0]:    hours_to_hhmm(woke_h),
            NUMERIC_FEATURES[0]: quality,
        }
        if "number" in df.columns:
            try:
                mx = df["number"].dropna().max()
                new_row["number"] = int(mx) + 1 if pd.notna(mx) else len(df) + 1
            except Exception:
                new_row["number"] = len(df) + 1
        if "duration_h" in df.columns:
            new_row["duration_h"] = round(duration_between(went_h, woke_h), 2)

        try:
            df_new = pd.concat([df, pd.DataFrame([new_row])], ignore_index=True)
            df_new.to_csv(path, index=False)
        except Exception as e:
            messagebox.showerror("Ошибка сохранения", str(e))
            return

        self.df = df_new.dropna(subset=REQUIRED_COLUMNS).reset_index(drop=True)
        self._refresh_all()
        self._maybe_retrain(
            f"Запись добавлена: отход {hours_to_hhmm(went_h)}, "
            f"подъём {hours_to_hhmm(woke_h)}, качество {quality:g}. "
            f"Всего записей: {len(self.df)}."
        )

    # ---------- Прогноз ----------
    def _predict(self):
        """Выполняет прогноз времени отхода ко сну на основе введенных данных."""
        if self.model is None:
            messagebox.showwarning("Нет модели", "Сначала обучите модель.")
            return
        try:
            wake_h = hhmm_to_hours(self.wake_var.get())
            q_str = self.quality_var.get().strip()
            if not q_str:
                raise ValueError("Укажите качество сна (0–10).")
            quality = float(q_str)
            if not (0 <= quality <= 10):
                raise ValueError("Качество сна в диапазоне 0–10.")

            # Подготовка признаков для прогноза (sin/cos для времени подъема)
            wake_angle = 2 * np.pi * wake_h / 24.0
            X_user = np.array([[
                np.sin(wake_angle), np.cos(wake_angle), quality
            ]])
            
            # Получаем предсказание (sin и cos)
            pred = self.model.predict(X_user)[0]
            predicted_bedtime = float(from_sincos(pred[0], pred[1]))
            
            # Вычисляем длительность сна
            dur = duration_between(predicted_bedtime, wake_h)

            result_text = (
                f"Прогноз времени отхода ко сну: "
                f"{hours_to_hhmm(predicted_bedtime)}\n"
                f"При подъёме в {hours_to_hhmm(wake_h)} "
                f"длительность сна составит: "
                f"{hours_to_hm(dur)} ({dur:.2f} ч)"
            )
            self.result_var.set(result_text)

            # Сохраняем результат и ввод в конфиг
            now_str = datetime.now().strftime("%d.%m.%Y %H:%M")
            cfg = load_config()
            cfg.update({
                "font_size":         self.font_size,
                "last_result":       result_text,
                "last_wake":         self.wake_var.get().strip(),
                "last_quality":      self.quality_var.get().strip(),
                "last_result_time":  now_str,
            })
            save_config(cfg)

        except Exception as e:
            messagebox.showerror("Ошибка ввода", str(e))