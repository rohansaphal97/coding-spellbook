VERSION ?= dev
.PHONY: test preview package

test:
	python3 -m unittest discover -s tests

preview:
	python3 scripts/build_preview.py

package:
	mkdir -p dist
	tar --exclude='__pycache__' -czf dist/seedvault-$(VERSION).tar.gz seedvault bin scripts deploy migrations
