import matplotlib

matplotlib.use("Agg")

import matplotlib.cbook as cbook
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

import tukeybox as tb
from tukeybox.cli import load_table, main

HEIGHTS = [175, 186, 176, 176, 180, 187, 183, 174, 179,
           160, 155, 165, 170, 197, 175, 176, 186]
NUMPY_METHODS = {4: "interpolated_inverted_cdf", 5: "hazen", 6: "weibull",
                 7: "linear", 8: "median_unbiased", 9: "normal_unbiased"}


@pytest.fixture
def installed():
    tb.install()
    yield
    tb.uninstall()
    plt.close("all")


def test_tukey_quartiles():
    assert tb.tukey_quartiles(HEIGHTS) == (172, 176, 184.5)
    assert tb.tukey_quartiles([1, 2, 3, 4]) == (1.5, 2.5, 3.5)
    assert tb.tukey_quartiles([5]) == (5, 5, 5)


def test_missing_values_and_outliers():
    s = tb.box_stats([1, None, float("nan"), 2, 3, 4, 100])
    assert s.n == 5
    assert s.outliers == []
    assert tb.box_stats([1, 2, 3, 4, 5, 6, 100]).outliers == [100]


@pytest.mark.parametrize("kind", NUMPY_METHODS)
def test_hyndman_fan_matches_numpy(kind):
    data = np.random.default_rng(kind).normal(size=23)
    for p in (0, 0.1, 0.25, 0.5, 0.75, 0.9, 1):
        expected = np.quantile(data, p, method=NUMPY_METHODS[kind])
        assert tb.hyndman_fan_quantile(data, p, kind) == pytest.approx(expected)


def test_install_and_uninstall(installed):
    assert cbook.boxplot_stats(HEIGHTS)[0]["q1"] == 172
    tb.uninstall()
    assert cbook.boxplot_stats(HEIGHTS)[0]["q1"] == 174


def test_2d_array_is_split_by_columns(installed):
    result = plt.figure().gca().boxplot(np.arange(12).reshape(4, 3))
    assert [line.get_ydata()[0] for line in result["medians"]] == [4.5, 5.5, 6.5]


def test_dataframe_boxplot(installed):
    ax = pd.DataFrame({"a": HEIGHTS, "b": HEIGHTS}).boxplot()
    assert [t.get_text() for t in ax.get_xticklabels()] == ["a", "b"]


def test_install_skips_missing_and_uses_k(installed):
    assert cbook.boxplot_stats([1, 2, np.nan, 3])[0]["mean"] == 2
    tb.install(k=0)
    assert cbook.boxplot_stats(HEIGHTS)[0]["whishi"] <= 184.5


@pytest.mark.parametrize("text, expected", [
    ("weight\n60,5\n70,5\n", {"weight": [60.5, 70.5]}),
    ("a;b\n1,5;2\n", {"a": [1.5], "b": [2]}),
    ("a,b\n1.5,2\n", {"a": [1.5], "b": [2]}),
    ("a b\n1 2\n", {"a": [1], "b": [2]}),
    ("height\n170\n180\n", {"height": [170, 180]}),
])
def test_load_table(tmp_path, text, expected):
    path = tmp_path / "data.csv"
    path.write_text(text, encoding="utf-8")
    assert load_table(path) == expected


def test_cli(tmp_path, capsys):
    plot, out = tmp_path / "p.png", tmp_path / "r.json"
    args = ["--values", "1", "2", "3", "4", "--explain",
            "--plot", str(plot), "--export", str(out)]
    assert main(args) == 0
    assert plot.stat().st_size > 0 and out.stat().st_size > 0
    assert "Q1" in capsys.readouterr().out


@pytest.mark.parametrize("args", [
    ["--values", "1", "2", "--method", "zzz"],
    ["no_such_file.csv"],
])
def test_cli_errors_without_traceback(args, capsys):
    assert main(args) == 2
    assert "Ошибка" in capsys.readouterr().err


def test_own_boxplot_splits_2d_array_by_columns():
    _, stats = tb.boxplot(np.arange(12).reshape(4, 3))
    assert [s.median for s in stats] == [4.5, 5.5, 6.5]
    plt.close("all")
