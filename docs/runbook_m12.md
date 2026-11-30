# Runbook operativo — AI Support Engine (M12, Semana 13)

Cubre `REQ-07`. Está pensado para quien tenga que atender la API a las 2 a. m. sin haber escrito el código: cada sección dice qué ejecutar, qué debería ver y qué hacer si no coincide.

> **Alcance.** Los comandos y códigos de respuesta de este documento salen del código del repositorio (`app/main.py`, `app/engines/generative.py`, `Makefile`, `docker-compose.yml`). Los procedimientos de Docker y Ollama **no se ejecutaron contra contenedores ni un Ollama real** al escribirlo (ver `docs/informe_m12.md`, sección de límites). Si un paso no se comporta como se describe, corrige este runbook.

## 0. Datos rápidos

| Elemento | Valor |
|---|---|
| Servicio | FastAPI servido con Uvicorn, `app.main:app` |
| Puerto por defecto | `8000` (variable `APP_PORT`) |
| Endpoints | `GET /health`, `POST /api/analyze` |
| Motor tradicional | Reglas, sin dependencias externas |
| Motor generativo | Ollama, modelo `qwen2.5:3b` (variables `OLLAMA_HOST`, `OLLAMA_MODEL`, `OLLAMA_TIMEOUT`) |
| Etiqueta del hito | `semana-13-m12` (si ya se creó, ver sección 4) |

Códigos de la API (todos los errores devuelven `{"error": "..."}` sin detalles internos):

| Código | Significado operativo |
|---|---|
| `200` | Solicitud clasificada |
| `422` | Entrada inválida: no es falla del servicio, corregir al cliente |
| `500` | Falla interna inesperada en un motor |
| `502` | El motor devolvió una salida fuera del contrato |
| `503` | Motor no disponible (Ollama caído o sin respuesta, o motor no cargado) |

## 1. Diagnóstico rápido

Sigue el orden: cada paso descarta una capa.

### 1.1 ¿Responde la API? — `GET /health`

```bash
curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:8000/health
curl -s http://127.0.0.1:8000/health
```

Esperado: `200` y `{"status":"ok","motores":["generative","traditional"]}`.

| Resultado | Interpretación | Siguiente paso |
|---|---|---|
| Sin conexión / timeout | El proceso no está corriendo o el puerto es otro | Sección 1.3 |
| `200` con ambos motores | La API y los dos módulos cargaron | Sección 1.2 si hay errores en `/api/analyze` |
| `200` con solo `["traditional"]` | El módulo generativo no se pudo importar | Sección 1.3 (logs), revisar dependencias (`ollama`) |
| `200` con lista vacía | Ningún motor cargó | Sección 1.3 (logs) |

**Limitación importante:** `/health` solo informa qué motores se **cargaron al arrancar**. **No comprueba que Ollama esté accesible.** Puede decir `ok` con `generative` en la lista y aun así fallar con `503` en `/api/analyze`. Por eso existe la sección 1.2.

### 1.2 ¿Falla un motor? — prueba directa de cada modo

```bash
# Motor tradicional (no depende de Ollama)
curl -s -w "\nHTTP %{http_code}\n" -X POST http://127.0.0.1:8000/api/analyze \
  -H "Content-Type: application/json" \
  -d '{"message": "Olvidé mi contraseña y no puedo iniciar sesión", "mode": "traditional"}'

# Motor generativo (depende de Ollama)
curl -s -w "\nHTTP %{http_code}\n" -X POST http://127.0.0.1:8000/api/analyze \
  -H "Content-Type: application/json" \
  -d '{"message": "La aplicación se cierra cuando subo una foto", "mode": "generative"}'
```

| Tradicional | Generativo | Diagnóstico |
|---|---|---|
| `200` | `200` | Sano |
| `200` | `503` | Problema con Ollama → secciones 1.4 y 2.1 |
| `503` | `503` | Los motores no cargaron → sección 1.3 |
| `500` | cualquiera | Falla interna → logs (sección 1.3) |

