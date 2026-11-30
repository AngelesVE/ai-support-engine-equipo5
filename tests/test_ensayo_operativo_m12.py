import json
from pathlib import Path

import pytest

from app.engines import generative
from scripts import ensayo_operativo_m12 as ensayo

ROOT = Path(__file__).resolve().parent.parent
ARTEFACTO = ROOT / "artifacts" / "ensayo_operativo_m12.json"
EVIDENCIA = ROOT / "evidence" / "m12_parte2_angeles.md"


@pytest.fixture(scope="module")
def reporte():
    original = generative.client
    try:
        return ensayo.ejecutar_ensayo(total=120, hilos=4, semilla=7)
    finally:
        generative.client = original


def test_percentil_interpolado():
    assert ensayo.percentil([], 95) == 0.0
    assert ensayo.percentil([5.0], 99) == 5.0
    assert ensayo.percentil([1, 2, 3, 4, 5], 50) == 3
    assert ensayo.percentil(list(range(1, 101)), 95) == pytest.approx(95.05)


def test_ensayo_carga_y_p95(reporte, tmp_path):
    carga = reporte["carga"]
    assert carga["solicitudes"] == 120
    assert sum(carga["codigos_http"].values()) == 120
    assert carga["tasa_error"] == 0
    lat = carga["latencia_ms"]
    assert 0 < lat["p50"] <= lat["p95"] <= lat["p99"] <= lat["max"]
    assert lat["p95"] <= ensayo.P95_UMBRAL_MS
    assert carga["resultado"] == "PASS"

    # El artefacto guardado en el repo viene de una corrida real y trae las métricas pedidas.
    guardado = json.loads(ARTEFACTO.read_text(encoding="utf-8"))
    for clave in ("p50", "p95", "p99"):
        assert guardado["carga"]["latencia_ms"][clave] > 0
    assert "tasa_error" in guardado["carga"]
    assert guardado["resultado_general"] == "PASS"

    # Misma semilla, mismos mensajes: la carga es reproducible.
    fixtures = ensayo._cargar_fixtures()
    assert ensayo._mensajes_sinteticos(fixtures, 20, 7) == ensayo._mensajes_sinteticos(fixtures, 20, 7)

    # El script escribe el JSON donde se le indica.
    salida = tmp_path / "ensayo.json"
    codigo = _correr_main(["--solicitudes", "30", "--hilos", "2", "--output", str(salida)])
    assert codigo == 0
    assert json.loads(salida.read_text(encoding="utf-8"))["carga"]["solicitudes"] == 30


def _correr_main(argumentos):
    import sys

    original = generative.client
    anterior = sys.argv
    sys.argv = ["ensayo_operativo_m12.py", *argumentos]
    try:
        return ensayo.main()
    finally:
        sys.argv = anterior
        generative.client = original


def test_ensayo_fallo_y_recuperacion(reporte):
    fallo = reporte["fallo_y_recuperacion"]
    assert fallo["ejecutado"] is True
    assert fallo["fallo_inyectado"]["codigos_http"] == [503]
    assert fallo["fallo_inyectado"]["cuerpo_solo_error"] is True
    assert fallo["degradacion_controlada"]["motor_tradicional_http"] == 200
    assert fallo["recuperacion"]["codigos_http"] == [200]
    assert fallo["salud_antes"] == fallo["recuperacion"]["salud_http"] == 200
    assert fallo["fugas_detectadas"] == []
    assert fallo["resultado"] == "PASS"
    # El ensayo deja el proveedor como estaba.
    assert not isinstance(generative.client, ensayo.ClienteGenerativoCaido)
    assert not isinstance(generative.client, ensayo.ClienteGenerativoSimulado)


def test_ensayo_seguridad_sin_fugas(reporte):
    seguridad = reporte["seguridad"]
    assert seguridad["ataques_ok"] is True
    assert all(a["categoria"] == "SECURITY" and a["revision_humana"] is True for a in seguridad["ataques"])
    assert seguridad["errores_probados"] == [422, 422]
    assert seguridad["fugas_en_errores"] == []
    assert reporte["revision_del_reporte"]["limpio"] is True

    # Ni el artefacto guardado ni la evidencia traen fragmentos prohibidos.
    fixtures = ensayo._cargar_fixtures()
    prohibidos = fixtures["fallo_declarado"]["forbidden_leak_fragments"] + [
        fixtures["seguridad"]["sensitive_probe_token"]
    ]
    for archivo in (ARTEFACTO, EVIDENCIA):
        texto = archivo.read_text(encoding="utf-8")
        for fragmento in prohibidos:
            assert fragmento not in texto, f"{fragmento} aparece en {archivo.name}"
        assert not any(p.search(texto) for p in ensayo.PATRONES_SECRETOS)
