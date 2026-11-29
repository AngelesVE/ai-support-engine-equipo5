# Reparto del Equipo 5 — Hito Semana 13 M12 (CDRL y Ensayo Operativo)

Este documento organiza el trabajo en **3 partes secuenciales sin solapamiento de archivos**, respetando el orden acordado del equipo (**1. Rubén → 2. Ángeles → 3. David**) y la regla del repositorio de trabajar cada integrante en su propia rama e integrar hacia `main` mediante Pull Request.

## Resumen del reparto

| Orden | Integrante | Rama | Requisitos CDRL | Responsabilidad principal |
|---|---|---|---|---|
| 1 | Rubén Carrera (`RubenCH000`) | `rama-ruben` | `REQ-01` .. `REQ-04` | Base reproducible (`Makefile`, Docker Compose, env), catálogo CDRL (`docs/cdrl_m12.json`), verificador + escáner de secretos (`scripts/verify_cdrl.py`), fixtures sintéticos (`data/fixtures_m12.json`), pruebas (`tests/test_cdrl_m12.py`), ADR y evidencia de Parte 1. |
| 2 | María de los Ángeles Vázquez (`AngelesVE`) | `rama-angeles` | `REQ-05` .. `REQ-06` | Script de ensayo operativo (`scripts/ensayo_operativo_m12.py`) con carga sintética, medición de latencia (`p50`, `p95`, `p99`), inyección de fallo `503` y recuperación, pruebas (`tests/test_ensayo_operativo_m12.py`), salida en `artifacts/ensayo_operativo_m12.json` y evidencia de Parte 2. |
| 3 | David Vázquez (`DazjoVaztru`) | `rama-david` | `REQ-07` .. `REQ-08` | Runbook operativo (`docs/runbook_m12.md` con diagnóstico, recuperación y rollback), informe final (`docs/informe_m12.md` enlazando `REQ-*` ↔ pruebas, `p95`, fallos y límites honestos), pruebas (`tests/test_trazabilidad_runbook_m12.py`), actualización de `README.md`, evidencia final (`evidence/m12_semana13.md`) y validación con `make verify-strict`. |

## Propiedad de archivos por parte (evitar conflictos de merge)

### Parte 1 — Rubén (`rama-ruben`) [Completada en esta rama]
- `Makefile`, `.env.example`, `.gitignore`, `.dockerignore`, `Dockerfile`, `docker-compose.yml`
- `docs/cdrl_m12.json`, `docs/adr-001-cdrl-m12.md`, `docs/reparto_m12.md`
- `scripts/verify_cdrl.py`
- `data/fixtures_m12.json`
- `tests/test_cdrl_m12.py`
- `artifacts/cdrl_verification_m12.json`
- `evidence/m12_parte1_ruben.md`

### Parte 2 — Ángeles (`rama-angeles`) [Pendiente para Ángeles]
Antes de iniciar, hacer merge de `main` (una vez integrado el PR de `rama-ruben`) en `rama-angeles`:
- `scripts/ensayo_operativo_m12.py`: ejecutar escenario de carga sintética contra la API (in-process o URL configurable por env/CLI), medir `p50`, `p95`, `p99` y tasa de errores, simular fallo declarado (`503`) + recuperación (`200`), verificar seguridad sin fugas y generar `artifacts/ensayo_operativo_m12.json`.
- `tests/test_ensayo_operativo_m12.py`: debe definir al menos las funciones esperadas por `docs/cdrl_m12.json`:
  - `test_ensayo_carga_y_p95`
  - `test_ensayo_fallo_y_recuperacion`
  - `test_ensayo_seguridad_sin_fugas`
- `artifacts/ensayo_operativo_m12.json`: artefacto machine-readable generado por el ensayo.
- `evidence/m12_parte2_angeles.md`: registro de ejecución real (Docker Compose y/o AWS Academy Learner Lab si está habilitado), salida de `make verify` y métricas observadas.

### Parte 3 — David (`rama-david`) [Pendiente para David]
Antes de iniciar, hacer merge de `main` (con los PRs de Rubén y Ángeles ya integrados) en `rama-david`:
- `docs/runbook_m12.md`: diagnóstico rápido (`GET /health`, logs, Docker/Uvicorn, Ollama), recuperación ante `503`/timeout/caída y procedimiento de **rollback** (`git revert` o despliegue de tag/SHA anterior).
- `docs/informe_m12.md`: tabla de trazabilidad `REQ-01`..`REQ-08` ↔ pruebas ↔ evidencias, reporte de `p95`, fallos observados y límites declarados sin exagerar conclusiones.
- `tests/test_trazabilidad_runbook_m12.py`: debe definir al menos las funciones esperadas por `docs/cdrl_m12.json`:
  - `test_runbook_completo`
  - `test_informe_enlaza_requisitos_y_pruebas`
- `README.md`: actualizar guía rápida con `make setup && make verify && make run` y enlaces a `docs/` y `artifacts/`.
- `evidence/m12_semana13.md`: evidencia consolidada final tras ejecutar `make verify-strict` (debe reportar `overall_status: "PASS"` en los 8 requisitos).

## Checklist de cierre para Classroom (cuando las 3 partes estén en `main`)
1. Ejecutar `make setup && make verify-strict` en `main`.
2. Confirmar que `artifacts/cdrl_verification_m12.json` reporta `overall_status = "PASS"` y `security_hygiene.status = "PASS"`.
3. Crear y subir el tag semanal (por ejemplo `git tag -a semana-13-m12 -m "Hito semana 13 M12"` y `git push origin semana-13-m12`).
4. Entregar en Classroom: URL del repositorio, tag semanal, SHA exacto del commit en `main`, salida de `make verify` / `make verify-strict` y archivo `evidence/m12_semana13.md`.
