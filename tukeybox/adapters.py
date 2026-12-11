"""
Адаптеры TukeyBox для библиотек matplotlib, seaborn и pandas.
Позволяют одной строкой привести построение ящика с усами и расчёт
квартилей к методу медиан половин.

Автор: Самушкин Евгений Владленович, 2026.
"""
from __future__ import annotations

from typing import Iterable, Mapping, Sequence

from .core import BoxStats, box_stats, _clean, WHISKER_K_DEFAULT


def _groups(data) -> list[tuple[str, list]]:
    """Приводит входные данные к списку пар (метка, значения)."""
    try:
        import pandas as pd
    except ImportError:  # pragma: no cover
        pd = None
    if pd is not None and isinstance(data, pd.DataFrame):
        num = data.select_dtypes("number")
        return [(str(c), num[c].tolist()) for c in num.columns]
    if pd is not None and isinstance(data, pd.Series):
        return [(str(data.name or ""), data.tolist())]
    if isinstance(data, Mapping):
        return [(str(k), list(v)) for k, v in data.items()]
    if getattr(data, "ndim", 1) == 2:  # массив: выборки по столбцам
        data = data.T
    data = list(data)
    if data and isinstance(data[0], (list, tuple)) or (
            data and hasattr(data[0], "__len__") and not isinstance(data[0], str)):
        return [(str(i + 1), list(v)) for i, v in enumerate(data)]
    return [("", data)]


def boxplot(data, ax=None, k: float = WHISKER_K_DEFAULT,
            labels: Sequence[str] | None = None, vert: bool = True,
            show_values: bool = False, title: str | None = None, **bxp_kwargs):
    """
    Строит ящик с усами в matplotlib по квартилям медиан половин.
    Принимает список, словарь, pandas.Series или pandas.DataFrame.
    Возвращает (ax, список BoxStats).
    """
    import matplotlib.pyplot as plt

    groups = _groups(data)
    if labels is not None:
        if len(labels) != len(groups):
            raise ValueError("Число подписей не совпадает с числом выборок")
        groups = [(lab, vals) for lab, (_, vals) in zip(labels, groups)]
    stats = [box_stats(v, lab, k) for lab, v in groups]
    if ax is None:
        _, ax = plt.subplots()
    kw = {"showfliers": True, "patch_artist": True}
    kw.update(bxp_kwargs)
    orient_kw = {"orientation": "vertical" if vert else "horizontal"}
    try:
        ax.bxp([s.to_mpl() for s in stats], **orient_kw, **kw)
    except TypeError:  # старые версии matplotlib
        ax.bxp([s.to_mpl() for s in stats], vert=vert, **kw)
    if show_values:
        _annotate(ax, stats, vert)
    if title:
        ax.set_title(title)
    return ax, stats


def _annotate(ax, stats: list[BoxStats], vert: bool) -> None:
    """Подписывает значения квартилей рядом с ящиками."""
    from .core import _fmt
    for i, s in enumerate(stats, start=1):
        for name, val in (("Q1", s.q1), ("Q2", s.median), ("Q3", s.q3)):
            text = f"{name}={_fmt(val)}"
            if vert:
                ax.annotate(text, (i + 0.3, val), fontsize=8, va="center")
            else:
                ax.annotate(text, (val, i + 0.3), fontsize=8, ha="center")


def sns_boxplot(data=None, x: str | None = None, y: str | None = None,
                ax=None, k: float = WHISKER_K_DEFAULT, **kwargs):
    """
    Аналог seaborn.boxplot для длинного формата данных (столбец группы
    и столбец значений), рассчитывающий квартили методом медиан половин.
    Стили seaborn применяются, если библиотека установлена.
    """
    try:
        import seaborn as sns
        sns.set_theme(style="whitegrid")
    except ImportError:
        pass
    if data is None or y is None:
        raise ValueError("Нужно указать data и y (и при группировке x)")
    if x is None:
        return boxplot(data[y], ax=ax, k=k, labels=[y], **kwargs)
    groups = {str(g): sub[y].dropna().tolist()
              for g, sub in data.groupby(x, sort=True)}
    ax, stats = boxplot(groups, ax=ax, k=k, **kwargs)
    ax.set_xlabel(x)
    ax.set_ylabel(y)
    return ax, stats


