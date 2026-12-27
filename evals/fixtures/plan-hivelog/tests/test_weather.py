import unittest

from hivelog.model import Hive
from hivelog import weather
from tests.helpers import insp


class WeatherTest(unittest.TestCase):
    def test_probe_below_air_temperature(self):
        hive = Hive("H01", "North", [insp("2026-06-06", temp_f=70.0), insp("2026-05-02", temp_f=93.0)])
        station = {"2026-06-06": (11.0, 23.5), "2026-05-02": (6.5, 17.0)}
        self.assertEqual([i.date for i in weather.doubtful_readings(hive, station)], ["2026-06-06"])


if __name__ == "__main__":
    unittest.main()