En PowerShell usa `curl.exe` o `Invoke-RestMethod` (ver `README.md`).

### 1.3 Logs y estado del proceso

La aplicación registra con el módulo `logging` de Python (sin datos del usuario ni detalles internos hacia el cliente; el detalle técnico queda solo en el log del servidor). Dónde verlo según cómo se levantó:

| Cómo corre | Cómo ver logs / estado |
|---|---|
| `make run` / Uvicorn en terminal | La salida de esa terminal. Busca líneas `Motor ... no disponible`, `Falla en el motor ...` o `... fuera del contrato` |
| Docker Compose | `docker compose ps` (columna de salud) y `docker compose logs --tail 100 api` |
| Salud del contenedor | `docker inspect --format '{{.State.Health.Status}}' ai-support-engine-api` (`healthy`, `unhealthy`, `starting`) |

Chequeos de proceso en el host (sin Docker):

```bash
ps aux | grep "[u]vicorn app.main:app"      # ¿hay proceso?
ss -ltnp | grep 8000                         # ¿quién escucha el puerto? (Windows: netstat -ano | findstr 8000)
```

Si el puerto está ocupado por otro proceso, arranca con otro: `make run APP_PORT=8012`.

### 1.4 Ollama (solo afecta al modo generativo)

```bash
curl -s http://localhost:11434/api/tags      # ¿responde el servidor? lista los modelos
ollama list                                   # ¿existe qwen2.5:3b?
```

| Síntoma | Causa probable | Acción |
|---|---|---|
| `curl` no conecta | Ollama apagado | `ollama serve` (o la sección 2.3 en Docker) |
| Responde pero `qwen2.5:3b` no aparece | Modelo no descargado | `ollama pull qwen2.5:3b` |
| Responde pero la API da `503` por tiempo | Modelo lento o equipo sin recursos | Sección 2.2 |

### 1.5 Configuración (`.env`)

```bash
grep -E "^(OLLAMA_|APP_)" .env
```

Comprueba que `OLLAMA_HOST` apunte donde corre Ollama. **Ojo en Docker Compose:** `docker-compose.yml` toma `OLLAMA_HOST` del `.env` del proyecto y solo usa `http://ollama:11434` si la variable no está definida. `make setup` copia `.env.example` a `.env`, y ese ejemplo trae `OLLAMA_HOST=http://localhost:11434`; dentro del contenedor `localhost` es el propio contenedor de la API, no Ollama. Si usas el perfil `generative` de Compose, define `OLLAMA_HOST=http://ollama:11434` en `.env` (esta interacción se dedujo leyendo los archivos; no se probó con Docker).

Nunca pegues el contenido de `.env` en tickets o chats: el repositorio no debe contener credenciales y `.env` está en `.gitignore`.

## 2. Recuperación

### 2.1 `503` en modo generativo (Ollama caído o sin respuesta)

La API devuelve `503` cuando el motor lanza `ConnectionError`/`TimeoutError`, o cuando el motor generativo regresa su respuesta fija de error (proveedor inaccesible). Efecto en cadena: **el modo `traditional` y `/health` siguen respondiendo `200`** (degradación controlada; así se probó en el ensayo del REQ-06, con un fallo simulado).

1. Confirma con la sección 1.2 que el tradicional responde `200`. Si es así, el servicio sigue útil parcialmente: pide a los clientes que usen `mode: "traditional"` mientras se recupera el generativo.
2. Levanta o repara Ollama (sección 1.4).
3. **No hace falta reiniciar la API**: en cuanto Ollama responde, las siguientes solicitudes generativas deberían volver a `200`. (En el ensayo la recuperación se simuló restableciendo el cliente dentro del proceso; con un Ollama real que vuelva a encender no está probado.)
4. Verifica: repite la prueba generativa de la sección 1.2 hasta ver `200`.

### 2.2 Timeout

