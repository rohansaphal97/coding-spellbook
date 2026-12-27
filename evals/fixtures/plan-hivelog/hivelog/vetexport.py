"""Medicine record for the bee inspector (see docs/legal.rst).

`hivelog medicines YEAR OUT.csv` writes every varroa treatment given in that year:

    hive,date,product,given_by
"""

import csv

from hivelog import store


def medicine_rows(year):
    rows = []
    for hive_id, hive in sorted(store.load().items()):
        for i in sorted(hive.inspections, key=lambda x: x.date):
            if i.treatment and i.date.startswith(f"{year}-"):
                rows.append([hive_id, i.date, i.treatment, i.inspector])
    return rows


def write_medicine_record(year, out_path):
    rows = medicine_rows(year)
    with open(out_path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["hive", "date", "product", "given_by"])
        w.writerows(rows)
    return len(rows)
