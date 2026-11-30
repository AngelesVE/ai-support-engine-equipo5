# Evidencia final — Semana 13 M12 (Parte 3, David)

- **Autor:** David Vázquez (`DazjoVaztru`)
- **Rama:** `rama-david`
- **Requisitos de esta parte:** `REQ-07` (runbook) y `REQ-08` (informe y evidencia semanal)
- **Catálogo:** `CDRL-AI-SUPPORT-M12` (`docs/cdrl_m12.json`)

## Entregables de la Parte 3

1. `docs/runbook_m12.md`: diagnóstico rápido (`GET /health`, logs, Docker/Uvicorn, Ollama), recuperación ante `503`, timeout y caída, y rollback (`git revert` o volver a un tag/SHA).
2. `docs/informe_m12.md`: trazabilidad `REQ-01`..`REQ-08` ↔ pruebas ↔ evidencias, p95, fallos observados y límites.
3. `tests/test_trazabilidad_runbook_m12.py`: `test_runbook_completo` y `test_informe_enlaza_requisitos_y_pruebas` (los dos que pide el catálogo) y `test_readme_guia_rapida_y_enlaces` (extra, para el README).
4. `README.md`: guía rápida `make setup && make verify && make run` y enlaces a `docs/` y `artifacts/`.
5. Este archivo.

## Comando ejecutado

En Windows sin `make`, ejecutando los mismos pasos que define `make verify-strict`:

```powershell
.venv\Scripts\python -m pytest -v
.venv\Scripts\python scripts/verify_cdrl.py --manifest docs/cdrl_m12.json --output artifacts/cdrl_verification_m12.json --strict
```

(En Linux/macOS equivale a `make verify-strict`: corre `pytest -v` y luego `scripts/verify_cdrl.py --strict`, que exige los 8 requisitos completos.)

## Resultado observado

Pruebas:

```
70 passed, 1 warning
```

70 = 67 que ya había tras las partes 1 y 2 + 3 de esta parte. La advertencia es de `starlette.testclient` por usar `httpx` (deprecación de la librería, no de este proyecto).

Verificador CDRL (última línea de la salida):

```
CDRL=CDRL-AI-SUPPORT-M12 status=PASS passed=8/8 pending=0 failed=0 security=PASS
```

Estado en `artifacts/cdrl_verification_m12.json`:

| Campo | Valor |
|---|---|
| `overall_status` | `PASS` |
| `strict_mode` | `true` |
| `summary` | 8 de 8 requisitos en `PASS`, 0 pendientes, 0 fallidos |
| `security_hygiene.status` | `PASS` (0 hallazgos) |

| Requisito | Estado |
|---|---|
| `REQ-01` entorno reproducible | `PASS` |
| `REQ-02` catálogo CDRL y verificador | `PASS` |
| `REQ-03` fixtures y casos de prueba | `PASS` |
| `REQ-04` seguridad e higiene | `PASS` |
| `REQ-05` ensayo de carga y p95 | `PASS` |
| `REQ-06` fallo, recuperación y seguridad bajo carga | `PASS` |
| `REQ-07` runbook | `PASS` |
| `REQ-08` informe y evidencia semanal | `PASS` |

## Dato clave del ensayo (de `artifacts/ensayo_operativo_m12.json`)

p95 = **77.006 ms** con 300 solicitudes y 0 errores, en proceso y con el motor generativo simulado. Detalle y alcance en `docs/informe_m12.md`.

## Condiciones de esta corrida y límites

- Esta corrida se ejecutó dentro del clon real del repositorio en la rama `rama-david` (Windows, Python 3.12.10, `.venv`), por lo que `artifacts/cdrl_verification_m12.json` registra la rama y el `commit_sha` base de la verificación (`d6ba6c879dd4c496e203d6f57dbc843043d2a6c5`), con 43 archivos escaneados y 0 hallazgos.
- El SHA del commit final en `main` y el tag semanal (`semana-13-m12`) se registran al integrar el Pull Request y volver a ejecutar `make verify-strict` en `main` (o los dos comandos equivalentes en Windows).
- No se ejecutó Docker Compose ni Ollama real en esta parte. Los procedimientos de Docker y Ollama del runbook están escritos a partir de los archivos del repositorio y **no se ejecutaron**.
- `PASS` en el verificador significa que existen los entregables y las funciones de prueba citadas, y que `pytest` pasó en la misma corrida; no significa que el sistema haya sido probado en producción ni con un modelo real. Límites completos en la sección 5 de `docs/informe_m12.md`.
- `artifacts/ensayo_operativo_m12.json` es el de la Parte 2 (Ángeles, Windows, Python 3.14.5); no se regeneró en esta parte.
