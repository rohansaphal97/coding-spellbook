Box selection
=============

``shipkit.packing.choose_box(item: Item, boxes: list[Box], padding_cm: Decimal = Decimal("1")) -> Box | None``
picks the box that a single item is shipped in.

P1. An item may be turned in any direction. It fits a box when, after the three item sides
    and the three inner box sides are each sorted from longest to shortest, every item side
    plus padding on both ends (``side + 2 * padding_cm``) is at most the matching box side.
    Exactly equal fits.

P2. The packed box must not be too heavy: item weight + the box's ``tare_kg`` must be at most
    the box's ``max_gross_kg``. Exactly equal is allowed.

P3. Boxes with ``active=False`` are never chosen.

P4. Of the boxes that pass P1 to P3, choose the one with the lowest ``cost``. When costs are
    equal, choose the one with the smaller inner volume. When both are equal, choose the one
    that comes first in ``boxes``.

P5. If no box passes, return ``None``. An empty ``boxes`` list also gives ``None``.

P6. ``padding_cm`` may be 0. A negative ``padding_cm`` raises ``ValueError``. Floats are
    refused with ``TypeError`` like everywhere in shipkit.

P7. ``choose_box`` does not change the ``boxes`` list (no sorting in place).
