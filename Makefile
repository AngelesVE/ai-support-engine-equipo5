VENV ?= .venv
PYTHON ?= $(VENV)/bin/python
APP_HOST ?= 0.0.0.0
APP_PORT ?= 8000
CDRL_MANIFEST ?= docs/cdrl_m12.json
CDRL_ARTIFACT ?= artifacts/cdrl_verification_m12.json
FORCE_INSTALL ?= 0

.PHONY: setup verify verify-strict run compose-up compose-down rehearsal

setup:
	@if [ ! -x "$(PYTHON)" ]; then \
		python3 -m venv "$(VENV)"; \
		"$(PYTHON)" -m pip install --upgrade pip; \
		"$(PYTHON)" -m pip install -r requirements.txt; \
	elif [ "$(FORCE_INSTALL)" = "1" ] || ! "$(PYTHON)" -c "import fastapi, uvicorn, pydantic, pytest, httpx, dotenv, ollama" 2>/dev/null; then \
		"$(PYTHON)" -m pip install -r requirements.txt; \
	else \
		echo "Entorno $(VENV) listo con las dependencias requeridas."; \
	fi
	@test -f .env || cp .env.example .env
	@mkdir -p artifacts evidence

verify:
	"$(PYTHON)" -m pytest -v
	"$(PYTHON)" scripts/verify_cdrl.py --manifest "$(CDRL_MANIFEST)" --output "$(CDRL_ARTIFACT)"

verify-strict:
	"$(PYTHON)" -m pytest -v
	"$(PYTHON)" scripts/verify_cdrl.py --manifest "$(CDRL_MANIFEST)" --output "$(CDRL_ARTIFACT)" --strict

run:
	"$(PYTHON)" -m uvicorn app.main:app --host "$(APP_HOST)" --port "$(APP_PORT)"

compose-up:
	docker compose up -d --build

compose-down:
	docker compose down

rehearsal:
	@if [ -f scripts/ensayo_operativo_m12.py ]; then \
		"$(PYTHON)" scripts/ensayo_operativo_m12.py; \
	else \
		echo "scripts/ensayo_operativo_m12.py pendiente de Parte 2 (rama-angeles)."; \
		exit 1; \
	fi
