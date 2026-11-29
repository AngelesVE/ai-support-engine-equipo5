# Evidencia de ejecución — Parte 1 (Rubén) — Semana 13 M12

- **Autor técnico:** Rubén Carrera (`RubenCH000`)
- **Rama de trabajo:** `rama-ruben`
- **Commit base sincronizado desde `origin/main`:** `d8f31ea` (`Merge pull request #3 from AngelesVE/rama-angeles`)
- **Alcance de esta evidencia:** Requisitos `REQ-01` a `REQ-04` del catálogo `docs/cdrl_m12.json` (Parte 1 de 3).

## Entregables creados en `rama-ruben`

1. **Entorno reproducible y respaldo Docker Compose (`REQ-01`):** `Makefile` (`setup`, `verify`, `verify-strict`, `run`, `compose-up`, `compose-down`, `rehearsal`), `.env.example`, `.gitignore`, `.dockerignore`, `Dockerfile`, `docker-compose.yml`.
2. **Catálogo CDRL y verificador machine-readable (`REQ-02`):** `docs/cdrl_m12.json`, `scripts/verify_cdrl.py`, `artifacts/cdrl_verification_m12.json`.
3. **Fixtures sintéticos y pruebas (`REQ-03`, `REQ-04`):** `data/fixtures_m12.json`, `tests/test_cdrl_m12.py` (caso normal, 2 casos límite, fallo declarado `503` con recuperación `200`, seguridad e higiene sin secretos).
4. **Documentación técnica (`REQ-03`):** `docs/adr-001-cdrl-m12.md` y `docs/reparto_m12.md`.

## Verificaciones ejecutadas

### 1. Validación de Docker Compose
Comando: `docker compose config --quiet`  
Resultado observado: código de salida `0` (`DOCKER_COMPOSE_CONFIG=OK`).

### 2. Smoke test de `make run`
Comando: `make run APP_HOST=127.0.0.1 APP_PORT=8012`  
Resultados observados contra el servidor temporal:
- `GET /health` → HTTP `200`: `{"status":"ok","motores":["generative","traditional"]}`
- `POST /api/analyze` (`mode="traditional"`, mensaje de contraseña olvidada) → HTTP `200`:
  `{"category":"ACCESS","priority":"MEDIUM","response":"Recibimos tu problema de acceso. Usa la opción 'Olvidé mi contraseña' para restablecerla; si sigues sin poder entrar, el equipo de soporte revisará tu cuenta.","requiresHumanReview":false,"mode":"traditional"}`

### 3. Flujo `make setup && make verify`
- `make setup`: verifica/prepara `.venv`, `.env` (desde `.env.example` si no existe) y directorios `artifacts/` y `evidence/`.
- `make verify`: ejecuta `pytest -v` (63 pruebas: 55 heredadas de `main` + 8 nuevas en `tests/test_cdrl_m12.py`) y `scripts/verify_cdrl.py --manifest docs/cdrl_m12.json --output artifacts/cdrl_verification_m12.json`.
- Estado en `artifacts/cdrl_verification_m12.json`:
  - `REQ-01` .. `REQ-04` (Rubén): `PASS`
  - `REQ-05` .. `REQ-06` (Ángeles, `rama-angeles`): `PENDING_TEAMMATE`
  - `REQ-07` .. `REQ-08` (David, `rama-david`): `PENDING_TEAMMATE`
  - `security_hygiene.status`: `PASS` (`.env` en `.gitignore` y no rastreado en Git; 0 hallazgos de secretos)
  - `overall_status`: `PASS_PARTIAL_PHASE1`

## Límites declarados (sin exagerar conclusiones)

- Las pruebas de la API en modo `generative` dentro de `pytest` usan clientes simulados (`monkeypatch`) para no depender de un servidor Ollama activo durante verificación automatizada ni en entornos sin GPU/RAM suficiente.
- En esta Parte 1 **no se reportan métricas `p95` bajo carga ni runbook operativo**, ya que pertenecen explícitamente a la Parte 2 (`rama-angeles`, Ángeles) y Parte 3 (`rama-david`, David).
- La verificación estricta (`make verify-strict`, que exige `PASS` en los 8 requisitos) se ejecutará únicamente cuando las partes de Ángeles y David se integren en `main`.
