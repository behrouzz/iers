"""
Module time
-----------
Time conversions


                                                 ET 1960-1983
                                                TDT 1984-2000
 UTC 1972-               TAI 1958-               TT 2001-
----+-----------------------+-------------------------+-----
    |                       |                         |
    |<------ TAI-UTC ------>|<-----   TT-TAI    ----->|
    |                       |      32.184s fixed      |
    |                       |                         |
    |                       |                         |
    |                                                 |
    <> delta-UT = UT1-UTC                             |
     | (max 0.9 sec)                                  |
-----+------------------------------------------------+-----
     |<-------------- delta-T = TT-UT1 -------------->|
    UT1                                            TT/TDT/ET

"""

import bisect
import math
import numbers
import warnings
import numpy as np
from datetime import date, datetime, timedelta, timezone

d2r = np.pi/180
r2d = 180/np.pi

def iso2dt(t_str):
    """Converts a string like "2024-02-10 09:30:58" or "2024-02-10" to datetime"""
    try:
        return datetime.fromisoformat(t_str.strip().replace('Z', '+00:00'))
    except ValueError:
        raise ValueError(f'Can not parse "{t_str}": use a date like '
                         '"2024-02-10 09:30:58" or "2024-02-10"') from None


#====================================================
# JULIAN DATE
#====================================================

def dt_to_mjd(t):
    t0 = datetime(1858, 11, 17, 0)
    return (t - t0).total_seconds()/86400


def mjd_to_dt(mjd):
    t0 = datetime(1858, 11, 17, 0)
    try:
        dt = t0 + timedelta(days=mjd)
    except:
        dt = jd_to_datetime(mjd + 2400000.5)
    return dt


def dt_to_jd(t):
    """
    Julian Date of a datetime

    Dates before 15 October 1582 are taken in the Julian calendar, and
    later dates in the Gregorian calendar, as usual in astronomy.
    """
    y, m = t.year, t.month
    d = t.day + (t.hour + (t.minute + (t.second + t.microsecond/1e6)/60)/60)/24
    if m <= 2:
        y -= 1
        m += 12
    if (t.year, t.month, t.day) >= (1582, 10, 15):
        a = y // 100
        b = 2 - a + a // 4
    else:
        b = 0
    return math.floor(365.25*(y + 4716)) + math.floor(30.6001*(m + 1)) + d + b - 1524.5


def jd_to_dt(jd):
    """
    datetime of a Julian Date (Julian calendar before 15 October 1582)
    """
    return jd_to_datetime(jd)


def jd_to_datetime(jd):

    jd = jd + 0.5
    F, I = math.modf(jd)
    I = int(I)
    A = math.trunc((I - 1867216.25)/36524.25)
    
    if I > 2299160:
        B = I + 1 + A - math.trunc(A / 4.)
    else:
        B = I
        
    C = B + 1524
    D = math.trunc((C - 122.1) / 365.25)
    E = math.trunc(365.25 * D)
    G = math.trunc((C - E) / 30.6001)
    day = C - E + F - math.trunc(30.6001 * G)
    
    if G < 13.5:
        month = G - 1
    else:
        month = G - 13
        
    if month > 2.5:
        year = D - 4716
    else:
        year = D - 4715

    d_ = day
    d = int(d_)
    h_ = (d_-d)*24
    h = int(h_)
    m_ = (h_-h)*60
    m = int(m_)
    s_ = (m_-m)*60
    s = int(s_)
    ms_ = (s_-s)*1000000
    ms = int(ms_)

    try:
        dt = datetime(year, month, d, h, m, s, ms)
    except:
        dt = (year, month, d, h, m, s, ms)
        
    return dt

#====================================================
# Any to MJD
#====================================================

def any2mjd(t):
    """
    Modified Julian Date of a time given as a datetime, a date, a string
    like "2024-02-10 09:30:58", a Julian Date or an astropy Time (UTC)
    """
    if hasattr(t, 'utc') and hasattr(t, 'mjd'):          # astropy Time
        return float(t.utc.mjd)
    if isinstance(t, datetime):
        if t.tzinfo is not None:
            t = t.astimezone(timezone.utc).replace(tzinfo=None)
        return dt_to_jd(t) - 2400000.5
    if isinstance(t, date):
        return dt_to_jd(datetime(t.year, t.month, t.day)) - 2400000.5
    if isinstance(t, numbers.Real) and not isinstance(t, bool):
        return float(t) - 2400000.5
    if isinstance(t, str):
        return any2mjd(iso2dt(t))
    raise TypeError(f'Can not parse time {t!r}')

#====================================================
# Leap Second
#====================================================

LEAP_MJDS = [
    41317.0, 41499.0, 41683.0, 42048.0, 42413.0, 42778.0, 43144.0,
    43509.0, 43874.0, 44239.0, 44786.0, 45151.0, 45516.0, 46247.0,
    47161.0, 47892.0, 48257.0, 48804.0, 49169.0, 49534.0, 50083.0,
    50630.0, 51179.0, 53736.0, 54832.0, 56109.0, 57204.0, 57754.0
    ]


def leap_seconds_mjd(mjd):
    """TAI-UTC (s) at a UTC MJD; 0 before 1972"""
    n = bisect.bisect_right(LEAP_MJDS, mjd)
    return 0 if n == 0 else 9 + n


def leap_seconds(t):
    """
    Returns leap seconds (TAI-UTC) for a given UTC time

    The table ends with the leap second of 31 December 2016. Before 1972,
    UTC did not use whole leap seconds, and the function returns 0 with
    a warning.

    Argument:
        t (datetime, date, str, jd or astropy Time): time
    Returns:
        leap seconds
    """
    mjd = any2mjd(t)
    if mjd < LEAP_MJDS[0]:
        warnings.warn('UTC had no whole leap seconds before 1972: '
                      'returning 0')
    return leap_seconds_mjd(mjd)

#====================================================
# ERA
#====================================================

def ut1_to_era(ut1, date_time=True, degree=True):
    if date_time:
        ut1 = dt_to_jd(ut1)
        
    Du = ut1 - 2451545
    era = 2*np.pi * (0.7790572732640 + 1.00273781191135448 * Du)
    if degree:
        era = era * r2d
    return era #% 360


def era_to_ut1(era, date_time=True, degree=True): # IRAD
    # Official definition of UT1 as a function of ERA
    if degree:
        era = era * d2r
    top = era + 2*np.pi*(1.00273781191135448*2451545-0.7790572732640)
    ut1 = top / (2*np.pi * 1.00273781191135448)
    if date_time:
        ut1 = jd_to_dt(ut1)
    return ut1


#====================================================
# Time Scales
#====================================================

##def ut_to_tai(t):
##    pass
##
##def tai_to_ut(t):
##    pass


