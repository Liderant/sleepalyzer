from sklearn.ensemble import HistGradientBoostingRegressor

def build_estimator(n_samples):
    """
    Возвращает настроенный экземпляр HistGradientBoostingRegressor.
    Гиперпараметры подбираются в зависимости от объема данных:
    - Для маленьких наборов (< 20) отключаем early stopping и ставим min_samples_leaf=1,
      иначе sklearn может упасть с ошибкой или модель катастрофически переобучится.
    - Для больших наборов используем стандартные надежные параметры с регуляризацией.
    """
    if n_samples < 20:
        return HistGradientBoostingRegressor(
            max_iter=200, 
            learning_rate=0.1,
            max_leaf_nodes=max(3, n_samples // 2), # Адаптируем сложность под размер данных
            min_samples_leaf=1,                    # Разрешаем листьям быть маленькими
            l2_regularization=0.5,                 # Боремся с переобучением
            early_stopping=False,                  # Отключаем, т.к. данных мало для валидации
            random_state=42,
        )
    return HistGradientBoostingRegressor(
        max_iter=500, 
        learning_rate=0.05,
        max_leaf_nodes=31,
        min_samples_leaf=20,                       # Защита от шума в больших данных
        l2_regularization=1.0,
        early_stopping=True, 
        validation_fraction=0.15,                  # 15% данных на валидацию для early stopping
        n_iter_no_change=20,                       # Остановка, если 20 итераций без улучшения
        random_state=42,
    )