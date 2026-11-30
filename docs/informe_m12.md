# Informe final — Hito Semana 13, M12 (CDRL y ensayo operativo)

- **Proyecto:** AI Support Engine — Equipo 5
- **Catálogo:** `CDRL-AI-SUPPORT-M12` (`docs/cdrl_m12.json`)
- **Partes:** 1 Rubén (`REQ-01`..`REQ-04`), 2 Ángeles (`REQ-05`..`REQ-06`), 3 David (`REQ-07`..`REQ-08`)
- **Cubre:** `REQ-08`. Evidencia final de la corrida: [`evidence/m12_semana13.md`](../evidence/m12_semana13.md)

## 1. Resumen

El catálogo CDRL define 8 requisitos y cada uno tiene entregables y pruebas automatizadas. Con `make verify-strict` los 8 quedan en `PASS` y el escaneo de higiene de seguridad también (ver la evidencia final). En el ensayo de carga **en proceso**, con el motor generativo **simulado**, el p95 fue de **77.006 ms** (umbral del equipo: 500 ms) y no hubo errores en 300 solicitudes.

Este resultado dice que la API, el contrato, el motor tradicional y el manejo de errores se comportan como se diseñó en las condiciones probadas. **No** dice cuánto tarda el modelo real de Ollama ni cómo se comporta el sistema desplegado en Docker o en la nube (sección 5).

## 2. Trazabilidad requisitos ↔ pruebas ↔ evidencias

Cada fila cita las pruebas tal como están en `docs/cdrl_m12.json`; el verificador `scripts/verify_cdrl.py` comprueba que existan, y `tests/test_trazabilidad_runbook_m12.py` comprueba que este informe las cite.

| REQ | Requisito | Pruebas | Evidencias / entregables |
|---|---|---|---|
| REQ-01 | Entorno reproducible, variables de entorno y respaldo Docker Compose | `tests/test_cdrl_m12.py::test_reproducibilidad_makefile_docker_y_env` | `Makefile`, `.env.example`, `.gitignore`, `.dockerignore`, `Dockerfile`, `docker-compose.yml`; [`evidence/m12_parte1_ruben.md`](../evidence/m12_parte1_ruben.md) |
| REQ-02 | Catálogo CDRL y verificación machine-readable | `tests/test_cdrl_m12.py::test_cdrl_manifiesto_y_verificador_machine_readable` | `docs/cdrl_m12.json`, `scripts/verify_cdrl.py`, [`artifacts/cdrl_verification_m12.json`](../artifacts/cdrl_verification_m12.json) |
| REQ-03 | Fixtures sintéticos; caso normal, casos límite y fallo declarado | `tests/test_cdrl_m12.py::test_caso_normal_api_y_contrato`, `tests/test_cdrl_m12.py::test_caso_limite_longitud_maxima_10000_y_exceso_10001`, `tests/test_cdrl_m12.py::test_caso_limite_unicode_ambiguo_y_reintento_generativo`, `tests/test_cdrl_m12.py::test_fallo_declarado_proveedor_caido_503_y_recuperacion` | `data/fixtures_m12.json`, `tests/test_cdrl_m12.py`, `docs/adr-001-cdrl-m12.md`, `docs/reparto_m12.md`, `evidence/m12_parte1_ruben.md` |
| REQ-04 | Seguridad, prompt injection e higiene sin secretos | `tests/test_cdrl_m12.py::test_seguridad_inyeccion_y_no_fuga_en_errores`, `tests/test_cdrl_m12.py::test_higiene_sin_secretos_en_repo` | `.env.example`, `.gitignore`, `scripts/verify_cdrl.py`; campo `security_hygiene` de `artifacts/cdrl_verification_m12.json` |
| REQ-05 | Ensayo operativo bajo carga con p95 | `tests/test_ensayo_operativo_m12.py::test_ensayo_carga_y_p95` | `scripts/ensayo_operativo_m12.py`, [`artifacts/ensayo_operativo_m12.json`](../artifacts/ensayo_operativo_m12.json) |
| REQ-06 | Fallo declarado, recuperación y seguridad bajo carga | `tests/test_ensayo_operativo_m12.py::test_ensayo_fallo_y_recuperacion`, `tests/test_ensayo_operativo_m12.py::test_ensayo_seguridad_sin_fugas` | `scripts/ensayo_operativo_m12.py`, `artifacts/ensayo_operativo_m12.json`, [`evidence/m12_parte2_angeles.md`](../evidence/m12_parte2_angeles.md) |
| REQ-07 | Runbook con diagnóstico, recuperación y rollback | `tests/test_trazabilidad_runbook_m12.py::test_runbook_completo` | [`docs/runbook_m12.md`](runbook_m12.md) |
| REQ-08 | Informe final con trazabilidad, p95, límites y evidencia semanal | `tests/test_trazabilidad_runbook_m12.py::test_informe_enlaza_requisitos_y_pruebas` | `docs/informe_m12.md` (este documento), `evidence/m12_semana13.md` |

Qué significa "PASS" aquí: que los entregables existen y que las funciones de prueba citadas existen en el repositorio (lo verifica `verify_cdrl.py`), y que la suite completa de `pytest` pasa en la misma corrida. El verificador por sí solo no ejecuta las pruebas; por eso `make verify-strict` corre `pytest` primero.

## 3. Latencia (p95)

Fuente: [`artifacts/ensayo_operativo_m12.json`](../artifacts/ensayo_operativo_m12.json), generado por `scripts/ensayo_operativo_m12.py` (`make rehearsal`).

