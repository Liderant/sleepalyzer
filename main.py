from logic import *
from model import *
from app.ui import *
from app.app_config import load_config

if __name__ == "__main__":
    cfg = load_config()
    ctk.set_appearance_mode(cfg.get("theme", "dark"))
    ctk.set_default_color_theme("dark-blue")

    root = ctk.CTk()
    SleepApp(root)
    root.mainloop()