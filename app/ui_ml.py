"""
MLMixin: обучение модели (в фоновом потоке) и прогноз
времени отхода ко сну по введённым данным.
"""
import threading
from datetime import datetime
from tkinter import messagebox

import numpy as np
import pandas as pd

from sklearn.model_selection import train_test_split
from sklearn.multioutput import MultiOutputRegressor

from app.app_config import *
from logic import *
from model import *


class MLMixin:
    """Тренировка `MultiOutputRegressor(HistGradientBoosting)` и прогноз."""

    # ---------- Запуск обучения ----------
    def _train_async(self, path=None):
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

        # Быстрый предпросмотр — чтобы вкладки не были пустыми
        try:
            df_preview = pd.read_csv(path).dropna(
                subset=REQUIRED_COLUMNS).reset_index(drop=True)
            self.df = df_preview
            self._refresh_all()
        except Exception:
            pass

        threading.Thread(target=self._train, args=(path,), daemon=True).start()

    # ---------- Обучение (в фоне) ----------
    def _train(self, path):
        try:
            df = pd.read_csv(path)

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

            df["_went_h"] = df[TARGET_COLUMN].apply(parse_time_to_hours)
            df["_woke_h"] = df[TIME_FEATURES[0]].apply(parse_time_to_hours)

            # Признаки: sin/cos подъёма + качество
            woke_angle = to_angle(df["_woke_h"].values)
            quality = df[NUMERIC_FEATURES].to_numpy(dtype=float).reshape(-1, 1)
            X = np.hstack([
                np.sin(woke_angle).reshape(-1, 1),
                np.cos(woke_angle).reshape(-1, 1),
                quality,
            ])

            # Цель: sin/cos отхода (модель предсказывает два числа)
            went_angle = to_angle(df["_went_h"].values)
            Y = np.stack([np.sin(went_angle), np.cos(went_angle)], axis=1)

            test_size = max(1, int(round(0.2 * n)))
            X_tr, X_te, Y_tr, Y_te = train_test_split(
                X, Y, test_size=test_size, random_state=42)

            base = build_estimator(n)
            model = MultiOutputRegressor(base)
            model.fit(X_tr, Y_tr)

            # Оценка: циклический MAE в часах
            pred = model.predict(X_te)
            y_pred_h = from_sincos(pred[:, 0], pred[:, 1])
            y_true_h = from_sincos(Y_te[:, 0], Y_te[:, 1])
            mae = float(circular_abs_error(y_pred_h, y_true_h).mean())

            self.root.after(
                0, lambda: self._on_trained(path, df, model, mae, dropped))

        except Exception as e:
            err = str(e)
            self.root.after(0, lambda: self._on_train_error(err))

    # ---------- Колбэки ----------
    def _on_trained(self, path, df, model, mae, dropped):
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

        # Медиана качества — чтобы поля прогноза/добавления не пустовали
        med_q = float(df[NUMERIC_FEATURES[0]].median())
        if not self.quality_var.get().strip():
            self.quality_var.set(f"{med_q:g}")
        if not self.new_quality_var.get().strip():
            self.new_quality_var.set(f"{med_q:g}")

        self._refresh_all()

    def _on_train_error(self, err):
        had_model = self.model is not None
        self._set_busy(False)
        self.status_var.set(
            "Ошибка загрузки — оставлена прежняя модель."
            if had_model else
            f"Модель не обучена: {err}"
        )
        self._refresh_all()
        # «Слишком мало строк» — ожидаемо при первом запуске, без всплывашки
        if "Слишком мало строк" not in err:
            messagebox.showerror("Ошибка обучения", err)

    # ---------- Переобучение после CRUD ----------
    def _maybe_retrain(self, base_msg):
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

    # ---------- Прогноз ----------
    def _predict(self):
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

            wake_angle = 2 * np.pi * wake_h / 24.0
            X_user = np.array([[
                np.sin(wake_angle), np.cos(wake_angle), quality
            ]])
            pred = self.model.predict(X_user)[0]
            predicted_bedtime = float(from_sincos(pred[0], pred[1]))
            dur = duration_between(predicted_bedtime, wake_h)

            result_text = (
                f"Прогноз времени отхода ко сну: "
                f"{hours_to_hhmm(predicted_bedtime)}\n"
                f"При подъёме в {hours_to_hhmm(wake_h)} "
                f"длительность сна составит: "
                f"{hours_to_hm(dur)} ({dur:.2f} ч)"
            )
            self.result_var.set(result_text)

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