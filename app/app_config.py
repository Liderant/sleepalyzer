"""
Общие константы, палитра, работа с конфигом и инициализация matplotlib.
Модуль не зависит от UI, поэтому его можно спокойно импортировать в любой миксин.
"""
import os
import json

# ---------- Matplotlib: встраивание в Tkinter ----------
try:
    import matplotlib
    matplotlib.use("TkAgg")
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

# ---------- Предметные константы ----------
TIME_FEATURES    = ["woke_up"]        # Время подъёма (признак)
NUMERIC_FEATURES = ["sleep_quality"]  # Качество сна (признак)
TARGET_COLUMN    = "went_to_bed"      # Время отхода ко сну (целевая переменная)
REQUIRED_COLUMNS = [TARGET_COLUMN] + TIME_FEATURES + NUMERIC_FEATURES

DEFAULT_CSV = "sleep_log.csv"

# Минимум записей для обучения: 5 — столько, чтобы train_test_split(1) дал 4+1
MIN_RECORDS = 5

EMPTY_TABLE_COLUMNS = [
    "number", "went_to_bed", "woke_up", "sleep_quality", "duration_h",
]

CONFIG_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "sleep_app_config.json")
FONT_MIN, FONT_MAX, FONT_DEFAULT = 8, 24, 11

# ---------- Палитра ----------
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


def load_config():
    """Загружает пользовательские настройки (шрифт, последний CSV/прогноз)."""
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_config(cfg):
    """Сохраняет настройки в JSON."""
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception:
        pass