"""
Ядро программы TukeyBox: расчёт квартилей методом медиан половин (Тьюки),
межквартильного размаха, границ усов и выбросов, а также сравнение
с методами квантилей Hyndman–Fan, применяемыми в библиотеках Python.

Автор: Самушкин Евгений Владленович, 2026.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Iterable, Sequence

import math

WHISKER_K_DEFAULT = 1.5


def _clean(values: Iterable) -> list[float]:
    """Преобразует входные значения в список чисел, отбрасывая пропуски."""
    result: list[float] = []
    for v in values:
        if v is None:
            continue
        try:
            x = float(v)
        except (TypeError, ValueError):
            raise ValueError(f"Нечисловое значение в выборке: {v!r}")
        if math.isnan(x):
            continue
        if math.isinf(x):
            raise ValueError("Бесконечные значения в выборке недопустимы")
        result.append(x)
    return result


def median(sorted_values: Sequence[float]) -> float:
    """Медиана упорядоченного ряда."""
    n = len(sorted_values)
    if n == 0:
        raise ValueError("Медиана пустой выборки не определена")
    mid = n // 2
    if n % 2 == 1:
        return float(sorted_values[mid])
    return (sorted_values[mid - 1] + sorted_values[mid]) / 2.0


def split_halves(sorted_values: Sequence[float], include_median: bool = False
                 ) -> tuple[list[float], list[float]]:
    """
    Делит упорядоченный ряд на нижнюю и верхнюю половины.
    При нечётном n медиана по умолчанию в половины не входит
    include_median=True включает её в обе половины
    (вариант «hinges» Тьюки).
    """
    n = len(sorted_values)
    mid = n // 2
    if n % 2 == 0:
        return list(sorted_values[:mid]), list(sorted_values[mid:])
    if include_median:
        return list(sorted_values[:mid + 1]), list(sorted_values[mid:])
    return list(sorted_values[:mid]), list(sorted_values[mid + 1:])


def tukey_quartiles(values: Iterable, include_median: bool = False
                    ) -> tuple[float, float, float]:
    """Квартили Q1, Q2, Q3 методом медиан половин."""
    data = sorted(_clean(values))
    n = len(data)
    if n == 0:
        raise ValueError("Пустая выборка")
    q2 = median(data)
    if n == 1:
        return q2, q2, q2
    lower, upper = split_halves(data, include_median)
    if not lower or not upper:
        return q2, q2, q2
    return median(lower), q2, median(upper)


def hyndman_fan_quantile(values: Iterable, p: float, method: int = 7) -> float:
    """
    Квантиль уровня p по одному из методов Hyndman–Fan (1996), типы 4–9.
    Тип 7 используется по умолчанию в numpy, pandas, matplotlib, seaborn
    и в функции КВАРТИЛЬ.ВКЛ Excel.
    """
    if not 0.0 <= p <= 1.0:
        raise ValueError("Уровень квантиля должен лежать в [0; 1]")
    data = sorted(_clean(values))
    n = len(data)
    if n == 0:
        raise ValueError("Пустая выборка")
    params = {
        4: (0.0, 1.0), 5: (0.5, 0.5), 6: (0.0, 0.0),
        7: (1.0, 1.0), 8: (1 / 3, 1 / 3), 9: (3 / 8, 3 / 8),
    }
    if method not in params:
        raise ValueError("Поддерживаются методы Hyndman–Fan 4–9")
    a, b = params[method]
    h = (n + 1 - a - b) * p + a  # позиция в нумерации с 1
    if h <= 1:
        return data[0]
    if h >= n:
        return data[-1]
    lo = int(math.floor(h))
    frac = h - lo
    return data[lo - 1] + frac * (data[lo] - data[lo - 1])


@dataclass
class BoxStats:
    """Полная статистика ящика с усами для одной выборки."""
    label: str
    n: int
    minimum: float
    q1: float
    median: float
    q3: float
    maximum: float
    iqr: float
    lower_fence: float
    upper_fence: float
    whisker_low: float
    whisker_high: float
    outliers: list[float] = field(default_factory=list)
    method: str = "tukey"

    def as_dict(self) -> dict:
        return asdict(self)

    def to_mpl(self) -> dict:
        """Словарь в формате, принимаемом matplotlib.axes.Axes.bxp."""
        return {
            "label": self.label,
            "med": self.median,
            "q1": self.q1,
            "q3": self.q3,
            "whislo": self.whisker_low,
            "whishi": self.whisker_high,
            "fliers": list(self.outliers),
        }


def box_stats(values: Iterable, label: str = "", k: float = WHISKER_K_DEFAULT,
              method: str = "tukey", include_median: bool = False) -> BoxStats:
    """
    Рассчитывает статистику ящика с усами.

    method: "tukey" — медианы половин; "hf4".."hf9" — методы Hyndman–Fan.
    k: коэффициент длины усов (по умолчанию 1,5·IQR).
    """
    if k < 0:
        raise ValueError("Коэффициент усов не может быть отрицательным")
    data = sorted(_clean(values))
    if not data:
        raise ValueError(f"Выборка «{label}» не содержит чисел")
    if method == "tukey":
        q1, q2, q3 = tukey_quartiles(data, include_median)
    elif method.startswith("hf") and method[2:].isdigit():
        t = int(method[2:])
        q1 = hyndman_fan_quantile(data, 0.25, t)
        q2 = hyndman_fan_quantile(data, 0.5, t)
        q3 = hyndman_fan_quantile(data, 0.75, t)
    else:
        raise ValueError(f"Неизвестный метод: {method}")
    iqr = q3 - q1
    lo_f, hi_f = q1 - k * iqr, q3 + k * iqr
    inside = [x for x in data if lo_f <= x <= hi_f]
    outliers = [x for x in data if x < lo_f or x > hi_f]
    w_lo = min(inside) if inside else q1
    w_hi = max(inside) if inside else q3
    return BoxStats(label, len(data), data[0], q1, q2, q3, data[-1], iqr,
                    lo_f, hi_f, w_lo, w_hi, outliers, method)


def compare_methods(values: Iterable, label: str = "",
                    methods: Sequence[str] = ("tukey", "hf7"),
                    k: float = WHISKER_K_DEFAULT) -> list[BoxStats]:
    """Статистика одной выборки по нескольким методам для сравнения."""
    data = _clean(values)
    return [box_stats(data, label, k, m) for m in methods]


def explain(values: Iterable, label: str = "",
            k: float = WHISKER_K_DEFAULT) -> str:
    """Пошаговое текстовое объяснение расчёта методом медиан половин."""
    data = sorted(_clean(values))
    n = len(data)
    if n < 2:
        raise ValueError("Для объяснения нужно не менее двух наблюдений")
    st = box_stats(data, label, k)
    lower, upper = split_halves(data)
    fmt = _fmt
    lines = [
        f"Выборка {label or ''} (n = {n})".replace("  ", " "),
        "1. Упорядоченный ряд: " + ", ".join(fmt(x) for x in data),
        f"2. Медиана всего ряда Q2 = {fmt(st.median)}",
        f"3. Нижняя половина ({len(lower)} знач.): "
        + ", ".join(fmt(x) for x in lower),
        f"   Q1 = медиана нижней половины = {fmt(st.q1)}",
        f"   Верхняя половина ({len(upper)} знач.): "
        + ", ".join(fmt(x) for x in upper),
        f"   Q3 = медиана верхней половины = {fmt(st.q3)}",
        f"4. IQR = Q3 - Q1 = {fmt(st.iqr)}",
        f"5. Границы усов: [Q1 - {fmt(k)}·IQR ; Q3 + {fmt(k)}·IQR] = "
        f"[{fmt(st.lower_fence)} ; {fmt(st.upper_fence)}]",
        f"6. Усы: от {fmt(st.whisker_low)} до {fmt(st.whisker_high)}",
        "7. Выбросы: " + (", ".join(fmt(x) for x in st.outliers)
                          if st.outliers else "нет"),
    ]
    return "\n".join(lines)


def _fmt(x: float) -> str:
    """Число в русской записи: без лишних нулей, с десятичной запятой."""
    if float(x).is_integer():
        return str(int(x))
    return f"{x:.4f}".rstrip("0").rstrip(".").replace(".", ",")
