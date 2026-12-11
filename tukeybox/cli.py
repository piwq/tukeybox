"""
Интерфейс командной строки TukeyBox.

Примеры:
  python -m tukeybox data.csv --column height --explain
  python -m tukeybox data.csv --compare --plot box.png
  python -m tukeybox --values 155 160 165 170 174 --export result.json
Автор: Самушкин Евгений Владленович, 2026.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from .core import box_stats, compare_methods, explain, _fmt, WHISKER_K_DEFAULT


def load_table(path: Path, sep: str | None = None) -> dict[str, list]:
    """Загружает числовые столбцы из CSV, TXT или XLSX."""
    suffix = path.suffix.lower()
    if suffix in (".xlsx", ".xls"):
        import pandas as pd
        df = pd.read_excel(path)
        num = df.select_dtypes("number")
        return {str(c): num[c].dropna().tolist() for c in num.columns}
    text = path.read_text(encoding="utf-8-sig")
    if sep is None:
        sep = _guess_sep(text)
    rows = [r for r in csv.reader(text.splitlines(), delimiter=sep) if r]
    if not rows:
        raise ValueError("Файл пуст")
    header_is_text = any(not _is_number(c) for c in rows[0])
    header = rows[0] if header_is_text else [str(i + 1)
                                             for i in range(len(rows[0]))]
    body = rows[1:] if header_is_text else rows
    columns: dict[str, list] = {h: [] for h in header}
    for r in body:
        for h, cell in zip(header, r):
            if _is_number(cell):
                columns[h].append(float(cell.replace(",", ".")))
    return {h: v for h, v in columns.items() if v}


def _guess_sep(text: str) -> str:
    """
    Разделитель по первой строке. Если её нечем разделить, это один столбец,
    и запятые в числах остаются десятичными.
    """
    lines = [line for line in text.splitlines() if line.strip()]
    if not lines:
        return ";"
    for sep in (";", "\t", ","):
        if sep in lines[0]:
            return sep
    width = len(lines[0].split())
    if width > 1 and all(len(line.split()) == width for line in lines):
        return " "
    return ";"


def _is_number(s: str) -> bool:
    try:
        float(s.strip().replace(",", "."))
        return True
    except ValueError:
        return False


def format_table(stats_list) -> str:
    """Форматирует список BoxStats в текстовую таблицу."""
    head = ["выборка", "метод", "n", "Q1", "Q2", "Q3", "IQR",
            "нижн. граница", "верхн. граница", "выбросы"]
    rows = [[s.label or "-", s.method, str(s.n), _fmt(s.q1), _fmt(s.median),
             _fmt(s.q3), _fmt(s.iqr), _fmt(s.lower_fence),
             _fmt(s.upper_fence),
             ", ".join(_fmt(x) for x in s.outliers) or "-"]
            for s in stats_list]
    widths = [max(len(r[i]) for r in [head] + rows) for i in range(len(head))]
    line = lambda r: " | ".join(c.ljust(w) for c, w in zip(r, widths))
    sep = "-+-".join("-" * w for w in widths)
    return "\n".join([line(head), sep] + [line(r) for r in rows])


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="tukeybox",
        description="Квартили и ящик с усами методом медиан половин (Тьюки)")
    p.add_argument("file", nargs="?", type=Path,
                   help="CSV/TXT/XLSX-файл с данными")
    p.add_argument("--values", nargs="+", type=float,
                   help="значения выборки прямо в командной строке")
    p.add_argument("--column", action="append",
                   help="имя обрабатываемого столбца (можно несколько)")
    p.add_argument("--sep", help="разделитель столбцов CSV")
    p.add_argument("-k", type=float, default=WHISKER_K_DEFAULT,
                   help="коэффициент длины усов (по умолчанию 1.5)")
    p.add_argument("--method", default="tukey",
                   help="метод квартилей: tukey или hf4..hf9")
    p.add_argument("--compare", action="store_true",
                   help="сравнить метод медиан половин с методом Python (hf7)")
    p.add_argument("--explain", action="store_true",
                   help="вывести пошаговый расчёт")
    p.add_argument("--plot", type=Path, help="сохранить диаграмму в файл")
    p.add_argument("--horizontal", action="store_true",
                   help="горизонтальная ориентация диаграммы")
    p.add_argument("--export", type=Path,
                   help="сохранить результаты в JSON или CSV")
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return _run(args)
    except (ValueError, OSError) as e:
        print(f"Ошибка: {e}", file=sys.stderr)
        return 2


def _run(args) -> int:
    if args.values:
        data = {"values": args.values}
    elif args.file:
        data = load_table(args.file, args.sep)
    else:
        print("Укажите файл или --values", file=sys.stderr)
        return 2
    if args.column:
        missing = [c for c in args.column if c not in data]
        if missing:
            print("Нет столбцов: " + ", ".join(missing), file=sys.stderr)
            return 2
        data = {c: data[c] for c in args.column}
    if not data:
        print("Числовые данные не найдены", file=sys.stderr)
        return 2

    if args.compare:
        stats = [s for lab, v in data.items()
                 for s in compare_methods(v, lab, ("tukey", "hf7"), args.k)]
    else:
        stats = [box_stats(v, lab, args.k, args.method)
                 for lab, v in data.items()]
    print(format_table(stats))

    if args.explain:
        for lab, v in data.items():
            print()
            print(explain(v, lab, args.k))

    if args.plot:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from .adapters import boxplot
        fig, ax = plt.subplots(figsize=(max(4, 2 * len(data)), 5))
        boxplot(data, ax=ax, k=args.k, vert=not args.horizontal,
                show_values=True, title="Ящик с усами (медианы половин)")
        fig.tight_layout()
        fig.savefig(args.plot, dpi=150)
        print(f"\nДиаграмма сохранена: {args.plot}")

    if args.export:
        export(stats, args.export)
        print(f"Результаты сохранены: {args.export}")
    return 0


def export(stats, path: Path) -> None:
    """Сохраняет результаты в JSON или CSV в зависимости от расширения."""
    records = [s.as_dict() for s in stats]
    if path.suffix.lower() == ".json":
        path.write_text(json.dumps(records, ensure_ascii=False, indent=2),
                        encoding="utf-8")
        return
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(records[0].keys()),
                           delimiter=";")
        w.writeheader()
        for r in records:
            r = dict(r)
            r["outliers"] = " ".join(_fmt(x) for x in r["outliers"])
            w.writerow(r)


if __name__ == "__main__":
    sys.exit(main())
