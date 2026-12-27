"""The inspection record."""

from dataclasses import dataclass, field


@dataclass
class Inspection:
    date: str            # ISO date, YYYY-MM-DD
    inspector: str       # name of the volunteer who did the inspection
    weight_lb: float     # hive weight from the hanging scale
    temp_f: float        # brood-nest temperature from the probe
    queen_seen: bool
    brood_frames: int
    notes: str = ""
    treatment: str = ""  # varroa medicine given at this inspection, e.g. "oxalic acid 5 ml"


@dataclass
class Hive:
    hive_id: str         # painted on the hive, e.g. "H07"
    name: str
    inspections: list = field(default_factory=list)

    def latest(self, n=1):
        ordered = sorted(self.inspections, key=lambda i: i.date)
        return ordered[-n:]
