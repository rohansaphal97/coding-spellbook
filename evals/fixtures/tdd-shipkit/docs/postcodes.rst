Postcodes
=========

``shipkit.address.normalize_postcode(country, raw) -> str`` checks a postcode against the
format of its country and returns it in the one standard written form. The carrier rejects
a label whose postcode is not in that form, so labels and the manifest use this function.

Errors
------

- A postcode that breaks a rule raises ``shipkit.errors.InvalidPostcode`` (a subclass of
  ``InvalidAddress`` and of ``ValueError``). The message names the country.
- ``raw`` that is not a ``str`` (for example ``None``) raises ``TypeError``.
- A country that is not in the table below raises ``InvalidPostcode``.

General rules
-------------

G1. ``country`` is a two-letter code. Case and surrounding spaces do not matter
    (``"us"``, ``" US "``). Names and aliases are not accepted here (use
    ``normalize_country`` first).

G2. Surrounding spaces in ``raw`` are removed. Letters are upper-cased. Inside the code only
    the separators that a country rule names are accepted; any other character is an error.

G3. An empty ``raw`` (after G2) is an error.

United States (US)
------------------

US1. Five digits: ``"02139"`` -> ``"02139"``.

US2. ZIP+4: five digits, then a hyphen or one space or nothing, then four digits. The
     standard form uses a hyphen: ``"02139 4307"`` and ``"021394307"`` -> ``"02139-4307"``.

US3. The five-digit part ``00000`` is not used and is an error. (``"00000-1234"`` too.)

Canada (CA)
-----------

CA1. Form ``A9A 9A9`` (letter, digit, letter, space, digit, letter, digit). The input may
     have one space between the two halves or no space: ``"k1a0b1"`` -> ``"K1A 0B1"``. A hyphen
     is not accepted.

CA2. The letters D, F, I, O, Q and U are never used, in any position.

CA3. W and Z are never the first letter.

United Kingdom (GB)
-------------------

GB1. Spaces in the input do not matter: remove them all, then the last three characters
     are the inward code and the rest is the outward code. The standard form is outward,
     one space, inward: ``"sw1a1aa"`` -> ``"SW1A 1AA"``.

GB2. The outward code has one of these shapes (A = letter, 9 = digit):
     ``A9``, ``A99``, ``AA9``, ``AA99``, ``A9A``, ``AA9A``.

GB3. The inward code is a digit and two letters. The letters C, I, K, M, O and V are not
     used in the inward code.

GB4. ``GIR 0AA`` is a valid postcode even though it breaks GB2 (any spacing, any case).

Netherlands (NL)
----------------

NL1. Four digits and two letters, with one space or no space between them. The standard
     form has one space: ``"1012ab"`` -> ``"1012 AB"``.

NL2. The first digit is never 0.

NL3. The letter pairs SA, SD and SS are not used.

Germany (DE)
------------

DE1. Five digits: ``"01067"`` -> ``"01067"`` (the leading zero stays).

DE2. Codes that start with ``00`` are not used.
