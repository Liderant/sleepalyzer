from logic import *
from model import *
from app.ui import *

# ---------- Запуск приложения ----------
if __name__ == "__main__":
    # Устанавливаем темную тему оформления для CustomTkinter
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("dark-blue")
    
    # Создаем главное окно приложения
    root = ctk.CTk()
    
    # Инициализируем класс приложения (вся логика UI и ML находится в SleepApp)
    SleepApp(root)
    
    # Запускаем бесконечный цикл обработки событий интерфейса
    root.mainloop()