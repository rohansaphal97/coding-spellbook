# pantry

Stock keeping for a small community food pantry. Volunteers import the delivery
files that suppliers send (CSV), take stock out when they hand out food, and
print a list of food that expires soon.

- Quantities are whole base units: grams for food sold by weight, pieces for
  everything else.
- Stock of one SKU is kept in lots. Each lot has its own expiry date. Food goes
  out oldest expiry first, so that nothing expires on the shelf.
- The inventory is one JSON file (`pantry.json` by default). One volunteer works
  on it at a time.
- Supplier files are not trusted: they come by e-mail from many small suppliers.

Usage:

    python3 -m pantry.cli import delivery.csv
    python3 -m pantry.cli take RICE-1KG 3000
    python3 -m pantry.cli expiring --days 3

Run the tests:

    python3 -m unittest discover -s tests
