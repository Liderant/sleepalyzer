"""
ChartsMixin: отрисовка всех четырёх типов графиков
на matplotlib-канве, встроенной в Tkinter.
"""
import numpy as np

from app.app_config import *
from logic import *


class ChartsMixin:
    """Методы для вкладки «Графики»."""

    def _draw_chart(self):
        """Рисует выбранный тип графика в self.fig / self.canvas."""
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
                y = shift_for_plot(went_h)   # непрерывность через полночь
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
                ax.axhline(8, color="orange", linestyle="--", label="8 ч")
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
                    went_h = df[TARGET_COLUMN].apply(parse_time_to_hours).values
                    woke_h = df[TIME_FEATURES[0]].apply(parse_time_to_hours).values
                    quality = df[NUMERIC_FEATURES[0]].astype(float).values

                    woke_angle = to_angle(woke_h)
                    X = np.column_stack([np.sin(woke_angle),
                                         np.cos(woke_angle), quality])
                    pred = self.model.predict(X)
                    went_h_pred = from_sincos(pred[:, 0], pred[:, 1])

                    xs = shift_for_plot(went_h)
                    ys = shift_for_plot(went_h_pred)
                    all_vals = np.concatenate([xs, ys])
                    lo = max(int(np.floor(all_vals.min())) - 1, 12)
                    hi = int(np.ceil(all_vals.max())) + 1

                    ax.scatter(xs, ys, alpha=0.7, color="#4a9eff",
                               edgecolors="white", s=50)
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
        """Подписи оси Y в формате часов (00..23)."""
        lo = max(int(np.floor(np.min(hours_plot))) - 1, 12)
        hi = int(np.ceil(np.max(hours_plot))) + 1
        ax.set_yticks(range(lo, hi + 1))
        ax.set_yticklabels([f"{(t % 24):02d}" for t in range(lo, hi + 1)])