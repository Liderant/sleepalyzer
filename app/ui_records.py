"""
RecordsMixin: операции над записями —
добавление, редактирование, удаление, создание и загрузка CSV.
"""
import os
import pandas as pd
import tkinter as tk
from tkinter import messagebox, filedialog
import customtkinter as ctk

from app.app_config import *
from logic import *


class RecordsMixin:
    """CRUD-операции с таблицей сна."""

    # ---------- Сохранение ----------
    def _save_current_df(self):
        try:
            self.df.to_csv(self.csv_path, index=False)
            return True
        except Exception as e:
            messagebox.showerror("Ошибка сохранения", str(e))
            return False

    # ---------- Создание пустого CSV ----------
    def _create_empty_csv(self):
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

    # ---------- Загрузка файла ----------
    def _choose_file(self):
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

    # ---------- Добавление ----------
    def _add_record(self):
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

    # ---------- Редактирование ----------
    def _edit_selected(self):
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

    # ---------- Удаление ----------
    def _delete_selected(self):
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