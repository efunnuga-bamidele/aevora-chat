PY ?= python3

.PHONY: install lint format typecheck test check run appimage clean

install:            ## install Aevora Chat and the dev tools (editable)
	$(PY) -m pip install -e ".[dev]"

lint:               ## ruff lint + format check
	ruff check src tests
	ruff format --check src tests

format:             ## auto-format
	ruff format src tests
	ruff check --fix src tests

typecheck:          ## mypy (strict)
	mypy

test:               ## unit + GUI tests (offscreen; never contacts WhatsApp)
	QT_QPA_PLATFORM=$${QT_QPA_PLATFORM:-offscreen} AEVORA_CHAT_START_URL=about:blank $(PY) -m pytest -q

check: lint typecheck test

run:                ## open the app window
	$(PY) -m aevora_chat

appimage:           ## build dist/AevoraChat-<version>-x86_64.AppImage
	./scripts/build_appimage.sh

clean:
	rm -rf build dist packaging/appimage/AppDir .pytest_cache .mypy_cache .ruff_cache