def describe(data, k: float = WHISKER_K_DEFAULT):
    """
    Аналог pandas.DataFrame.describe(): возвращает таблицу со счётчиком,
    минимумом, квартилями медиан половин, максимумом, IQR, границами
    усов и числом выбросов по каждому числовому столбцу.
    """
    import pandas as pd

    rows = {}
    for label, values in _groups(data):
        s = box_stats(values, label, k)
        rows[label or "value"] = {
            "count": s.n, "min": s.minimum, "25%": s.q1, "50%": s.median,
            "75%": s.q3, "max": s.maximum, "IQR": s.iqr,
            "lower_fence": s.lower_fence, "upper_fence": s.upper_fence,
            "outliers": len(s.outliers),
        }
    return pd.DataFrame(rows)
_ORIGINAL = {}


def install(k: float = WHISKER_K_DEFAULT) -> None:
    """
    Переводит matplotlib.axes.Axes.boxplot на метод медиан половин, в том
    числе для seaborn и pandas.DataFrame.boxplot (они строят графики через
    matplotlib). Дополнительно добавляет pandas-объектам метод
    tukey_describe(); стандартный describe() не меняется.
    """
    import matplotlib.axes
    import matplotlib.cbook as cbook

    if "boxplot_stats" not in _ORIGINAL:
        _ORIGINAL["boxplot_stats"] = cbook.boxplot_stats

    def tukey_boxplot_stats(X, whis=1.5, bootstrap=None, labels=None,
                            autorange=False):
        # то же разбиение на выборки, что и у matplotlib (2D — по столбцам)
        samples = cbook._reshape_2D(X, "X")
        if labels is not None:
            labels = list(labels)
            if len(labels) != len(samples):
                raise ValueError("Число подписей не совпадает с числом выборок")
        # 1.5 — значение matplotlib по умолчанию, вместо него берётся k
        w = whis if isinstance(whis, (int, float)) and whis != 1.5 else k
        result = []
        for i, values in enumerate(samples):
            v = _clean(values)
            if v:
                s = box_stats(v, "", float(w))
                d = s.to_mpl()
                d.update(mean=sum(v) / len(v), iqr=s.iqr,
                         cilo=s.median, cihi=s.median)
            else:  # пустая выборка: matplotlib оставляет пустое место
                nan = float("nan")
                d = dict.fromkeys(("med", "q1", "q3", "whislo", "whishi",
                                   "mean", "iqr", "cilo", "cihi"), nan)
                d["fliers"] = []
            d.pop("label", None)
            if labels is not None:
                d["label"] = labels[i]
            result.append(d)
        return result

    cbook.boxplot_stats = tukey_boxplot_stats
    matplotlib.axes._axes.cbook.boxplot_stats = tukey_boxplot_stats

    try:
        import pandas as pd
        if "describe" not in _ORIGINAL:
            _ORIGINAL["describe"] = pd.DataFrame.describe
            _ORIGINAL["s_describe"] = pd.Series.describe
        pd.DataFrame.tukey_describe = lambda self: describe(self, k)
        pd.Series.tukey_describe = lambda self: describe(self, k)
    except ImportError:  # pragma: no cover
        pass


def uninstall() -> None:
    """Возвращает исходное поведение matplotlib и pandas."""
    import matplotlib.axes
    import matplotlib.cbook as cbook

    if "boxplot_stats" in _ORIGINAL:
        cbook.boxplot_stats = _ORIGINAL["boxplot_stats"]
        matplotlib.axes._axes.cbook.boxplot_stats = _ORIGINAL["boxplot_stats"]
    try:
        import pandas as pd
        for cls in (pd.DataFrame, pd.Series):
            if hasattr(cls, "tukey_describe"):
                delattr(cls, "tukey_describe")
    except ImportError:  # pragma: no cover
        pass
