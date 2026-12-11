# TukeyBox

Квартили и ящик с усами методом медиан половин (Тьюки) на Python.

numpy, pandas, matplotlib и seaborn по умолчанию считают квартили линейной
интерполяцией (тип 7 по Hyndman–Fan). TukeyBox берёт Q1 и Q3 как медианы
нижней и верхней половин ряда (при нечётном n медиана ряда в половины не
входит) и позволяет строить графики с этими значениями.

На выборке из 17 значений роста разница такая:

| метод | Q1 | Q3 | выбросы |
|---|---|---|---|
| медианы половин | 172 | 184,5 | нет |
| по умолчанию (тип 7) | 174 | 183 | 155, 160, 197 |

## Установка

```bash
git clone https://github.com/piwq/tukeybox
cd tukeybox
pip install ".[all]"
```

Нужен Python 3.10 или новее. Сам расчёт работает без сторонних библиотек.

## Командная строка

```bash
tukeybox --values 155 160 165 170 174 175 --explain
tukeybox data.csv --column height --compare --plot box.png
tukeybox data.xlsx --export result.json
```

Читаются CSV, TXT и XLSX. Если в файле один столбец без заголовка и с
десятичной запятой, укажите `--sep ";"`.

## Из Python

```python
import tukeybox as tb

data = [175, 186, 176, 176, 180, 187, 183, 174, 179,
        160, 155, 165, 170, 197, 175, 176, 186]
s = tb.box_stats(data)
print(s.q1, s.median, s.q3)   # 172.0 176.0 184.5
print(tb.explain(data))       # расчёт по шагам
tb.boxplot(data, show_values=True)
```

Чтобы обычные `plt.boxplot`, `sns.boxplot` и `df.boxplot` считали так же:

```python
tb.install()
# ... ваши графики
tb.uninstall()
```

## Тесты

```bash
pip install -e ".[dev]"
pytest
```
