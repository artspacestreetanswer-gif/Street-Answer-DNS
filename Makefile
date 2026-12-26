.PHONY: run test check backup
run:
	python -m saa_domain
test:
	python -m unittest discover -s tests -v
check:
	python -m compileall -q saa_domain tests
backup:
	python scripts/backup.py
