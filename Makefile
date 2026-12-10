.PHONY: install test lint run demo fixtures check
install:   ## one-time setup
	pip install -r requirements.txt
test:      ## all tests (must pass before every push)
	python -m pytest -q
lint:
	ruff check .
check: lint test   ## what CI runs
run:       ## live dashboard (uses real AI if keys are in .env)
	streamlit run main.py
demo:      ## offline-safe dashboard: never calls external AI
	FORCE_MOCK_AI=true streamlit run main.py
fixtures:  ## regenerate fixtures/*.json after a contract change
	python scripts/export_fixtures.py
