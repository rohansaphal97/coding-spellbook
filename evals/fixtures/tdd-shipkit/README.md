# shipkit

Back-office shipping helpers for a small online shop: address checks, parcel rates, box
selection, the warehouse calendar and the nightly carrier manifest.

Only the Python standard library is used (Python 3.10+).

## Layout

- `shipkit/errors.py`: the exception types.
- `shipkit/units.py`: weight and length parsing; all weights are kg, all lengths are cm.
- `shipkit/models.py`: the data classes (Address, Parcel, Item, Box, Order).
- `shipkit/address.py`: country codes, address checks and label lines. See `docs/postcodes.rst`.
- `shipkit/rates.py`: volumetric weight, billable weight and price quotes. See `docs/rates.rst`.
- `shipkit/calendar.py`: business days for the warehouse. See `docs/calendar.rst`.
- `shipkit/packing.py`: box selection. See `docs/packing.rst`.
- `shipkit/manifest.py`: the CSV manifest that is uploaded to the carrier. See `docs/manifest.rst`.
- `shipkit/labels.py`: plain-text shipping labels.
- `shipkit/orders.py`: turns an order into a shipment plan.
- `shipkit/cli.py`: a small command line front end.

The files in `docs/` are the specification. When the code and a spec disagree, the spec wins.

## Run the tests

    python3 -m unittest discover -s tests

## Conventions

- Money and weights are `Decimal`. Floats are refused with `TypeError`.
- Money is rounded to cents with ROUND_HALF_UP.
- Errors that come from bad input are subclasses of `ShipkitError` and of `ValueError`.
- Tests live in `tests/test_*.py` and use only the public functions of a module.