`OLLAMA_TIMEOUT` (60 s por defecto) es el tiempo máximo de espera al modelo.

1. Revisa si Ollama está cargando el modelo (primera solicitud tras arrancar suele tardar más) o saturado: `ollama ps`.
2. Si el equipo es lento, sube `OLLAMA_TIMEOUT` en `.env` (por ejemplo `120`) y reinicia la API; el valor se lee al arrancar.
3. Si persiste, usa el modo `traditional` mientras tanto y revisa recursos (RAM/CPU) del equipo que corre Ollama.

### 2.3 Caída del servicio o del contenedor

Con Uvicorn directo:

```bash
make run                      # o: make run APP_PORT=8012
curl -s http://127.0.0.1:8000/health
```

Con Docker Compose:

```bash
docker compose ps
docker compose logs --tail 100 api
docker compose up -d --build                   # solo la API (modo tradicional + generativo hacia un Ollama externo)
docker compose --profile generative up -d      # API + contenedor de Ollama
docker compose exec ollama ollama pull qwen2.5:3b   # solo la primera vez con el volumen vacío
```

El servicio `api` tiene `restart: unless-stopped` y un `healthcheck` contra `/health`: si el contenedor aparece `unhealthy`, mira sus logs antes de reiniciar. Reinicio manual: `docker compose restart api`.

Si el arranque falla por dependencias o entorno corrupto: `make setup FORCE_INSTALL=1` y luego `make verify` (debe terminar con todas las pruebas en verde).

### 2.4 Respuesta `502` o `500`

- `502`: un motor devolvió algo que no cumple el contrato. Con el modelo generativo puede pasar de forma esporádica; reintenta una vez. Si se repite con el mismo mensaje, guarda el mensaje de entrada (sin datos personales) para analizarlo y usa el modo tradicional mientras tanto.
- `500`: falla interna inesperada. Busca `Falla en el motor ...` en el log para ver el tipo de excepción y abre un issue; no copies el cuerpo de la solicitud si contiene datos personales.

## 3. Verificación posterior a cualquier recuperación

```bash
make verify          # pytest completo + verificador CDRL
```

Debe terminar con todas las pruebas en verde y `security=PASS`. Para el cierre del hito se usa `make verify-strict` (exige los 8 requisitos en `PASS`).

## 4. Rollback

Usa el cambio **más pequeño** que devuelva el servicio a un estado conocido. Todo rollback se hace por Git, nunca editando archivos en el servidor.

### 4.1 Identificar el punto bueno

```bash
git log --oneline -n 15           # buscar el último SHA que funcionaba
git tag --list                    # etiquetas, p. ej. semana-13-m12
git rev-parse HEAD                # SHA actual (anótalo antes de tocar nada)
```

### 4.2 Opción A — `git revert` (conserva el historial; preferida en `main`)

```bash
git revert <sha-malo>             # un commit
git revert <sha-viejo>..<sha-nuevo>   # un rango
git push origin main              # o por Pull Request, según la regla del equipo
```

En un merge commit usa `git revert -m 1 <sha-del-merge>`.

### 4.3 Opción B — volver a un tag o SHA anterior (despliegue puntual)

```bash
git fetch --tags
git checkout semana-13-m12        # o: git checkout <sha-bueno>
make setup && make verify
make run                          # o: docker compose up -d --build
```

Esto deja la copia en *detached HEAD*: sirve para desplegar o investigar, no para seguir desarrollando. Para volver: `git checkout main`.

**No uses** `git reset --hard` ni `git push --force` sobre `main`: la regla del equipo es no hacer push directo y todo entra por Pull Request.

### 4.4 Después del rollback

1. `curl -s http://127.0.0.1:8000/health` → `200`.
2. Pruebas de la sección 1.2 → `200` en tradicional (y en generativo si Ollama está sano).
3. `make verify` en verde.
4. Deja constancia: SHA anterior, SHA al que se volvió, motivo y hora (en `evidence/` o en el issue).
