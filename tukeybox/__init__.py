"""
TukeyBox — программа расчёта квартилей и построения диаграмм размаха
(ящиков с усами) методом медиан половин (Тьюки) с адаптерами для
matplotlib, seaborn и pandas.

Автор и правообладатель: Самушкин Евгений Владленович, 2026.
"""
from .core import (BoxStats, box_stats, compare_methods, explain,
                   hyndman_fan_quantile, median, split_halves,
                   tukey_quartiles)
from .adapters import boxplot, describe, install, sns_boxplot, uninstall

__version__ = "1.0.1"
__all__ = [
    "BoxStats", "box_stats", "compare_methods", "explain",
    "hyndman_fan_quantile", "median", "split_halves", "tukey_quartiles",
    "boxplot", "describe", "install", "sns_boxplot", "uninstall",
]
