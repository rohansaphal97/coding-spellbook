VERSION ?= $(shell python3 -c "import quayside; print(quayside.__version__)")
.PHONY: test test-api test-worker docs dist image

test:
	python3 -m unittest discover -s tests

# Each service with the shared core tests.
test-api:
	python3 -m unittest tests.test_core tests.test_api

test-worker:
	python3 -m unittest tests.test_core tests.test_worker

docs:
	python3 tools/build_docs.py

# The release tarball that the image and the servers use.
dist:
	mkdir -p dist
	tar --exclude=__pycache__ -czf dist/quayside-$(VERSION).tar.gz quayside deploy scripts

image:
	docker build --build-arg VERSION=$(VERSION) -t quayside:$(VERSION) .
