Parcel rates
============

These are the published rate rules of the carrier contract. ``shipkit/rates.py`` must follow
them exactly, because the carrier bills us with the same rules and we bill the customer.

Weights and sizes
-----------------

R1. Volumetric weight (kg) = length x width x height (all in cm) / 5000. It is not rounded
    on its own.

R2. The billable weight is the larger of the actual weight and the volumetric weight,
    rounded UP to the next multiple of 0.5 kg. A weight that is already a multiple of 0.5 kg
    stays as it is: 2.0 -> 2.0, 2.01 -> 2.5, 2.3 -> 2.5, 2.5 -> 2.5, 2.51 -> 3.0.

Brackets
--------

R3. Each zone has a list of brackets "up to X kg". A bracket includes its upper limit: a
    billable weight of exactly 2.0 kg is in the "up to 2 kg" bracket.

R4. A billable weight above the largest bracket (20 kg) cannot be sent and raises
    ``OverweightError``. Exactly 20.0 kg is priced with the 20 kg bracket.

R5. Express costs 1.6 x the standard bracket price, rounded half up to the cent.

Surcharges
----------

R6. Fuel surcharge: 8 % of the base (bracket) price only, rounded half up to the cent.
    Other surcharges are not part of the fuel calculation.

R7. Remote-area surcharge: 3.50 when the compact postcode (spaces removed, upper case)
    starts with one of the remote prefixes of its country.

R8. Large-parcel surcharge: 12.00 when the LONGEST side of the parcel is more than 120 cm.
    A longest side of exactly 120 cm is not large. The sides may be given in any order.

R9. Total = base + fuel + remote + large, rounded half up to the cent.

Worked example
--------------

A 40 x 30 x 20 cm parcel of 3.1 kg to NL 1012 AB, standard: volumetric 4.8 kg, billable
5.0 kg, base 6.95, fuel 0.56, remote 0.00, large 0.00, total 7.51.
