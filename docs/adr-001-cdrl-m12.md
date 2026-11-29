# ADR-001: Integración CDRL y base reproducible para ensayo operativo (Semana 13 M12)

- **Estado:** Aceptado (Parte 1 — `rama-ruben`)
- **Fecha:** 2026-11-29
- **Autor técnico:** Rubén Carrera (`RubenCH000`)
- **Rama:** `rama-ruben` (sobre `origin/main` en `d8f31ea`)

## Contexto

El repositorio `ai-support-engine-equipo5` cuenta con dos motores (`traditional` y `generative`) y una API FastAPI (`/api/analyze`, `/health`) con un contrato común validado por Pydantic. Para el hito de Semana 13 M12 se requiere:

1. Integrar un esquema **CDRL** (*Contract Data Requirements List*) con trazabilidad entre requisitos, entregables y pruebas.
2. Mantener un flujo reproducible `make setup && make verify && make run` configurable por variables de entorno, compatible con **AWS Academy Learner Lab** y con **Docker Compose** como respaldo local.
3. Ejecutar un ensayo operativo con carga (`p95`), fallo declarado, recuperación, seguridad y comunicación honesta de límites, repartido en 3 partes entre los integrantes del equipo (Rubén, Ángeles y David).

## Decisión

1. **CDRL como manifiesto verificable + reporte machine-readable:**
   - Se define `docs/cdrl_m12.json` con los requisitos `REQ-01` a `REQ-08`, asignados por integrante (`Rubén` → `Ángeles` → `David`), rama, entregables y pruebas exactas.
   - Se implementa `scripts/verify_cdrl.py`, que valida la existencia de entregables y pruebas, ejecuta un escáner de higiene de secretos/credenciales (incluyendo `.env` fuera de Git) y produce `artifacts/cdrl_verification_m12.json`.
   - En modo por defecto (`make verify`), los requisitos aún pendientes de los otros integrantes se reportan como `PENDING_TEAMMATE` sin romper la verificación de la Parte 1; en integración final se usa `make verify-strict` (`--strict`) para exigir `PASS` en los 8 requisitos.

2. **Entorno reproducible por variables de entorno y contenedores:**
   - Se añade `Makefile` con `setup`, `verify`, `verify-strict`, `run`, `compose-up`, `compose-down` y `rehearsal`.
   - Se proveen `Dockerfile` (usuario no-root y `HEALTHCHECK`) y `docker-compose.yml` con servicio `api` por defecto y perfil opcional `generative` para `ollama`.
   - Toda la configuración sensible o dependiente de entorno se externaliza mediante variables en `.env.example` (`OLLAMA_HOST`, `OLLAMA_MODEL`, `OLLAMA_TIMEOUT`, `APP_HOST`, `APP_PORT`, `DEPLOY_TARGET`, `AWS_REGION`, `CDRL_MANIFEST_PATH`).

3. **Fixtures sintéticos y pruebas deterministas sin secretos:**
   - Se crea `data/fixtures_m12.json` 100 % sintético y `tests/test_cdrl_m12.py` cubriendo caso normal, dos casos límite (`10000`/`10001` caracteres y variantes Unicode/reintento JSON), fallo declarado (`503` con degradación al motor tradicional y recuperación a `200`), seguridad (prompt injection sin fuga de detalles) e higiene de repositorio.

## Alternativas consideradas

- **Documentar la matriz CDRL únicamente en Markdown estático:** descartado porque no genera salida machine-readable en `artifacts/` ni falla automáticamente si falta un entregable o prueba.
- **Integrar las 3 partes en una sola rama:** descartado para respetar el trabajo paralelo por rama (`rama-ruben`, `rama-angeles`, `rama-david`), conservar la autoría individual en Git y evitar conflictos de merge al separar archivos nuevos por fase.

## Consecuencias y límites declarados

- **Positivas:** un tercero puede reproducir la preparación y verificación desde cero sin credenciales ni dependencia obligatoria de un servidor Ollama activo durante `pytest`.
- **Límites honestos:**
  - En esta Parte 1 no se ejecuta ni se reporta aún la prueba de carga con percentiles `p95` ni el runbook operativo completo; esos entregables corresponden a la Parte 2 (`rama-angeles`) y Parte 3 (`rama-david`).
  - El despliegue en **AWS Academy Learner Lab** requiere una sesión temporal activa iniciada por el equipo y no se asume disponible de forma permanente en CI local, por lo que **Docker Compose** actúa como respaldo reproducible.
  - El servicio `ollama` bajo el perfil `generative` requiere descarga previa del modelo `qwen2.5:3b` y memoria suficiente; si no está activo, la API responde `503` en modo `generative` y mantiene operativo el modo `traditional`.
