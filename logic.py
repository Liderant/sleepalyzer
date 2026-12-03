import pandas as pd
import numpy as np

def parse_time_to_hours(val):
    """
    Преобразует время в часы (float от 0.0 до 24.0).
    Поддерживает форматы: "ЧЧ:ММ", datetime.time, int/float.
    """
    if pd.isna(val):
        raise ValueError("Пустое значение во временном столбце")
    # Если это уже число (например, 23.5), просто берем остаток от деления на 24
    if isinstance(val, (int, float, np.integer, np.floating)):
        return float(val) % 24.0
    # Если передан объект datetime.time
    if hasattr(val, "hour") and hasattr(val, "minute"):
        return (val.hour + val.minute / 60.0) % 24.0
    # Если строка вида "ЧЧ:ММ"
    s = str(val).strip()
    if ":" in s:
        hh, mm = s.split(":", 1)
        return (int(hh) + int(mm) / 60.0) % 24.0
    return float(s) % 24.0

def to_angle(hours):
    """
    Переводит время в радианы для циклических признаков.
    24 часа = 2 * pi. Это нужно, чтобы модель понимала,
    что 23:59 и 00:01 находятся близко друг к другу.
    """
    return 2 * np.pi * np.asarray(hours, dtype=float) / 24.0

def from_sincos(s, c):
    """
    Обратное преобразование из sin/cos в часы.
    Использует atan2 для правильного определения четверти окружности.
    """
    angle = np.arctan2(s, c)
    return (angle * 24.0 / (2 * np.pi)) % 24.0

def circular_abs_error(pred_h, true_h):
    """
    Вычисляет абсолютную ошибку с учетом цикличности времени.
    Например, ошибка между 23:50 и 00:10 должна быть 20 минут (0.33 часа),
    а не 23 часа 40 минут.
    """
    d = np.abs(pred_h - true_h)
    return np.minimum(d, 24.0 - d)

def hours_to_hhmm(h):
    """
    Форматирует дробные часы в строку "ЧЧ:ММ" (24-часовой формат).
    Округляет до ближайшей минуты.
    """
    h = float(h) % 24.0
    total_minutes = int(round(h * 60)) % (24 * 60)
    hh, mm = divmod(total_minutes, 60)
    return f"{hh:02d}:{mm:02d}"

def hours_to_hm(h):
    """
    Форматирует дробные часы в строку "ЧЧ:ММ" для отображения длительности.
    В отличие от hours_to_hhmm, не зацикливается на 24 часах,
    а ограничивает диапазон от 0 до 24:00.
    """
    total_minutes = int(round(float(h) * 60))
    total_minutes = max(0, min(total_minutes, 24 * 60))
    hh, mm = divmod(total_minutes, 60)
    return f"{hh:02d}:{mm:02d}"

def hhmm_to_hours(s: str) -> float:
    """
    Парсит строку "ЧЧ:ММ" с валидацией в дробные часы.
    Выбрасывает ValueError при некорректном вводе.
    """
    s = s.strip()
    if ":" not in s:
        raise ValueError(
            "Время вводите в 24-часовом формате ЧЧ:ММ (например, 07:30)")
    hh, mm = s.split(":", 1)
    hh, mm = int(hh), int(mm)
    if not (0 <= hh < 24 and 0 <= mm < 60):
        raise ValueError("24-часовой формат: часы 0–23, минуты 0–59")
    return hh + mm / 60.0

def duration_between(bed_h, wake_h):
    """
    Вычисляет длительность сна в часах.
    Использует остаток от деления на 24, чтобы корректно обрабатывать
    переход через полночь (например, отход в 23:00, подъем в 07:00).
    """
    return (wake_h - bed_h) % 24.0

def shift_for_plot(hours):
    """
    Сдвигает часы после полуночи (0-11) на +24 для построения графиков.
    Это нужно, чтобы на графике линия времени отхода ко сну (например, 23:00 -> 01:00)
    шла непрерывно вверх, а не падала вниз к нулю.
    """
    hours = np.asarray(hours, dtype=float)
    return np.where(hours < 12, hours + 24, hours)