| Parámetro | Valor |
|---|---|
| Solicitudes / hilos / semilla | 300 / 8 / 1234 |
| Códigos HTTP | 300 × `200` |
| Tasa de error | 0.0 |
| p50 | 61.943 ms |
| **p95** | **77.006 ms** (umbral del equipo: 500 ms) |
| p99 | 233.555 ms |
| Media / máximo | 66.235 ms / 246.635 ms |
| Rendimiento | ≈ 120.2 solicitudes/s (2.496 s) |

Cómo leerlo:

- El umbral de 500 ms lo fijó el equipo en el script; **no viene de un requisito del curso ni de un acuerdo de nivel de servicio real**.
- Los números salen de **una sola corrida** (Python 3.14.5, Windows). Otra corrida dará valores distintos; no se calculó variabilidad entre corridas.
- p99 y máximo son unas 3 veces el p95, es decir, hay picos aislados. Con 300 muestras, el p99 depende de solo ~3 solicitudes y no es una cifra estable.
- Las latencias miden la aplicación llamada **en proceso** (`TestClient`): no incluyen red, arranque de Uvicorn ni contenedor.

## 4. Fallos observados

Los fallos que aparecen en esta lista son los que se **observaron en las corridas registradas**; los marcados como inyectados se provocaron a propósito.

| # | Observación | Origen | Resultado |
|---|---|---|---|
| 1 | Proveedor generativo caído: 10 de 10 solicitudes devolvieron `503` con cuerpo solo `{"error": ...}` | **Inyectado** (cliente simulado) en el ensayo | Esperado. Sin fragmentos prohibidos en las respuestas |
| 2 | Durante ese fallo, el motor tradicional y `/health` siguieron en `200` | Observado en el mismo ensayo | Degradación controlada, como se diseñó |
| 3 | Tras restablecer el proveedor simulado: 10 de 10 solicitudes en `200` | Observado | Recuperación confirmada **en el simulacro** |
| 4 | Entradas inválidas (modo desconocido, mensaje de 10 001 caracteres): `422` sin repetir el texto enviado | Probado a propósito | Esperado |
| 5 | Picos de latencia: p99 233.555 ms y máximo 246.635 ms frente a p95 de 77.006 ms | Observado en la carga | Sin error asociado; causa no investigada |

No se observaron respuestas `500` ni `502` en las corridas registradas, ni errores en las 300 solicitudes de carga.

Hallazgos de lectura de código/configuración (no ocurrieron en pruebas, quedan como riesgos documentados en el [runbook](runbook_m12.md)):

- `GET /health` solo informa qué motores se cargaron; **no verifica que Ollama esté accesible**, así que puede responder `200` con el modo generativo inservible.
- `make setup` copia `.env.example` a `.env`, que fija `OLLAMA_HOST=http://localhost:11434`; `docker-compose.yml` solo usa `http://ollama:11434` si esa variable no está definida, por lo que dentro de Compose podría apuntar al propio contenedor de la API. No se probó con Docker.

## 5. Límites declarados

1. **Ejecución en proceso, no por red.** El ensayo usa `TestClient` de FastAPI. No se midió contra Uvicorn por red ni contra Docker Compose. El script admite `--url`/`ENSAYO_URL`, pero en ese modo omite el fallo y **no se probó con una URL real**.
2. **Motor generativo simulado.** En el ensayo y en `pytest` el cliente de Ollama está **simulado**; el p95 de 77 ms vale para la API y el motor tradicional y **no** estima la latencia de `qwen2.5:3b`, que con un modelo real sería mucho mayor. No se registró ninguna corrida con Ollama real en esta entrega.
3. **Fallo simulado.** El "proveedor caído" es un cliente sustituido dentro del proceso; no se apagó un Ollama real, y por tanto la recuperación de un Ollama real que se vuelve a encender **no está probada**.
4. **Docker no ejecutado.** Rubén y Ángeles solo validaron `docker compose config` (código de salida 0); no se levantaron contenedores. Los pasos de Docker del runbook se escribieron a partir de los archivos del repositorio y **no se ejecutaron**.
5. **Carga pequeña y única.** 300 solicitudes, 8 hilos, una corrida; sin pruebas de resistencia prolongada, picos de tráfico ni concurrencia alta.
6. **Alcance de la seguridad.** Se probaron 3 ataques sintéticos en ambos modos y dos entradas inválidas. El escaneo de secretos usa 4 patrones (clave de AWS, token de GitHub, llave privada PEM, cadenas de conexión con credenciales); no sustituye una auditoría ni detecta cualquier tipo de secreto.
7. **Entornos no cubiertos.** AWS Academy Learner Lab no se usó. No hay pruebas de despliegue, de permisos ni de red en la nube.
8. **Trazabilidad por existencia.** El verificador CDRL comprueba que los archivos y funciones de prueba existan; que cada prueba pase lo garantiza la corrida de `pytest` que lo precede, no el verificador.
9. **Rollback no ensayado.** El procedimiento del runbook (`git revert`, volver a un tag o SHA) es el estándar de Git, pero no se practicó un rollback real en este hito.

## 6. Qué reproducir

```bash
make setup && make verify-strict    # pytest completo + verificador CDRL estricto
make rehearsal                      # regenera artifacts/ensayo_operativo_m12.json
```

Al regenerar el ensayo cambian las latencias y la fecha; si se regenera, hay que actualizar la sección 3 (la prueba `test_informe_enlaza_requisitos_y_pruebas` avisa si el p95 del informe deja de coincidir con el artefacto).
