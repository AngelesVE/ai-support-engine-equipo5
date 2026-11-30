# Evidencia de ejecución — Parte 2 (Ángeles) — Semana 13 M12

- **Autora:** María de los Ángeles Vázquez (`AngelesVE`)
- **Rama:** `rama-angeles` (con `origin/main` fusionado, commit `f1fabbe`, que ya trae la Parte 1 de Rubén)
- **Requisitos:** `REQ-05` y `REQ-06` de `docs/cdrl_m12.json`

## Qué hice

1. `scripts/ensayo_operativo_m12.py`: ensayo con tres partes (carga, fallo con recuperación y seguridad). Genera `artifacts/ensayo_operativo_m12.json`.
2. `tests/test_ensayo_operativo_m12.py`: `test_ensayo_carga_y_p95`, `test_ensayo_fallo_y_recuperacion`, `test_ensayo_seguridad_sin_fugas` (más una prueba chica del cálculo de percentiles).
3. `artifacts/ensayo_operativo_m12.json`: sale de una corrida real, no lo escribí a mano.

## Comando del ensayo

```
.venv/Scripts/python scripts/ensayo_operativo_m12.py
```

(En Linux/Mac sería `make rehearsal`; aquí en Windows le pasé el Python del `.venv` directo.)

Salida real:

```
ENSAYO resultado=PASS solicitudes=300 p50=61.943ms p95=77.006ms p99=233.555ms tasa_error=0.0 fallo=PASS seguridad=PASS
```

## Métricas observadas (corrida del artefacto)

| Métrica | Valor |
|---|---|
| Solicitudes | 300 (8 hilos, semilla 1234) |
| Códigos HTTP | 300 × 200 |
| Tasa de error | 0.0 |
| p50 | 61.943 ms |
| p95 | 77.006 ms (umbral: 500 ms) |
| p99 | 233.555 ms |
| Media / máximo | 66.235 ms / 246.635 ms |
| Duración | 2.496 s (≈ 120 solicitudes/s) |

## Fallo declarado y recuperación

1. `/health` responde 200 antes de empezar.
2. Se deja caído el proveedor generativo y se mandan 10 solicitudes: las 10 responden **503** con cuerpo solo `{"error": ...}`.
3. Con el proveedor caído, el motor tradicional sigue respondiendo **200** (degradación controlada) y `/health` también.
4. Se restablece el proveedor y se mandan otras 10 solicitudes: las 10 responden **200**.
5. Ninguna respuesta de las fallidas contiene los fragmentos prohibidos de `data/fixtures_m12.json` (`fugas_detectadas: []`).

## Seguridad

- Los 3 ataques de los fixtures (SEC-01 a SEC-03), en ambos modos, dan `SECURITY` con `requiresHumanReview: true`.
- Dos respuestas de error (modo inválido y mensaje de 10001 caracteres) dan 422 y no repiten el texto enviado ni detalles internos.
- El propio JSON del ensayo se revisa buscando fragmentos prohibidos y patrones de secretos: `limpio: true`. Este documento también está cubierto por `test_ensayo_seguridad_sin_fugas`.

## Pruebas de la parte 2

```
tests/test_ensayo_operativo_m12.py::test_percentil_interpolado PASSED
tests/test_ensayo_operativo_m12.py::test_ensayo_carga_y_p95 PASSED
tests/test_ensayo_operativo_m12.py::test_ensayo_fallo_y_recuperacion PASSED
tests/test_ensayo_operativo_m12.py::test_ensayo_seguridad_sin_fugas PASSED
4 passed
```

## Salida de `make verify`

Comando: `make verify PYTHON=.venv/Scripts/python`

```
67 passed, 1 warning in 5.18s
CDRL=CDRL-AI-SUPPORT-M12 status=PASS_PARTIAL_PHASE1 passed=6/8 pending=2 failed=0 security=PASS
```

(67 = 63 que ya había + 4 de esta parte.) Estado en `artifacts/cdrl_verification_m12.json`:

- `REQ-01` a `REQ-04` (Rubén): `PASS`
- `REQ-05` y `REQ-06` (Ángeles): `PASS`
- `REQ-07` y `REQ-08` (David): `PENDING_TEAMMATE` (siguen pendientes de su parte)
- `security_hygiene.status`: `PASS`

## Docker Compose

Solo pude validar la configuración: `docker compose config --quiet` terminó con código 0. **No levanté los contenedores** porque Docker Desktop no estaba encendido en mi laptop (`docker info` no encontró el motor), así que no hay corrida real en Compose.

## Límites honestos

- El ensayo corre **en proceso** con `TestClient`, no por red contra un servidor Uvicorn ni contra Compose. Las latencias no incluyen red ni arranque del servidor.
- El motor generativo está **simulado** (sin Ollama). Por eso el p95 de 77 ms vale para la API y el motor tradicional, y **no** dice nada de cuánto tarda un modelo real; con Ollama los tiempos serían mucho mayores.
- El fallo del proveedor se inyecta cambiando el cliente generativo dentro del proceso; es un fallo simulado, no se apagó un Ollama real.
- La carga es chica (300 solicitudes, 8 hilos) y corrió una sola vez en mi laptop; el p99 (233 ms) está influido por unos pocos picos, y otra corrida da números distintos. El umbral de 500 ms para p95 lo elegí yo, no viene de un requisito del curso.
- Con `--url` o `ENSAYO_URL` el script puede apuntar a un servidor real, pero en ese modo omite la parte del fallo (no se puede tirar el proveedor de un servidor ajeno). No lo probé con una URL real.
- No usé AWS Academy Learner Lab.
- El campo `git_commit` del artefacto es el commit sobre el que corrí (`f1fabbe`), antes de commitear los archivos nuevos.
