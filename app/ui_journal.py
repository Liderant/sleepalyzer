"""
JournalMixin: вкладки «Журнал» и «Статистика» —
фильтрация, сортировка, обновление таблицы и подсчёт метрик.
"""
import numpy as np
import pandas as pd
from tkinter import ttk

from app.app_config import *
from logic import *


class JournalMixin:
    """Таблица записей, фильтры и описательная статистика."""

    def _setup_tree_style(self):
        """Стиль Treeview под текущий размер шрифта и тёмную тему."""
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

    # ---------- Текстовое поле статистики ----------
    def _set_stats_text(self, text):
        if not hasattr(self, "stats_text"):
            return
        self.stats_text.configure(state="normal")
        self.stats_text.delete("1.0", "end")
        self.stats_text.insert("1.0", text)
        self.stats_text.configure(state="disabled")

    # ---------- Фильтры ----------
    def _apply_filters(self, df):
        if df is None or len(df) == 0:
            return df
        mask = pd.Series(True, index=df.index)

        qmin = self._safe_float(self.filter_qmin_var.get())
        qmax = self._safe_float(self.filter_qmax_var.get())
        if qmin is not None:
            mask &= df[NUMERIC_FEATURES[0]] >= qmin
        if qmax is not None:
            mask &= df[NUMERIC_FEATURES[0]] <= qmax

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
        try:
            s = str(s).strip()
            return float(s) if s else None
        except Exception:
            return None

    # ---------- Сортировка ----------
    def _sort_by(self, col):
        if self.sort_col == col:
            self.sort_asc = not self.sort_asc
        else:
            self.sort_col = col
            self.sort_asc = True
        self._refresh_journal()

    def _reset_filters(self):
        for v in (self.filter_qmin_var, self.filter_qmax_var,
                  self.filter_dmin_var, self.filter_dmax_var):
            v.set("")
        self.sort_col = None
        self.sort_asc = True
        self._refresh_journal()

    def _update_headings(self):
        base = {"number": "№", "went": "Отход", "woke": "Подъём",
                "duration": "Длит., ч", "quality": "Качество"}
        for col, title in base.items():
            if self.sort_col == col:
                arrow = " ▲" if self.sort_asc else " ▼"
                self.tree.heading(col, text=title + arrow)
            else:
                self.tree.heading(col, text=title)

    # ---------- Заполнение таблицы ----------
    def _refresh_journal(self):
        if not hasattr(self, "tree"):
            return
        for item in self.tree.get_children():
            self.tree.delete(item)
        if self.df is None or len(self.df) == 0:
            self._update_headings()
            return

        df_view = self._apply_filters(self.df)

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

    # ---------- Статистика ----------
    def _refresh_stats(self):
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
            """Циклическое среднее: 23:00 и 01:00 → 00:00, а не 12:00."""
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
                bar = "█" * max(1, int(round(counts[k] / max_c * 25)))
                lines.append(f"  {k:2d}: {bar} {counts[k]}")

        self._set_stats_text("\n".join(lines))

    def _refresh_all(self):
        """Перерисовать журнал, статистику и текущий график."""
        self._refresh_journal()
        self._refresh_stats()
        self._draw_chart()