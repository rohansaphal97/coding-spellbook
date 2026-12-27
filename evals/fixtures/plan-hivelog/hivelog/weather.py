"""Village weather station data, used to flag doubtful probe readings.

data/weather.csv comes from the station's yearly export: date,min_c,max_c

A brood-nest probe that reads below the day's top air temperature was probably not pushed
into the brood nest. The season report counts these readings.
"""

import csv
import os

from hivelog import config


def _path():
    return config.data_path(config.WEATHER_FILE)


def read_station(path=None):
    """{date: (min_c, max_c)}"""
    path = path or _path()
    if not os.path.exists(path):
        return {}
    with open(path, newline="", encoding="utf-8") as fh:
        return {r["date"]: (float(r["min_c"]), float(r["max_c"])) for r in csv.DictReader(fh)}


def _to_probe_scale(celsius):
    return celsius * 9 / 5 + 32


def doubtful_readings(hive, station=None):
    """Inspections of one hive whose probe reading is below that day's top air temperature."""
    station = read_station() if station is None else station
    out = []
    for i in hive.inspections:
        if i.date in station:
            top = _to_probe_scale(station[i.date][1])
            if i.temp_f < top:
                out.append(i)
    return out
