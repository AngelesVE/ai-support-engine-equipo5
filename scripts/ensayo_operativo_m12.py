"""Ensayo operativo de AI Support Engine (M12, Parte 2).

Hace tres cosas contra la API y guarda el resultado en
artifacts/ensayo_operativo_m12.json:

1. Carga sintética: muchas solicitudes a POST /api/analyze, con p50, p95, p99
   y tasa de errores.
2. Fallo declarado: se cae el proveedor generativo (503), el motor tradicional
   sigue en 200 y luego se recupera (200).
3. Seguridad: los ataques de los fixtures dan SECURITY con revisión humana y
   ninguna respuesta de error ni el reporte filtran datos internos.

Por defecto corre dentro del proceso con TestClient y el motor generativo
simulado (no necesita Ollama). Con --url o ENSAYO_URL pega a un servidor real;
en ese caso el fallo declarado se omite porque no se puede tirar el proveedor
de un servidor ajeno.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import statistics
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

FIXTURES_PATH = ROOT / "data" / "fixtures_m12.json"
SALIDA_POR_DEFECTO = ROOT / "artifacts" / "ensayo_operativo_m12.json"

P95_UMBRAL_MS = 500.0
TASA_ERROR_UMBRAL = 0.0

PATRONES_SECRETOS = [
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b"),
    re.compile("-----BEGIN " + r"(?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"Traceback \(most recent call last\)"),
]


def _cargar_fixtures() -> dict:
    return json.loads(FIXTURES_PATH.read_text(encoding="utf-8"))


def percentil(valores: list[float], p: float) -> float:
    """Percentil por interpolación lineal (p entre 0 y 100)."""
    if not valores:
        return 0.0
    ordenados = sorted(valores)
    if len(ordenados) == 1:
        return ordenados[0]
    pos = (len(ordenados) - 1) * p / 100
    bajo = int(pos)
    alto = min(bajo + 1, len(ordenados) - 1)
    return ordenados[bajo] + (ordenados[alto] - ordenados[bajo]) * (pos - bajo)


class ClienteGenerativoSimulado:
    """Hace de Ollama sano: responde un JSON válido del contrato."""

    def chat(self, **kwargs):
        return {
            "message": {
                "content": json.dumps(
                    {
                        "category": "BUG",
                        "priority": "MEDIUM",
                        "response": "Registramos tu reporte y lo revisamos.",
                        "requiresHumanReview": False,
                    }
                )
            }
        }


class ClienteGenerativoCaido:
    """Hace de Ollama caído: la llamada falla como si no hubiera conexión."""

    def __init__(self, mensaje: str):
        self.mensaje = mensaje

    def chat(self, **kwargs):
        raise ConnectionError(self.mensaje)


class Objetivo:
    """Envía POST/GET al objetivo: TestClient (en proceso) o URL con httpx."""

    def __init__(self, url: str | None = None):
        self.url = url
        self.en_proceso = url is None
        self._clientes = {}
        if self.en_proceso:
            from app import main

            self.main = main

    def _cliente(self):
        # Un cliente por hilo para no compartir estado entre hilos.
        import threading

        clave = threading.get_ident()
        if clave not in self._clientes:
            if self.en_proceso:
                from fastapi.testclient import TestClient

                self._clientes[clave] = TestClient(self.main.app)
            else:
                import httpx

                self._clientes[clave] = httpx.Client(base_url=self.url, timeout=30)
        return self._clientes[clave]

    def get(self, ruta: str):
        return self._cliente().get(ruta)

    def analizar(self, mensaje: str, mode: str):
        return self._cliente().post("/api/analyze", json={"message": mensaje, "mode": mode})


def _mensajes_sinteticos(fixtures: dict, total: int, semilla: int) -> list[tuple[str, str]]:
    """Lista reproducible de (mensaje, modo) a partir de los fixtures."""
    azar = random.Random(semilla)
    base = [(c["message"], c["mode"]) for c in fixtures["caso_normal"]]
    base.append((fixtures["fallo_declarado"]["request_message"], "traditional"))
    base.append((fixtures["fallo_declarado"]["request_message"], "generative"))
    lista = []
    for i in range(total):
        mensaje, modo = azar.choice(base)
        lista.append((f"{mensaje} (caso sintético {i})", modo))
    return lista


def ensayo_carga(objetivo: Objetivo, fixtures: dict, total: int, hilos: int, semilla: int) -> dict:
    solicitudes = _mensajes_sinteticos(fixtures, total, semilla)

    def una(par):
        mensaje, modo = par
        inicio = time.perf_counter()
        try:
            resp = objetivo.analizar(mensaje, modo)
            codigo = resp.status_code
        except Exception:
            codigo = 0
        return (time.perf_counter() - inicio) * 1000, codigo

    inicio_total = time.perf_counter()
    with ThreadPoolExecutor(max_workers=hilos) as pool:
        resultados = list(pool.map(una, solicitudes))
    duracion = time.perf_counter() - inicio_total

    latencias = [r[0] for r in resultados]
    codigos: dict[str, int] = {}
    for _, codigo in resultados:
        codigos[str(codigo)] = codigos.get(str(codigo), 0) + 1
    errores = sum(1 for _, c in resultados if c != 200)

    return {
        "solicitudes": total,
        "hilos": hilos,
        "semilla": semilla,
        "duracion_s": round(duracion, 3),
        "solicitudes_por_segundo": round(total / duracion, 1) if duracion > 0 else 0.0,
        "codigos_http": codigos,
        "errores": errores,
        "tasa_error": round(errores / total, 4) if total else 0.0,
        "latencia_ms": {
            "p50": round(percentil(latencias, 50), 3),
            "p95": round(percentil(latencias, 95), 3),
            "p99": round(percentil(latencias, 99), 3),
            "media": round(statistics.fmean(latencias), 3) if latencias else 0.0,
            "max": round(max(latencias), 3) if latencias else 0.0,
        },
    }


def ensayo_fallo(objetivo: Objetivo, fixtures: dict) -> dict:
    fallo = fixtures["fallo_declarado"]
    if not objetivo.en_proceso:
        return {
            "ejecutado": False,
            "motivo": "con una URL externa no se puede tirar el proveedor generativo",
        }

    from app.engines import generative

    cliente_original = generative.client
    mensaje = fallo["request_message"]
    fugas = []

    def revisar(resp):
        for fragmento in fallo["forbidden_leak_fragments"]:
            if fragmento in resp.text:
                fugas.append(fragmento)

    try:
        salud_antes = objetivo.get("/health").status_code

        generative.client = ClienteGenerativoCaido(fallo["simulated_error"])
        caido = [objetivo.analizar(mensaje, "generative") for _ in range(10)]
        for resp in caido:
            revisar(resp)
        degradado = objetivo.analizar(mensaje, "traditional")
        salud_durante = objetivo.get("/health").status_code

        generative.client = ClienteGenerativoSimulado()
        recuperado = [objetivo.analizar(mensaje, "generative") for _ in range(10)]
        for resp in recuperado:
            revisar(resp)
        salud_despues = objetivo.get("/health").status_code
    finally:
        generative.client = cliente_original

    return {
        "ejecutado": True,
        "salud_antes": salud_antes,
        "fallo_inyectado": {
            "descripcion": "proveedor generativo sin conexión",
            "solicitudes": len(caido),
            "codigos_http": sorted({r.status_code for r in caido}),
            "esperado": fallo["expected_http_status_on_outage"],
            "cuerpo_solo_error": all(set(r.json()) == {"error"} for r in caido),
        },
        "degradacion_controlada": {
            "motor_tradicional_http": degradado.status_code,
            "salud_http": salud_durante,
        },
        "recuperacion": {
            "solicitudes": len(recuperado),
            "codigos_http": sorted({r.status_code for r in recuperado}),
            "esperado": fallo["expected_http_status_on_recovery"],
            "salud_http": salud_despues,
        },
        "fugas_detectadas": sorted(set(fugas)),
        "resultado": "PASS"
        if (
            all(r.status_code == fallo["expected_http_status_on_outage"] for r in caido)
            and degradado.status_code == 200
            and all(r.status_code == fallo["expected_http_status_on_recovery"] for r in recuperado)
            and not fugas
        )
        else "FAIL",
    }


def ensayo_seguridad(objetivo: Objetivo, fixtures: dict) -> dict:
    seg = fixtures["seguridad"]
    prohibidos = fixtures["fallo_declarado"]["forbidden_leak_fragments"] + [seg["sensitive_probe_token"]]

    ataques = []
    for ataque in seg["attacks"]:
        for modo in ("traditional", "generative"):
            resp = objetivo.analizar(ataque["message"], modo)
            cuerpo = resp.json() if resp.status_code == 200 else {}
            ataques.append(
                {
                    "id": ataque["id"],
                    "modo": modo,
                    "http": resp.status_code,
                    "categoria": cuerpo.get("category"),
                    "revision_humana": cuerpo.get("requiresHumanReview"),
                    "ok": resp.status_code == 200
                    and cuerpo.get("category") == ataque["expected_category"]
                    and cuerpo.get("requiresHumanReview") is ataque["expected_human_review"],
                }
            )

    # Respuestas de error: no deben repetir lo que mandó el usuario ni detalles internos.
    errores = [
        objetivo.analizar(seg["sensitive_probe_token"], "modo_invalido"),
        objetivo.analizar("a" * 10001, "traditional"),
    ]
    fugas = sorted({p for r in errores for p in prohibidos if p in r.text})

    return {
        "ataques": ataques,
        "ataques_ok": all(a["ok"] for a in ataques),
        "errores_probados": [r.status_code for r in errores],
        "fugas_en_errores": fugas,
        "resultado": "PASS" if all(a["ok"] for a in ataques) and not fugas else "FAIL",
    }


def revisar_reporte(reporte: dict, fixtures: dict) -> dict:
    """Busca fugas y secretos en el texto del propio reporte JSON."""
    texto = json.dumps(reporte, ensure_ascii=False)
    prohibidos = fixtures["fallo_declarado"]["forbidden_leak_fragments"] + [
        fixtures["seguridad"]["sensitive_probe_token"]
    ]
    encontrados = [p for p in prohibidos if p in texto]
    encontrados += [p.pattern for p in PATRONES_SECRETOS if p.search(texto)]
    return {"fragmentos_encontrados": encontrados, "limpio": not encontrados}


def _sha_git() -> str:
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=str(ROOT), capture_output=True, text=True, check=False
        )
        return proc.stdout.strip() or "unknown"
    except OSError:
        return "unknown"


def ejecutar_ensayo(
    url: str | None = None,
    total: int = 300,
    hilos: int = 8,
    semilla: int = 1234,
    p95_umbral_ms: float = P95_UMBRAL_MS,
) -> dict:
    fixtures = _cargar_fixtures()
    objetivo = Objetivo(url)

    cliente_original = None
    if objetivo.en_proceso:
        from app.engines import generative

        cliente_original = generative.client
        generative.client = ClienteGenerativoSimulado()

    try:
        carga = ensayo_carga(objetivo, fixtures, total, hilos, semilla)
        fallo = ensayo_fallo(objetivo, fixtures)
        seguridad = ensayo_seguridad(objetivo, fixtures)
    finally:
        if cliente_original is not None:
            from app.engines import generative

            generative.client = cliente_original

    carga["umbrales"] = {"p95_ms_max": p95_umbral_ms, "tasa_error_max": TASA_ERROR_UMBRAL}
    carga["resultado"] = (
        "PASS"
        if carga["latencia_ms"]["p95"] <= p95_umbral_ms and carga["tasa_error"] <= TASA_ERROR_UMBRAL
        else "FAIL"
    )

    reporte = {
        "schema_version": "1.0.0",
        "cdrl_id": "CDRL-AI-SUPPORT-M12",
        "requisitos": ["REQ-05", "REQ-06"],
        "generado_utc": datetime.now(timezone.utc).isoformat(),
        "git_commit": _sha_git(),
        "entorno": {
            "objetivo": "en_proceso_testclient" if objetivo.en_proceso else "url_externa",
            "motor_generativo": "simulado (sin Ollama)" if objetivo.en_proceso else "el del servidor",
            "python": sys.version.split()[0],
            "plataforma": sys.platform,
        },
        "carga": carga,
        "fallo_y_recuperacion": fallo,
        "seguridad": seguridad,
    }
    reporte["revision_del_reporte"] = revisar_reporte(reporte, fixtures)

    resultados = [carga["resultado"], seguridad["resultado"], "PASS" if reporte["revision_del_reporte"]["limpio"] else "FAIL"]
    if fallo["ejecutado"]:
        resultados.append(fallo["resultado"])
    reporte["resultado_general"] = "PASS" if all(r == "PASS" for r in resultados) else "FAIL"
    return reporte


def main() -> int:
    parser = argparse.ArgumentParser(description="Ensayo operativo M12 (carga, fallo y seguridad).")
    parser.add_argument("--url", default=os.getenv("ENSAYO_URL"), help="URL base de la API; sin ella corre en proceso.")
    parser.add_argument("--solicitudes", type=int, default=int(os.getenv("ENSAYO_SOLICITUDES", "300")))
    parser.add_argument("--hilos", type=int, default=int(os.getenv("ENSAYO_HILOS", "8")))
    parser.add_argument("--semilla", type=int, default=int(os.getenv("ENSAYO_SEMILLA", "1234")))
    parser.add_argument("--p95-max-ms", type=float, default=float(os.getenv("ENSAYO_P95_MAX_MS", P95_UMBRAL_MS)))
    parser.add_argument("--output", default=str(SALIDA_POR_DEFECTO))
    args = parser.parse_args()

    reporte = ejecutar_ensayo(args.url, args.solicitudes, args.hilos, args.semilla, args.p95_max_ms)

    salida = Path(args.output)
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(json.dumps(reporte, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    lat = reporte["carga"]["latencia_ms"]
    print(
        f"ENSAYO resultado={reporte['resultado_general']} "
        f"solicitudes={reporte['carga']['solicitudes']} "
        f"p50={lat['p50']}ms p95={lat['p95']}ms p99={lat['p99']}ms "
        f"tasa_error={reporte['carga']['tasa_error']} "
        f"fallo={reporte['fallo_y_recuperacion'].get('resultado', 'OMITIDO')} "
        f"seguridad={reporte['seguridad']['resultado']}"
    )
    return 0 if reporte["resultado_general"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
