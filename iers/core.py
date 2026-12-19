import os
import warnings
from datetime import datetime, timezone
from functools import lru_cache
import numpy as np
import pandas as pd
import requests
from .time import any2mjd, leap_seconds_mjd


DEFAULT_PATH = os.path.join(os.path.expanduser('~'), '.iers')


class EOP:
    """
    Earth Orientation Parameters from one of four IERS series

    Arguments:
        kind (int): 1 finals.all (Bulletins A and B, 1973 to next year)
                    2 EOP 20 C04 (1962 to a few weeks ago)
                    3 EOP C01 (1846 to now)
                    4 long-term series (2000 BC to 2015)
        path (str): folder where the files are saved (default: ~/.iers)
        max_age (float): download the file again when it is older than
                         this number of days
    """
    def __init__(self, kind=1, path=None, max_age=7):
        self.kind = kind
        self.table = None
        self.bulletin = None

        if kind == 1:
            self.URL = ('https://datacenter.iers.org/data/latestVersion/'
                        'finals.all.iau2000.txt')
        elif kind == 2:
            self.URL = 'https://hpiers.obspm.fr/iers/eop/eopc04/eopc04.1962-now'
        elif kind == 3:
            self.URL = ('https://datacenter.iers.org/data/latestVersion/'
                        'EOP_C01_IAU2000_1846-now.txt')
        elif kind == 4:
            self.URL = 'https://hpiers.obspm.fr/iers/series/longterm/nao_a.eop'
        else:
            raise ValueError('kind must be 1, 2, 3 or 4')
        self.FileName = self.URL.rsplit('/', 1)[-1]

        self.__trim = {}
        if kind == 3:
            self.__trim = {'lines':13, 'mjd':(3,12)}
            self.__trim.update({'px':(13,22), 'py':(23,32), 'ut1_tai':(33,44), 'dx':(49,58), 'dy':(62,71), 'lod':(228,237)})#OK
        elif kind == 4:
            self.__trim = {'lines':13, 'mjd':(0,13)}
            self.__trim.update({'ut1_tai': (33,48), 'lod': (229,238)})
        self.columns = [i for i in self.__trim.keys() if i not in ['lines', 'mjd']]

        self.path = DEFAULT_PATH if path is None else path
        os.makedirs(self.path, exist_ok=True)
        self.FilePath = os.path.join(self.path, self.FileName)

        if not os.path.exists(self.FilePath):
            self.download()
        else:
            lm = datetime.fromtimestamp(os.path.getmtime(self.FilePath),
                                        tz=timezone.utc)
            dt = (datetime.now(timezone.utc) - lm).total_seconds()
            if dt > (86400 * max_age):
                try:
                    self.download()
                except (requests.RequestException, OSError) as e:
                    warnings.warn(f'Could not download {self.URL} ({e}); '
                                  f'using the saved file {self.FilePath}')
        self.read_table()

    def download(self):
        """Download the file again, even if the saved file is recent"""
        print(f'Downloading {self.URL}...')
        response = requests.get(self.URL, timeout=120)
        response.raise_for_status()
        if response.content.lstrip()[:1] == b'<':
            raise OSError(f'{self.URL} returned a web page, not a data file')
        # write to a temporary file first, so that a failed download
        # never destroys a good saved file
        tmp = self.FilePath + '.part'
        with open(tmp, 'wb') as f:
            f.write(response.content)
        os.replace(tmp, self.FilePath)

    def __extract(self, line, i1, i2):
        tmp = line[i1-1:i2]
        if tmp.strip().replace('.','').replace('-','').isdigit():
            return float(tmp)
        else:
            return np.nan

    def __read1(self, data):
        # https://maia.usno.navy.mil/ser7/readme.finals2000A
        data = [i for i in data if len(i.strip())>20]
        mjd = []
        px_A = []
        py_A = []
        ut1_utc_A = []
        dx_A = []
        dy_A = []
        px_B = []
        py_B = []
        ut1_utc_B = []
        dx_B = []
        dy_B = []
        for i in data:
            mjd.append(self.__extract(i, 7, 12))
            px_A.append(self.__extract(i, 19, 27))
            py_A.append(self.__extract(i, 38, 46))
            ut1_utc_A.append(self.__extract(i, 59, 68))
            dx_A.append(self.__extract(i, 98, 106))
            dy_A.append(self.__extract(i, 117, 125))
            px_B.append(self.__extract(i, 135, 144))
            py_B.append(self.__extract(i, 145, 154))
            ut1_utc_B.append(self.__extract(i, 155, 165))
            dx_B.append(self.__extract(i, 166, 175))
            dy_B.append(self.__extract(i, 176, 185))

        dc = {
            'mjd':mjd,
            'px_A':px_A, 'py_A':py_A, 'ut1_utc_A':ut1_utc_A, 'dx_A':dx_A, 'dy_A':dy_A,
            'px_B':px_B, 'py_B':py_B, 'ut1_utc_B':ut1_utc_B, 'dx_B':dx_B, 'dy_B':dy_B,
            }
        return dc

    def __read2(self):
        # EOP 20 C04: columns separated by spaces, comments start with '#'
        # https://hpiers.obspm.fr/eoppc/eop/eopc04/readme
        df = pd.read_csv(self.FilePath, sep=r'\s+', comment='#', header=None)
        df = df[[4, 5, 6, 7, 12, 8, 9]]
        df.columns = ['mjd', 'px', 'py', 'ut1_utc', 'lod', 'dx', 'dy']
        return df.astype(float).reset_index(drop=True)

    def __read234(self, data):
        dc = {}
        data = data[self.__trim['lines']:]
        data = [i for i in data if len(i)>0]
        dc['mjd'] = [float(i[self.__trim['mjd'][0]:self.__trim['mjd'][1]]) for i in data]
        for c in self.columns:
            dc[c] = [float(i[self.__trim[c][0]:self.__trim[c][1]]) for i in data]
        return dc

    def read_table(self):
        if self.kind == 2:
            self.table = self.__read2()
            return
        with open(self.FilePath, 'r') as f:
            data = f.read().split('\n')
        if self.kind == 1:
            dc = self.__read1(data)
            df = pd.DataFrame(dc)
        else:
            dc = self.__read234(data)
            df = pd.DataFrame(dc).astype(float)
            if self.kind == 3:
                df.loc[df['ut1_tai']==99.99, 'ut1_tai'] = np.nan
        self.table = df

    def interpolate(self, mjd):
        if self.table is None:
            self.read_table()
        df = self.table
        if 'px_A' in df.columns:
            # the last rows of the file have a date but no values
            df = df[df['px_A'].notna()]
            if mjd > df['mjd'].iloc[-1]:
                raise ValueError('MJD out of range!')
            if np.isnan(df[df['mjd']>=mjd].iloc[0]['px_B']): # use Bul.A
                df = df[[i for i in df.columns if i[-2:]!='_B']]
                self.bulletin = 'A'
            else: # use Bul.B
                df = df[[i for i in df.columns if i[-2:]!='_A']]
                self.bulletin = 'B'
            df.columns = ['mjd', 'px', 'py', 'ut1_utc', 'dx', 'dy']

        if (mjd < df['mjd'].iloc[0]) or (mjd > df['mjd'].iloc[-1]):
            raise ValueError('MJD out of range!')
        dc = {}
        for c in df.columns:
            if c == 'ut1_utc':
                # UT1-UTC jumps by 1 s at each leap second: interpolate
                # UT1-TAI, which is smooth, then add back TAI-UTC at mjd
                mjds = df['mjd'].to_numpy()
                i = min(max(np.searchsorted(mjds, mjd), 1), len(mjds) - 1)
                x = mjds[i-1:i+1]
                ut1_tai = df[c].to_numpy()[i-1:i+1] - [leap_seconds_mjd(m)
                                                      for m in x]
                dc[c] = float(np.interp(mjd, x, ut1_tai)
                              + leap_seconds_mjd(mjd))
            elif c != 'mjd':
                dc[c] = float(np.interp(mjd, df['mjd'], df[c]))
        return dc

    def get_eop(self, t):
        """
        Calculates the interpolated Earth orientation parameters

        Argument:
            t (datetime, date, str, jd or astropy Time): time (UTC)
        Returns:
            dc : dictionary of parameters
        """
        return self.interpolate(any2mjd(t))



