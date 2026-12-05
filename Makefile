PY ?= .venv/bin/python
SYN := data/synthetic

.PHONY: install test synthetic eval reproduce api e2e

install:            ## create .venv with runtime + eval/test dependencies
	python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt

test:               ## unit + integration tests (synthetic videos, about 1 minute)
	$(PY) -m pytest -q

synthetic:          ## whole evaluation on synthetic videos: checks the code, NOT clinical evidence
	$(PY) eval/make_synthetic_dataset.py --out $(SYN)
	$(PY) eval/extract.py --labels $(SYN)/labels.csv --raw $(SYN)/raw --signals $(SYN)/signals
	$(PY) eval/tune.py --labels $(SYN)/labels.csv --signals $(SYN)/signals --out results/synthetic/tuned.yaml
	$(PY) eval/evaluate.py --labels $(SYN)/labels.csv --signals $(SYN)/signals \
		--config results/synthetic/tuned.yaml --out results/synthetic --synthetic

eval:               ## real evaluation: private data/raw videos -> data/signals -> results/real
	$(PY) eval/extract.py
	$(MAKE) reproduce

reproduce:          ## rerun tuning + evaluation from the published data/signals (no videos needed)
	$(PY) eval/tune.py --out configs/tuned.yaml
	$(PY) eval/evaluate.py --config configs/tuned.yaml --out results/real

api:                ## run the backend API on http://127.0.0.1:8000 (docs at /docs)
	$(PY) -m uvicorn tachycam.api:app --host 127.0.0.1 --port 8000

e2e:                ## browser tests of the frontend (Playwright + system Chrome, deps only in tests/e2e)
	cd tests/e2e && PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1 npm install --no-audit --no-fund --silent && PY=$(abspath $(PY)) node ui.e2e.mjs
