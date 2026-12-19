"""
Tests of the iers package. They do not use the network: the samples of
the IERS files in tests/data are copied to a temporary folder.
"""
import os
import shutil
import warnings
from datetime import date, datetime, timedelta, timezone

import numpy as np
import pytest
import requests

import iers
import iers.core
from iers import EOP, delta_t, leap_seconds
from iers.time import any2mjd, dt_to_jd, jd_to_dt

DATA = os.path.join(os.path.dirname(__file__), 'data')


@pytest.fixture
def path(tmp_path, monkeypatch):
    for name in os.listdir(DATA):
        shutil.copy(os.path.join(DATA, name), tmp_path)
    monkeypatch.setattr(iers.core, 'DEFAULT_PATH', str(tmp_path))
    iers.core._finals.cache_clear()
    iers.core._historic_table.cache_clear()

    def no_network(*args, **kwargs):
        raise AssertionError('the tests must not use the network')
    monkeypatch.setattr(requests, 'get', no_network)
    return str(tmp_path)


def row(table, mjd):
    return table[table['mjd'] == mjd].iloc[0]


# ---------- EOP ----------

def test_kind1_bulletin_b(path):
    eop = EOP(kind=1, path=path)
    values = eop.get_eop('2016-06-10 12:00:00')
    assert eop.bulletin == 'B'
    r0, r1 = row(eop.table, 57549), row(eop.table, 57550)
    assert values['px'] == pytest.approx((r0['px_B'] + r1['px_B']) / 2)
    assert set(values) == {'px', 'py', 'ut1_utc', 'dx', 'dy'}


def test_kind1_bulletin_a_and_end_of_table(path):
    eop = EOP(kind=1, path=path)
    eop.get_eop('2027-01-01')
    assert eop.bulletin == 'A'
    # the last rows of the file have a date but no values
    with pytest.raises(ValueError):
        eop.get_eop('2028-02-10')


def test_kind1_leap_second(path):
    # a leap second was added at the end of 2016-12-31 (MJD 57753):
    # UT1-UTC jumps from about -0.41 s to +0.59 s
    eop = EOP(kind=1, path=path)
    before = row(eop.table, 57753)['ut1_utc_B']
    after = row(eop.table, 57754)['ut1_utc_B']
    assert after - before == pytest.approx(1, abs=0.01)
    noon = eop.get_eop('2016-12-31 12:00:00')['ut1_utc']
    assert noon == pytest.approx(before, abs=0.001)


def test_kind2_c04(path):
    table = EOP(kind=2, path=path).table
    assert list(table.columns) == ['mjd', 'px', 'py', 'ut1_utc', 'lod',
                                   'dx', 'dy']
    first = table.iloc[0]
    assert first['mjd'] == 37665
    assert first['px'] == pytest.approx(-0.0127)
    assert first['ut1_utc'] == pytest.approx(0.0326338)
    assert first['lod'] == pytest.approx(0.001723)


def test_kind3_c01(path):
    table = EOP(kind=3, path=path).table
    assert np.isnan(table['ut1_tai'].iloc[0])
    assert table['mjd'].iloc[0] == pytest.approx(-4703.268)


def test_kind4_longterm(path):
    table = EOP(kind=4, path=path).table
    assert list(table.columns) == ['mjd', 'ut1_tai', 'lod']
    assert table['ut1_tai'].iloc[0] == pytest.approx(-46767.82)


def test_wrong_kind(path):
    with pytest.raises(ValueError):
        EOP(kind=5, path=path)


def test_failed_download_keeps_old_file(path, monkeypatch):
    file = os.path.join(path, 'nao_a.eop')
    old = (datetime.now() - timedelta(days=30)).timestamp()
    os.utime(file, (old, old))

    def offline(*args, **kwargs):
        raise requests.ConnectionError('offline')
    monkeypatch.setattr(requests, 'get', offline)
    with pytest.warns(UserWarning, match='Could not download'):
        table = EOP(kind=4, path=path).table
    assert len(table) > 300


def test_web_page_is_not_saved(path, monkeypatch):
    class Page:
        content = b'<!DOCTYPE HTML><html>404 Not Found</html>'
        def raise_for_status(self):
            pass
    monkeypatch.setattr(requests, 'get', lambda *a, **k: Page())
    eop = EOP(kind=4, path=path)
    size = os.path.getsize(eop.FilePath)
    with pytest.raises(OSError):
        eop.download()
    assert os.path.getsize(eop.FilePath) == size


# ---------- Delta T ----------

def test_delta_t_recent(path):
    eop = EOP(kind=1, path=path)
    ut1_utc = eop.get_eop('2016-06-10 12:00:00')['ut1_utc']
    expected = 32.184 + 36 - ut1_utc
    assert delta_t('2016-06-10 12:00:00') == pytest.approx(expected)
    assert 68.3 < expected < 68.5    # published value: 68.38 s


def test_delta_t_historic(path):
    # about 13 hours in 2000 BC, about 30 minutes around the year 1000
    assert 1000 < delta_t(datetime(1000, 1, 1)) < 2500


# ---------- time ----------

def test_leap_seconds():
    assert leap_seconds('2012-01-15 15:40:33') == 34
    assert leap_seconds('2012-07-15 00:00:00') == 35
    assert leap_seconds('2017-01-01') == 37
    assert leap_seconds(datetime(2016, 12, 31, 23, 59, 59)) == 36
    with pytest.warns(UserWarning):
        assert leap_seconds('1965-01-01') == 0


def test_julian_dates():
    assert dt_to_jd(datetime(2000, 1, 1, 12)) == 2451545.0
    # the last day of the Julian calendar and the first Gregorian day
    assert dt_to_jd(datetime(1582, 10, 4)) == 2299159.5
    assert dt_to_jd(datetime(1582, 10, 15)) == 2299160.5
    # example 7.a of Meeus, Astronomical Algorithms (Julian calendar)
    assert dt_to_jd(datetime(333, 1, 27, 12)) == 1842713.0
    for t in (datetime(2024, 2, 10, 22, 32, 37), datetime(1000, 3, 1, 6)):
        back = jd_to_dt(dt_to_jd(t))
        assert abs((back - t).total_seconds()) < 0.001


def test_any2mjd():
    assert any2mjd('2000-01-01 12:00:00') == 51544.5
    assert any2mjd('2000-01-01T12:00:00') == 51544.5
    assert any2mjd('2000-01-01') == 51544.0
    assert any2mjd(date(2000, 1, 1)) == 51544.0
    assert any2mjd(2451545.0) == 51544.5
    assert any2mjd(np.float64(2451545.0)) == 51544.5
    t = datetime(2000, 1, 1, 13, tzinfo=timezone(timedelta(hours=1)))
    assert any2mjd(t) == 51544.5
    assert any2mjd('2000-01-01T12:00:00Z') == 51544.5
    with pytest.raises(ValueError):
        any2mjd('10/02/2024')
    with pytest.raises(TypeError):
        any2mjd([2000, 1, 1])


def test_any2mjd_astropy():
    Time = pytest.importorskip('astropy.time').Time
    assert any2mjd(Time('2000-01-01 12:00:00', scale='utc')) == 51544.5
    assert any2mjd(Time('2000-01-01 12:00:00', scale='tt')) == \
        pytest.approx(51544.5 - 64.184 / 86400)


def test_no_deprecation_warnings(path):
    with warnings.catch_warnings():
        warnings.simplefilter('error', DeprecationWarning)
        EOP(kind=1, path=path)
