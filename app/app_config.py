"""
Общие константы, палитры (из palettes.json), работа с конфигом
и инициализация matplotlib.
"""
import os
import json

# ---------- Палитры ----------
PALETTES_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "palettes.json")

# Минимальный встроенный fallback: если palettes.json потерян/сломан,
# приложение всё равно запустится в тёмной теме, а не упадёт.
_FALLBACK_PALETTES = {
    "dark": {
        "bg":          "#1a1a1a",
        "frame":       "#242424",
        "frame_alt":   "#2b2b2b",
        "frame_hov":   "#3a3a3a",
        "accent":      "#1f538d",
        "accent_hov":  "#2563b0",
        "text":        "#e0e0e0",
        "text_dim":    "#8a8a8a",
        "danger":      "#b03a3a",
        "danger_hov":  "#c94a4a",
        "success":     "#2ea043",
        "success_hov": "#3cb854",
        "status_fg":   "#5aa9ff",
        "mpl": {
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
        },
    },
    "light": {
        "bg":          "#f0f0f0",
        "frame":       "#ffffff",
        "frame_alt":   "#e6e6e6",
        "frame_hov":   "#d0d0d0",
        "accent":      "#1f538d",
        "accent_hov":  "#2563b0",
        "text":        "#1a1a1a",
        "text_dim":    "#5a5a5a",
        "danger":      "#b03a3a",
        "danger_hov":  "#c94a4a",
        "success":     "#1f8f3a",
        "success_hov": "#239954",
        "status_fg":   "#1f538d",
        "mpl": {
            "figure.facecolor": "#ffffff",
            "axes.facecolor":   "#f8f8f8",
            "axes.edgecolor":   "#888888",
            "axes.labelcolor":  "#1a1a1a",
            "xtick.color":      "#1a1a1a",
            "ytick.color":      "#1a1a1a",
            "text.color":       "#1a1a1a",
            "grid.color":       "#cccccc",
            "legend.facecolor": "#ffffff",
            "legend.edgecolor": "#888888",
        },
    },
}


def _load_palettes():
    """
    Читает палитры из palettes.json.
    Если файл отсутствует или содержит некорректный JSON — возвращает
    встроенный fallback, чтобы приложение не падало.
    """
    try:
        with open(PALETTES_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict) or "dark" not in data or "light" not in data:
            raise ValueError("palettes.json должен содержать темы 'dark' и 'light'")
        return data
    except FileNotFoundError:
        print(f"[app_config] palettes.json не найден — использую встроенную палитру")
    except json.JSONDecodeError as e:
        print(f"[app_config] Ошибка JSON в palettes.json: {e} — использую встроенную палитру")
    except Exception as e:
        print(f"[app_config] Не удалось загрузить palettes.json: {e} — использую встроенную палитру")
    return _FALLBACK_PALETTES


PALETTES = _load_palettes()

_CURRENT_THEME = "dark"


def get_color(key):
    """Возвращает цвет из текущей палитры."""
    return PALETTES[_CURRENT_THEME][key]


def set_theme(name):
    """Устанавливает текущую тему и обновляет rcParams matplotlib."""
    global _CURRENT_THEME
    if name not in PALETTES:
        name = "dark"
    _CURRENT_THEME = name
    if HAS_MATPLOTLIB:
        try:
            import matplotlib
            matplotlib.rcParams.update(PALETTES[name]["mpl"])
        except Exception:
            pass


# ---------- Matplotlib: встраивание в Tkinter ----------
try:
    import matplotlib
    matplotlib.use("TkAgg")
    matplotlib.rcParams.update(PALETTES["dark"]["mpl"])
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    HAS_MATPLOTLIB = True
except Exception:
    HAS_MATPLOTLIB = False

# ---------- Предметные константы ----------
TIME_FEATURES    = ["woke_up"]
NUMERIC_FEATURES = ["sleep_quality"]
TARGET_COLUMN    = "went_to_bed"
REQUIRED_COLUMNS = [TARGET_COLUMN] + TIME_FEATURES + NUMERIC_FEATURES

DEFAULT_CSV = "sleep_log.csv"

MIN_RECORDS = 5

EMPTY_TABLE_COLUMNS = [
    "number", "went_to_bed", "woke_up", "sleep_quality", "duration_h",
]

CONFIG_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "sleep_app_config.json")
FONT_MIN, FONT_MAX, FONT_DEFAULT = 8, 24, 11


def load_config():
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_config(cfg):
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception:
        pass