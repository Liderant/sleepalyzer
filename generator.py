import os
import pandas as pd
import numpy as np
from datetime import datetime

# ---------------------------------------------------------------
# 1. Ввод количества строк
# ---------------------------------------------------------------
def ask_rows() -> int:
    while True:
        raw = input("Сколько строк сгенерировать? ").strip()
        if not raw.isdigit() or int(raw) <= 0:
            print("  ⚠ Введите положительное целое число, например 50.")
            continue
        return int(raw)

N = ask_rows()
np.random.seed(42)

DAY = 24 * 60

# ---------------------------------------------------------------
# 2. Отбой: 20:00 – 03:00
# ---------------------------------------------------------------
BED_START  = 20 * 60
BED_WINDOW = 7 * 60
bed_offsets     = np.random.randint(0, BED_WINDOW, size=N)
went_to_bed_min = (BED_START + bed_offsets) % DAY

# ---------------------------------------------------------------
# 3. Подъём: 05:00 – 09:00
# ---------------------------------------------------------------
woke_up_min = np.random.randint(5 * 60, 9 * 60 + 1, size=N)

# ---------------------------------------------------------------
# 4. Длительность (только для расчёта качества)
# ---------------------------------------------------------------
duration_hours = ((woke_up_min - went_to_bed_min) % DAY) / 60.0

# ---------------------------------------------------------------
# 5. Реалистичная модель качества
# ---------------------------------------------------------------
# 5.1 Базовая кривая «длительность → средний балл»
KNOTS_H = [0,   2,   3,   4,   5,   6,   7,   8,   9,   10,  11,  12,  14]
KNOTS_Q = [1.0, 1.2, 2.0, 3.2, 4.5, 5.8, 7.0, 8.0, 8.2, 7.5, 6.3, 4.8, 2.5]

# 5.2 Личный хронотип (один на весь лог — «этот пользователь»)
personal_offset = np.random.normal(0, 0.4)

def realistic_quality(h, bed_min, wake_min) -> int:
    # База от длительности
    base = float(np.interp(h, KNOTS_H, KNOTS_Q))

    # Штраф за поздний отбой (после 23:00, линейно до −1.5 к 03:00)
    bed_offset_h = ((bed_min - BED_START) % DAY) / 60.0   # 0..7
    circadian_pen = max(0.0, (bed_offset_h - 3.0) * 0.375)

    # Штраф за ранний подъём (до 06:30, до −0.45 к 05:00)
    wake_h    = wake_min / 60.0
    early_pen = max(0.0, (6.5 - wake_h) * 0.3)

    # Ночь-к-ночи шум
    noise = np.random.normal(0, 1.05)

    # Редкие «плохие ночи» (~8%) — стресс, шум, бессонница
    if np.random.random() < 0.08:
        noise -= np.random.uniform(1.5, 3.0)
    # Редкие «идеальные ночи» (~5%)
    elif np.random.random() < 0.05:
        noise += np.random.uniform(0.5, 1.0)

    score = base + personal_offset - circadian_pen - early_pen + noise
    return int(np.clip(round(score), 1, 10))

sleep_quality = [
    realistic_quality(h, bed, wake)
    for h, bed, wake in zip(duration_hours, went_to_bed_min, woke_up_min)
]

# ---------------------------------------------------------------
# 6. DataFrame (без duration_h)
# ---------------------------------------------------------------
def fmt(arr):
    return pd.Series([f"{m // 60 % 24:02d}:{m % 60:02d}" for m in arr])

df = pd.DataFrame({
    "number":        np.arange(1, N + 1),
    "went_to_bed":   fmt(went_to_bed_min),
    "woke_up":       fmt(woke_up_min),
    "sleep_quality": sleep_quality,
})

print("\nПервые строки таблицы:")
print(df.head(10).to_string(index=False))
print(f"\nВсего строк: {len(df)}")
print(f"Среднее качество сна: {df['sleep_quality'].mean():.2f}")
print(f"Мин / макс:           {df['sleep_quality'].min()} / {df['sleep_quality'].max()}")
print("\nРаспределение оценок:")
for score, cnt in df["sleep_quality"].value_counts().sort_index().items():
    bar = "█" * max(1, int(cnt / max(1, len(df)) * 50))
    print(f"  {score:2d} | {cnt:3d}  {bar}")

# ---------------------------------------------------------------
# 7. Безопасное сохранение (устойчиво к PermissionError)
# ---------------------------------------------------------------
base_dir = os.path.dirname(os.path.abspath(__file__))

def safe_save(d, base_name, writer_fn) -> str:
    primary = os.path.join(base_dir, base_name)
    try:
        writer_fn(d, primary)
        return primary
    except PermissionError:
        stem, ext = os.path.splitext(base_name)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        fallback = os.path.join(base_dir, f"{stem}_{ts}{ext}")
        writer_fn(d, fallback)
        print(f"  ⚠ Файл «{base_name}» занят (возможно, открыт в Excel).")
        print(f"    Сохранил в новый файл: {fallback}")
        return fallback
    except Exception as e:
        print(f"  ❌ Не удалось сохранить «{base_name}»: {e}")
        return ""

def write_csv(d, path):  d.to_csv(path, index=False, encoding="utf-8-sig")
def write_xlsx(d, path): d.to_excel(path, index=False, sheet_name="sleep")

csv_path = safe_save(df, "sleep_log.csv", write_csv)
if csv_path:
    print(f"\n✅ CSV сохранён:   {csv_path}")

try:
    import openpyxl  # noqa: F401
    xlsx_path = safe_save(df, "sleep_log.xlsx", write_xlsx)
    if xlsx_path:
        print(f"✅ Excel сохранён: {xlsx_path}")
except ImportError:
    print("ℹ Excel пропущен — установите openpyxl:  pip install openpyxl")
