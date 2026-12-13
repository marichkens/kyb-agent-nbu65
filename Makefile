.PHONY: install test lint samples samples-today api ui eval eval-llm memo flow-page

install:
	python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt

test:
	.venv/bin/pytest -q

lint:
	.venv/bin/ruff check .

samples:
	.venv/bin/python -m samples.generator.generate --base-date 2026-12-09

samples-today:
	.venv/bin/python -m samples.generator.generate

api:
	.venv/bin/uvicorn app.api:app --reload --port 8000

ui:
	.venv/bin/streamlit run ui/streamlit_app.py

eval:
	.venv/bin/python -m tests.eval.run_eval --extractor parser

flow-page:
	.venv/bin/python scripts/build_flow_page.py

eval-llm:
	.venv/bin/python -m tests.eval.run_eval --extractor llm

memo:
	.venv/bin/python scripts/md2pdf.py docs/MEMO.md docs/MEMO.pdf