def historic_ut1_tt():
    """Get historic UT1-TT dataframe (Note: MJD is in UT1 scale)"""
    def kind(mjd):
        if mjd > 35473.352:
            k = 3
        elif mjd > -1409424.0:
            k = 4
        else:
            k = 99
        return k

    df3 = EOP(3).table[['mjd', 'ut1_tai']].copy()
    df4 = EOP(4).table[['mjd', 'ut1_tai']].copy()

    df3 = df3.loc[df3['ut1_tai'].notnull()] #nul

    df3['k'] = df3['mjd'].apply(kind)
    df4['k'] = df4['mjd'].apply(kind)

    df3 = df3[df3['k']>=3].copy()
    df4 = df4[df4['k']>=4].copy()

    # remove shared lines (there is not!)
    if df4['mjd'].iloc[-1]==df3['mjd'].iloc[0]:
        df4 = df4[df4['mjd']!=df4['mjd'].iloc[-1]]

    # concat
    df3['k'] = 3
    df4['k'] = 4
    df = pd.concat([df4, df3], axis=0, ignore_index=True)

    df['ut1_tt'] = df['ut1_tai'] - 32.184
    return df[['mjd', 'ut1_tt', 'k']]


@lru_cache(maxsize=None)
def _historic_table():
    return historic_ut1_tt()


@lru_cache(maxsize=None)
def _finals():
    return EOP(1)


def delta_t(t):
    """
    Returns Delta T = TT - UT1 in seconds

    From 1973 to next year, it uses the daily values of finals.all
    (kind 1), with the predictions of Bulletin A for the future. Before
    1973, it uses the series EOP C01 (kind 3, since 1956) and the
    long-term series (kind 4, since 2000 BC).

    Argument:
        t (datetime, date, str, jd or astropy Time): time (UTC)
    Returns:
        Delta T in seconds
    """
    mjd = any2mjd(t)
    finals = _finals()
    if mjd >= finals.table['mjd'].iloc[0]:
        ut1_utc = finals.interpolate(mjd)['ut1_utc']
        return 32.184 + leap_seconds_mjd(mjd) - ut1_utc
    df = _historic_table()
    if mjd < df['mjd'].iloc[0]:
        raise ValueError('MJD out of range!')
    return -float(np.interp(mjd, df['mjd'], df['ut1_tt']))
