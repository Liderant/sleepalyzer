"""
Сборка всех миксинов в единый класс приложения.
"""
import customtkinter as ctk

from app.app_config import *
from logic import *
from model import *

from app.ui_layout import LayoutMixin
from app.ui_charts import ChartsMixin
from app.ui_journal import JournalMixin
from app.ui_records import RecordsMixin
from app.ui_ml import MLMixin


class SleepApp(LayoutMixin, ChartsMixin, JournalMixin, RecordsMixin, MLMixin):
    """Приложение «Сонализатор»: предсказание времени отхода ко сну."""

    def __init__(self, root):
        self.root = root
        self.root.title("Прогноз времени отхода ко сну")
        self.root.geometry("960x960")

        cfg = load_config()
        self.font_size = int(cfg.get("font_size", FONT_DEFAULT))
        self.theme = cfg.get("theme", "dark")

        ctk.set_appearance_mode(self.theme)
        ctk.set_default_color_theme("dark-blue")
        set_theme(self.theme)
        self.root.configure(fg_color=get_color("bg"))

        self._last_width = 0

        # Состояние
        self.csv_path = cfg.get("last_csv_path", DEFAULT_CSV)
        self.df = None
        self.model = None
        self.test_mae = None
        self.training = False
        self.sort_col = None
        self.sort_asc = True

        # Шрифты
        self.font_normal = ctk.CTkFont(size=self.font_size)
        self.font_bold   = ctk.CTkFont(size=self.font_size, weight="bold")
        self.font_title  = ctk.CTkFont(size=self.font_size + 2, weight="bold")
        self.font_mono   = ctk.CTkFont(size=self.font_size, family="Courier New")

        # Построение UI и восстановление состояния
        self._build_ui()
        self._restore_state(cfg)
        self._apply_font_size(self.font_size)

        # Обработчики окна
        self.root.bind("<Configure>", self._on_root_configure)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        # Автообучение на последнем загруженном CSV (если он есть)
        self.root.after(100, self._train_async)