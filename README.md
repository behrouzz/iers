**Author:** [Behrouz Safari](https://behrouzz.github.io/)<br/>
**License:** [MIT](https://opensource.org/licenses/MIT)<br/>

# iers
*Analysis data of the International Earth Rotation and Reference Systems Service (IERS)*


## Installation

Install the latest version of *iers* from [PyPI](https://pypi.org/project/iers/):

    pip install iers

Requirements are *numpy*, *pandas* and *requests*, and will be installed automatically if needed. Python 3.9 or later is needed.


## Quick start

Let's get parameters for the *Julian Date* 2460556.5 and print the results.

```python
from iers import EOP
dc = EOP().get_eop(2460556.5)
print(dc)
```

Output:

```
{'px': 0.209627, 'py': 0.443866, 'ut1_utc': 0.05294049999999828, 'dx': 0.349, 'dy': -0.051}
```

## More

Currently, this package can retrieve Earth Orientation Parameters from four files. It should be indicated with *kind* argument of EOP class:

| kind | File | Period | Interval |
|---|---|---|---|
| 1 (default) | `finals.all.iau2000.txt` (Bulletins A and B) | 1973 to about one year after today | 1 day |
| 2 | EOP 20 C04 (`eopc04.1962-now`) | 1962 to a few weeks before today | 1 day |
| 3 | EOP C01 (`EOP_C01_IAU2000_1846-now.txt`) | 1846 to now | 0.1 year (1846-1889), then 0.05 year |
| 4 | long-term series (`nao_a.eop`) | 2000 BC to 2015 | about 100 years at first |

Units: polar motion `px`, `py` in arcseconds, `ut1_utc`, `ut1_tai` and `lod` in seconds. The celestial pole offsets `dx`, `dy` are in milliarcseconds for kind 1 and in arcseconds for kinds 2 and 3.

Since version 1.5.0, *kind=2* reads the EOP 20 C04 series (consistent with ITRF 2020). The old EOP 14 C04 series stopped being updated in January 2026.

You should create an instance of the *EOP* class by passing the kind of table you want to `kind` argument. Then you can get the table with 'table' attribute.

```python
from iers import EOP

eop = EOP(kind=1)
print(eop.table)
```

Output:

```
           mjd      px_A      py_A  ut1_utc_A  ...   py_B  ut1_utc_B    dx_B   dy_B
0      41684.0  0.120733  0.136966   0.808418  ...  0.137     0.8075 -18.637 -3.667
1      41685.0  0.118980  0.135656   0.805616  ...  0.134     0.8044 -18.636 -3.571
2      41686.0  0.117227  0.134348   0.802790  ...  0.131     0.8012 -18.669 -3.621
3      41687.0  0.115473  0.133044   0.799873  ...  0.128     0.7981 -18.751 -3.769
4      41688.0  0.113717  0.131746   0.796814  ...  0.126     0.7949 -18.868 -3.868
...        ...       ...       ...        ...  ...    ...        ...     ...    ...
19236  60920.0  0.179201  0.355850   0.104524  ...    NaN        NaN     NaN    NaN
19237  60921.0  0.179305  0.355138   0.105691  ...    NaN        NaN     NaN    NaN
19238  60922.0  0.179391  0.354423   0.106704  ...    NaN        NaN     NaN    NaN
19239  60923.0  0.179458  0.353706   0.107474  ...    NaN        NaN     NaN    NaN
19240  60924.0  0.179507  0.352987   0.107948  ...    NaN        NaN     NaN    NaN

[19241 rows x 11 columns]
```

Let's use another *kind*:


```python
from iers import EOP

eop = EOP(kind=2)
print(eop.table)
```

Output:

```
           mjd        px        py   ut1_utc       lod        dx        dy
0      37665.0 -0.012700  0.213000  0.032634  0.001723  0.000000  0.000000
1      37666.0 -0.015900  0.214100  0.032055  0.001669  0.000000  0.000000
2      37667.0 -0.019000  0.215200  0.031553  0.001582  0.000000  0.000000
3      37668.0 -0.021999  0.216301  0.031144  0.001496  0.000000  0.000000
4      37669.0 -0.024799  0.217301  0.030815  0.001416  0.000000  0.000000
...        ...       ...       ...       ...       ...       ...       ...
22856  60521.0  0.157404  0.478195  0.023001 -0.000948  0.000321 -0.000074
22857  60522.0  0.159281  0.477650  0.024048 -0.001134  0.000357 -0.000077
22858  60523.0  0.161188  0.477331  0.025258 -0.001283  0.000402 -0.000092
22859  60524.0  0.163634  0.476656  0.026573 -0.001325  0.000448 -0.000106
22860  60525.0  0.166545  0.476250  0.027893 -0.001291  0.000413 -0.000105
```

You can get the available parameters for a desired moment by passing the time as *datetime* or *Julian Date* or *string* to the `.get_eop()` method. If the *kind* is 1, it will use bulletin *B* if there is available data, otherwise uses bulletin *A*. You can check which bulletin has been used for interpolation with `bulletin` attribute.

```python
from iers import EOP

eop = EOP(kind=1)

dc = eop.get_eop('2024-05-02 21:37:50')

print(dc)
print('Bulletin used:', eop.bulletin)
```

Output:

```
{'px': 0.0069811804398159285, 'py': 0.40801708148148286, 'ut1_utc': -0.01803119438657428, 'dx': 0.2808885416666599, 'dy': -0.16251909722223354}
Bulletin used: B
```

The files will be downloaded automatically and saved in the folder `~/.iers` (in your home folder), so the next time you do not need to download the file again. Any file that is older than 7 days will be downloaded again automatically. If this download fails (for example without internet), the saved file is used, with a warning. You can choose another folder with the `path` argument, and another age with `max_age` (in days). If you want a newer version of a file now, use the `.download()` method.

```python
from iers import EOP

eop = EOP(kind=1, path='C:/data/iers', max_age=1)
eop.download()
```

Before version 1.5.0, the files were saved in the *Documents* folder; you can delete them from there.

The time can be given as a *datetime*, a *date*, a string like `'2024-05-02 21:37:50'` or `'2024-05-02'`, a *Julian Date*, or an *astropy* `Time`. It is taken in UTC. Dates before 15 October 1582 are in the Julian calendar, as usual in astronomy.

## Leap Seconds

To get leap seconds for a given time, pass the time as *datetime* or *Julian Date* or *string* to the `leap_seconds` function.

```python
from iers import leap_seconds

r = leap_seconds('2012-01-15 15:40:33')
print(r)
```

Output:

```
34
```

Leap seconds started in 1972. For earlier dates, the function returns 0 with a warning, because UTC did not use whole leap seconds before 1972.

## Delta T

The function `delta_t` returns ΔT = TT - UT1 in seconds. Since 1973 it uses the daily values of *kind=1* (with the predictions of Bulletin A for the near future); before, it uses the series of *kind=3* and *kind=4*, back to 2000 BC.

```python
from iers import delta_t

print(delta_t('2024-05-02 21:37:50'))
print(delta_t('1000-01-01'))
```

Output:

```
69.20203119438656
1469.9492417848987
```

See more at [https://behrouzz.github.io/astrodatascience/](https://behrouzz.github.io/astrodatascience/)
