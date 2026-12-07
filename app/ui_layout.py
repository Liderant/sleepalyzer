"""
LayoutMixin: построение UI, шрифты, сохранение состояния,
переключение темы и режим «занято».
"""
import tkinter as tk
from tkinter import ttk
import customtkinter as ctk

from app.app_config import *
from logic import *


class LayoutMixin:
    """Строит все вкладки и управляет общими UI-элементами."""

    def _labeled_frame(self, parent, title):
        outer = ctk.CTkFrame(parent, fg_color=get_color("frame"))
        ctk.CTkLabel(outer, text=title, font=self.font_bold,
                     anchor="w", text_color=get_color("text")).pack(
            fill="x", padx=12, pady=(8, 4))
        inner = ctk.CTkFrame(outer, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=12, pady=(0, 10))
        return outer, inner

    def _remember_csv_path(self, path):
        self.csv_path = path
        self.file_var.set(path)
        cfg = load_config()
        cfg["last_csv_path"] = path
        save_config(cfg)

    # ---------- Верхняя панель и вкладки ----------
    def _build_ui(self):
        # Панель шрифта и темы
        top = ctk.CTkFrame(self.root, fg_color=get_color("frame"))
        top.pack(fill="x", padx=10, pady=(10, 0))

        ctk.CTkLabel(top, text="Размер шрифта:", font=self.font_normal,
                     text_color=get_color("text")).pack(
            side="left", padx=(12, 4), pady=8)

        self.font_size_var = tk.StringVar(value=str(self.font_size))
        self.font_size_cb = ctk.CTkComboBox(
            top,
            values=[str(x) for x in range(FONT_MIN, FONT_MAX + 1)],
            variable=self.font_size_var,
            state="readonly", width=80, font=self.font_normal,
            command=lambda _v=None: self._on_font_size_change())
        self.font_size_cb.pack(side="left", pady=8)

        theme_label = "Тема: тёмная" if self.theme == "dark" else "Тема: светлая"
        self.theme_btn = ctk.CTkButton(
            top, text=theme_label, width=130, font=self.font_normal,
            fg_color=get_color("accent"),
            hover_color=get_color("accent_hov"),
            command=self._toggle_theme)
        self.theme_btn.pack(side="right", padx=12, pady=8)

        # Строка статуса
        status_frame = ctk.CTkFrame(self.root, fg_color="transparent")
        status_frame.pack(fill="x", padx=10, pady=(6, 0))
        self.status_var = tk.StringVar(value="Инициализация...")
        self.status_label = tk.Label(
            status_frame, textvariable=self.status_var,
            bg=get_color("bg"), fg=get_color("status_fg"),
            justify="left", anchor="w", font=self.font_normal)
        self.status_label.pack(fill="x")

        # Панель выбора файла данных
        file_frame = ctk.CTkFrame(self.root, fg_color=get_color("frame"))
        file_frame.pack(fill="x", padx=10, pady=(6, 8))
        ctk.CTkLabel(file_frame, text="Данные", font=self.font_bold,
                     anchor="w", text_color=get_color("text")).pack(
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
            fg_color=get_color("accent"),
            hover_color=get_color("accent_hov"),
            command=self._create_empty_csv)
        self.create_btn.pack(side="left", padx=(6, 0))

        self.load_btn = ctk.CTkButton(
            top_row, text="Загрузить CSV…", width=130,
            font=self.font_normal,
            fg_color=get_color("accent"),
            hover_color=get_color("accent_hov"),
            command=self._choose_file)
        self.load_btn.pack(side="left", padx=(6, 0))

        self.retrain_btn = ctk.CTkButton(
            top_row, text="Обучить заново", width=130,
            font=self.font_normal,
            fg_color=get_color("accent"),
            hover_color=get_color("accent_hov"),
            command=self._train_async)
        self.retrain_btn.pack(side="left", padx=(6, 0))

        self.file_hint_label = tk.Label(
            file_frame,
            text=(f"Обязательные столбцы: {', '.join(REQUIRED_COLUMNS)}  "
                  f"(время в ЧЧ:ММ, качество 0–10, минимум {MIN_RECORDS} записей)"),
            bg=get_color("frame"), fg=get_color("text_dim"),
            justify="left", anchor="w", font=self.font_normal)
        self.file_hint_label.pack(fill="x", padx=12, pady=(0, 8))

        # Вкладки
        self.tabview = ctk.CTkTabview(
            self.root, fg_color=get_color("frame"),
            segmented_button_selected_color=get_color("accent"),
            segmented_button_selected_hover_color=get_color("accent_hov"),
            command=self._on_tab_change)
        self.tabview.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        self._build_main_tab(self.tabview.add("Прогноз"))
        self._build_journal_tab(self.tabview.add("Журнал"))
        self._build_stats_tab(self.tabview.add("Статистика"))
        self._build_charts_tab(self.tabview.add("Графики"))

    # ---------- Вкладка «Прогноз» ----------
    def _build_main_tab(self, parent):
        parent.configure(fg_color="transparent")
        parent.columnconfigure(0, weight=1, uniform="col")
        parent.columnconfigure(1, weight=1, uniform="col")

        add_frame, add_inner = self._labeled_frame(parent, "Добавить запись о сне")
        add_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 6))

        col1 = ctk.CTkFrame(add_inner, fg_color="transparent")
        col1.pack(fill="x")
        col1.columnconfigure(1, weight=1)

        ctk.CTkLabel(col1, text="Отход (ЧЧ:ММ):", font=self.font_normal,
                     anchor="w", text_color=get_color("text")).grid(
            row=0, column=0, sticky="w", pady=3)
        self.new_went_var = tk.StringVar(value="23:00")
        ctk.CTkEntry(col1, textvariable=self.new_went_var, width=100,
                     font=self.font_normal).grid(
            row=0, column=1, sticky="ew", padx=(6, 0))

        ctk.CTkLabel(col1, text="Подъём (ЧЧ:ММ):", font=self.font_normal,
                     anchor="w", text_color=get_color("text")).grid(
            row=1, column=0, sticky="w", pady=3)
        self.new_woke_var = tk.StringVar(value="07:00")
        ctk.CTkEntry(col1, textvariable=self.new_woke_var, width=100,
                     font=self.font_normal).grid(
            row=1, column=1, sticky="ew", padx=(6, 0))

        ctk.CTkLabel(col1, text="Качество (0–10):", font=self.font_normal,
                     anchor="w", text_color=get_color("text")).grid(
            row=2, column=0, sticky="w", pady=3)
        self.new_quality_var = tk.StringVar(value="")
        ctk.CTkEntry(col1, textvariable=self.new_quality_var, width=100,
                     font=self.font_normal).grid(
            row=2, column=1, sticky="ew", padx=(6, 0))

        self.retrain_after_add_var = tk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            add_inner, text="Переобучить после добавления/правки",
            variable=self.retrain_after_add_var,
            font=self.font_normal, text_color=get_color("text")).pack(
            anchor="w", pady=(10, 0))

        self.add_btn = ctk.CTkButton(
            add_inner, text="Добавить запись", font=self.font_normal,
            fg_color=get_color("accent"),
            hover_color=get_color("accent_hov"),
            command=self._add_record)
        self.add_btn.pack(fill="x", pady=(8, 0))

        predict_frame, predict_inner = self._labeled_frame(parent, "Прогноз")
        predict_frame.grid(row=0, column=1, sticky="nsew", padx=(6, 0))

        col2 = ctk.CTkFrame(predict_inner, fg_color="transparent")
        col2.pack(fill="x")
        col2.columnconfigure(1, weight=1)

        ctk.CTkLabel(col2, text="Проснуться (ЧЧ:ММ):",
                     font=self.font_normal, anchor="w",
                     text_color=get_color("text")).grid(
            row=0, column=0, sticky="w", pady=3)
        self.wake_var = tk.StringVar(value="07:00")
        ctk.CTkEntry(col2, textvariable=self.wake_var, width=100,
                     font=self.font_normal).grid(
            row=0, column=1, sticky="ew", padx=(6, 0))

        ctk.CTkLabel(col2, text="Качество (0–10):",
                     font=self.font_normal, anchor="w",
                     text_color=get_color("text")).grid(
            row=1, column=0, sticky="w", pady=3)
        self.quality_var = tk.StringVar(value="")
        ctk.CTkEntry(col2, textvariable=self.quality_var, width=100,
                     font=self.font_normal).grid(
            row=1, column=1, sticky="ew", padx=(6, 0))

        self.predict_btn = ctk.CTkButton(
            predict_inner, text="Рекомендовать", font=self.font_normal,
            state="disabled",
            fg_color=get_color("success"),
            hover_color=get_color("success_hov"),
            command=self._predict)
        self.predict_btn.pack(fill="x", pady=(8, 0))

        result_frame, result_inner = self._labeled_frame(
            parent, "Результат (24-часовой формат)")
        result_frame.grid(row=1, column=0, columnspan=2, sticky="ew",
                          pady=(8, 0))
        self.result_var = tk.StringVar(value="—")
        self.result_label = ctk.CTkLabel(
            result_inner, textvariable=self.result_var,
            justify="left", anchor="w", font=self.font_normal,
            text_color=get_color("text"))
        self.result_label.pack(fill="x")

    # ---------- Вкладка «Журнал» ----------
    def _build_journal_tab(self, parent):
        parent.configure(fg_color="transparent")
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(1, weight=1)

        filter_frame = ctk.CTkFrame(parent, fg_color=get_color("frame_alt"))
        filter_frame.grid(row=0, column=0, sticky="ew", pady=(0, 6))

        ctk.CTkLabel(filter_frame, text="Качество:", font=self.font_normal,
                     text_color=get_color("text")).pack(
            side="left", padx=(10, 4), pady=8)
        self.filter_qmin_var = tk.StringVar(value="")
        ctk.CTkEntry(filter_frame, textvariable=self.filter_qmin_var,
                     width=50, font=self.font_normal).pack(side="left")
        ctk.CTkLabel(filter_frame, text="—", font=self.font_normal,
                     text_color=get_color("text")).pack(side="left", padx=2)
        self.filter_qmax_var = tk.StringVar(value="")
        ctk.CTkEntry(filter_frame, textvariable=self.filter_qmax_var,
                     width=50, font=self.font_normal).pack(side="left")

        ctk.CTkLabel(filter_frame, text="   Длит., ч:", font=self.font_normal,
                     text_color=get_color("text")).pack(side="left", padx=(10, 4))
        self.filter_dmin_var = tk.StringVar(value="")
        ctk.CTkEntry(filter_frame, textvariable=self.filter_dmin_var,
                     width=50, font=self.font_normal).pack(side="left")
        ctk.CTkLabel(filter_frame, text="—", font=self.font_normal,
                     text_color=get_color("text")).pack(side="left", padx=2)
        self.filter_dmax_var = tk.StringVar(value="")
        ctk.CTkEntry(filter_frame, textvariable=self.filter_dmax_var,
                     width=50, font=self.font_normal).pack(side="left")

        ctk.CTkButton(filter_frame, text="Применить", width=90,
                      font=self.font_normal,
                      fg_color=get_color("accent"),
                      hover_color=get_color("accent_hov"),
                      command=self._refresh_journal).pack(
            side="left", padx=(10, 0))
        ctk.CTkButton(filter_frame, text="Сброс", width=80,
                      font=self.font_normal,
                      fg_color=get_color("frame"),
                      hover_color=get_color("frame_hov"),
                      command=self._reset_filters).pack(
            side="left", padx=(6, 10))

        tree_container = ctk.CTkFrame(parent, fg_color=get_color("frame_alt"))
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
        self.tree.grid(row=0, column=0, sticky="nsew", padx=(6, 0), pady=6)
        vsb.grid(row=0, column=1, sticky="ns", padx=(0, 6), pady=6)

        btns_frame = ctk.CTkFrame(parent, fg_color="transparent")
        btns_frame.grid(row=2, column=0, sticky="ew", pady=(6, 0))

        self.edit_btn = ctk.CTkButton(
            btns_frame, text="Редактировать", width=140,
            font=self.font_normal,
            fg_color=get_color("accent"),
            hover_color=get_color("accent_hov"),
            command=self._edit_selected)
        self.edit_btn.pack(side="left")

        self.delete_btn = ctk.CTkButton(
            btns_frame, text="Удалить", width=100,
            font=self.font_normal,
            fg_color=get_color("danger"),
            hover_color=get_color("danger_hov"),
            command=self._delete_selected)
        self.delete_btn.pack(side="left", padx=(6, 0))

        ctk.CTkLabel(
            btns_frame, text="(двойной клик по строке — редактировать)",
            font=self.font_normal, text_color=get_color("text_dim")).pack(
            side="left", padx=(12, 0))

        self.tree.bind("<Double-1>", lambda e: self._edit_selected())

    # ---------- Вкладка «Статистика» ----------
    def _build_stats_tab(self, parent):
        parent.configure(fg_color="transparent")
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(0, weight=1)

        self.stats_text = ctk.CTkTextbox(
            parent, wrap="word", font=self.font_mono,
            fg_color=get_color("frame_alt"),
            text_color=get_color("text"), border_width=0)
        self.stats_text.grid(row=0, column=0, sticky="nsew")
        self.stats_text.configure(state="disabled")
        self._set_stats_text("Нет данных — загрузите CSV или создайте пустую таблицу.")

    # ---------- Вкладка «Графики» ----------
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

        sel_frame = ctk.CTkFrame(parent, fg_color="transparent")
        sel_frame.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        ctk.CTkLabel(sel_frame, text="Тип графика:",
                     font=self.font_normal,
                     text_color=get_color("text")).pack(side="left")

        self.chart_type_var = tk.StringVar(value="Время отхода")
        ctk.CTkComboBox(
            sel_frame, variable=self.chart_type_var, state="readonly",
            values=["Время отхода", "Длительность", "Качество",
                    "Факт vs прогноз"],
            width=200, font=self.font_normal,
            command=lambda _v=None: self._draw_chart()).pack(
            side="left", padx=(6, 0))

        canvas_frame = ctk.CTkFrame(parent, fg_color=get_color("frame_alt"))
        canvas_frame.grid(row=1, column=0, sticky="nsew")
        canvas_frame.columnconfigure(0, weight=1)
        canvas_frame.rowconfigure(0, weight=1)

        self.fig = Figure(figsize=(7, 4.5), dpi=100,
                          facecolor=get_color("bg"))
        self.canvas = FigureCanvasTkAgg(self.fig, master=canvas_frame)
        self.canvas.get_tk_widget().configure(
            bg=get_color("bg"), highlightthickness=0)
        self.canvas.get_tk_widget().grid(
            row=0, column=0, sticky="nsew", padx=6, pady=6)
        self._draw_chart()

    # ---------- Тема ----------
    def _toggle_theme(self):
        if self.training:
            return
        new = "light" if self.theme == "dark" else "dark"
        self.theme = new
        cfg = load_config()
        cfg["theme"] = new
        save_config(cfg)

        saved = self._capture_state()

        set_theme(new)
        ctk.set_appearance_mode(new)
        self.root.configure(fg_color=get_color("bg"))

        for w in self.root.winfo_children():
            w.destroy()

        self._build_ui()
        self._restore_state_from(saved)
        self._apply_font_size(self.font_size)
        self._refresh_all()

        self.status_var.set(
            "Тема: светлая" if new == "light" else "Тема: тёмная")

    def _capture_state(self):
        def _get(var_attr, default=""):
            v = getattr(self, var_attr, None)
            try:
                return v.get() if v is not None else default
            except Exception:
                return default

        return {
            "df":           self.df,
            "model":        self.model,
            "test_mae":     self.test_mae,
            "sort_col":     self.sort_col,
            "sort_asc":     self.sort_asc,
            "tab":          _get("tabview", None) and self.tabview.get() or "Прогноз",
            "result":       _get("result_var", "—"),
            "wake":         _get("wake_var", "07:00"),
            "quality":      _get("quality_var"),
            "new_went":     _get("new_went_var", "23:00"),
            "new_woke":     _get("new_woke_var", "07:00"),
            "new_quality":  _get("new_quality_var"),
            "filter_qmin":  _get("filter_qmin_var"),
            "filter_qmax":  _get("filter_qmax_var"),
            "filter_dmin":  _get("filter_dmin_var"),
            "filter_dmax":  _get("filter_dmax_var"),
            "retrain":      (self.retrain_after_add_var.get()
                             if hasattr(self, "retrain_after_add_var") else True),
            "chart_type":   _get("chart_type_var", "Время отхода"),
        }

    def _restore_state_from(self, s):
        self.df = s.get("df")
        self.model = s.get("model")
        self.test_mae = s.get("test_mae")
        self.sort_col = s.get("sort_col")
        self.sort_asc = s.get("sort_asc", True)

        self.result_var.set(s.get("result", "—"))
        self.wake_var.set(s.get("wake", "07:00"))
        self.quality_var.set(s.get("quality", ""))
        self.new_went_var.set(s.get("new_went", "23:00"))
        self.new_woke_var.set(s.get("new_woke", "07:00"))
        self.new_quality_var.set(s.get("new_quality", ""))
        self.filter_qmin_var.set(s.get("filter_qmin", ""))
        self.filter_qmax_var.set(s.get("filter_qmax", ""))
        self.filter_dmin_var.set(s.get("filter_dmin", ""))
        self.filter_dmax_var.set(s.get("filter_dmax", ""))
        self.retrain_after_add_var.set(s.get("retrain", True))

        try:
            self.tabview.set(s.get("tab", "Прогноз"))
        except Exception:
            pass
        try:
            self.chart_type_var.set(s.get("chart_type", "Время отхода"))
        except Exception:
            pass

        if self.model is not None:
            self.predict_btn.configure(state="normal")
        else:
            self.predict_btn.configure(state="disabled")

    # ---------- Состояние ----------
    def _restore_state(self, cfg):
        last_csv = cfg.get("last_csv_path", "")
        if last_csv:
            self.csv_path = last_csv
            self.file_var.set(last_csv)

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
        cfg = load_config()
        cfg["font_size"] = self.font_size
        cfg["last_csv_path"] = self.csv_path
        cfg["theme"] = self.theme
        save_config(cfg)
        self.root.destroy()

    def _on_tab_change(self):
        try:
            if self.tabview.get() == "Графики":
                self._draw_chart()
        except Exception:
            pass

    # ---------- Шрифты ----------
    def _on_font_size_change(self):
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
        self.root.update_idletasks()
        req_w = self.root.winfo_reqwidth()
        req_h = self.root.winfo_reqheight()
        cur_w = self.root.winfo_width() or req_w
        cur_h = self.root.winfo_height() or req_h
        self.root.geometry(f"{max(req_w, cur_w)}x{max(req_h, cur_h)}")

    def _update_wraplengths(self, width=None):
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
        if event.widget is not self.root or event.width == self._last_width:
            return
        self._last_width = event.width
        self._update_wraplengths(width=event.width)

    # ---------- Блокировка интерфейса на время обучения ----------
    def _set_busy(self, busy: bool):
        self.training = busy
        state = "disabled" if busy else "normal"
        self.load_btn.configure(state=state)
        self.retrain_btn.configure(state=state)
        self.create_btn.configure(state=state)
        self.add_btn.configure(state=state)
        if hasattr(self, "edit_btn"):   self.edit_btn.configure(state=state)
        if hasattr(self, "delete_btn"): self.delete_btn.configure(state=state)
        if hasattr(self, "theme_btn"):  self.theme_btn.configure(state=state)
        if busy or self.model is None:
            self.predict_btn.configure(state="disabled")
        else:
            self.predict_btn.configure(state="normal")