"""Pruebas de trazabilidad y runbook (REQ-07 y REQ-08 del CDRL M12)."""

import json
import re
from pathlib import Path

from scripts import verify_cdrl as cdrl_verifier

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "docs" / "cdrl_m12.json"
RUNBOOK = ROOT / "docs" / "runbook_m12.md"
INFORME = ROOT / "docs" / "informe_m12.md"
ENSAYO = ROOT / "artifacts" / "ensayo_operativo_m12.json"
README = ROOT / "README.md"


def _requisitos() -> list[dict]:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))["requirements"]


def _seccion(texto: str, encabezado: str) -> str:
    """Devuelve el cuerpo de la sección `## ...` cuyo título contiene `encabezado`."""
    partes = re.split(r"^## ", texto, flags=re.MULTILINE)
    for parte in partes:
        titulo = parte.split("\n", 1)[0].lower()
        if encabezado.lower() in titulo:
            return parte
    return ""


def test_runbook_completo():
    assert RUNBOOK.is_file(), "falta docs/runbook_m12.md"
    texto = RUNBOOK.read_text(encoding="utf-8")
    minusculas = texto.lower()

    # Secciones principales.
    for encabezado in ("diagnóstico", "recuperación", "rollback"):
        assert _seccion(texto, encabezado).strip(), f"falta la sección '{encabezado}'"

    # Diagnóstico: health, logs, Docker, Uvicorn y Ollama.
    diagnostico = _seccion(texto, "diagnóstico").lower()
    for termino in ("/health", "logs", "docker", "uvicorn", "ollama"):
        assert termino in diagnostico, f"el diagnóstico no cubre '{termino}'"

    # Recuperación: 503, timeout y caída.
    recuperacion = _seccion(texto, "recuperación").lower()
    for termino in ("503", "timeout", "caída"):
        assert termino in recuperacion, f"la recuperación no cubre '{termino}'"

    # Rollback: git revert y tag/SHA.
    rollback = _seccion(texto, "rollback").lower()
    assert "git revert" in rollback
    assert "tag" in rollback and "sha" in rollback
    assert "git checkout" in rollback

    # Los comandos citados deben existir de verdad en el proyecto.
    makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
    for objetivo in ("verify", "verify-strict", "run", "setup"):
        assert f"{objetivo}:" in makefile
    for comando in ("make setup", "make verify", "make run"):
        assert comando in minusculas
    assert "docker compose" in minusculas

    # El runbook no debe traer credenciales ni cadenas de conexión con secretos.
    for nombre, patron in cdrl_verifier.SECRET_PATTERNS.items():
        assert not patron.search(texto), f"posible secreto ({nombre}) en el runbook"


def test_informe_enlaza_requisitos_y_pruebas():
    assert INFORME.is_file(), "falta docs/informe_m12.md"
    texto = INFORME.read_text(encoding="utf-8")
    requisitos = _requisitos()
    assert [r["id"] for r in requisitos] == [f"REQ-0{i}" for i in range(1, 9)]

    # Cada REQ-* aparece en una fila de la tabla de trazabilidad.
    traza = _seccion(texto, "trazabilidad")
    assert traza.strip(), "falta la sección de trazabilidad"
    filas = {linea.split("|")[1].strip(): linea for linea in traza.splitlines() if linea.startswith("| REQ-")}
    for req in requisitos:
        assert req["id"] in filas, f"{req['id']} no está en la tabla de trazabilidad"
        fila = filas[req["id"]]
        # Cada prueba del catálogo está citada en la fila de su requisito...
        for prueba in req["tests"]:
            assert prueba in fila, f"{req['id']}: falta citar {prueba}"
            # ...y existe de verdad en el repositorio.
            ok, motivo = cdrl_verifier._check_test_reference(ROOT, prueba)
            assert ok, motivo
        # ...y también sus entregables (evidencia).
        for entregable in req["deliverables"]:
            assert entregable in fila or entregable in texto, f"{req['id']}: falta {entregable}"

    # El p95 del informe coincide con el artefacto del ensayo.
    ensayo = json.loads(ENSAYO.read_text(encoding="utf-8"))
    p95 = ensayo["carga"]["latencia_ms"]["p95"]
    assert f"{p95:.3f}" in texto, "el p95 del informe no coincide con artifacts/ensayo_operativo_m12.json"
    assert "artifacts/ensayo_operativo_m12.json" in texto

    # Fallos observados y límites declarados.
    assert _seccion(texto, "fallos observados").strip()
    limites = _seccion(texto, "límites").lower()
    assert limites.strip()
    for tema in ("testclient", "simulado", "ollama"):
        assert tema in limites, f"los límites no mencionan '{tema}'"

    # Todo enlace relativo a un archivo del repositorio apunta a algo que existe.
    for destino in re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", texto):
        if destino.startswith(("http://", "https://", "mailto:")):
            continue
        assert (INFORME.parent / destino).resolve().exists(), f"enlace roto en el informe: {destino}"


def test_readme_guia_rapida_y_enlaces():
    texto = README.read_text(encoding="utf-8")
    assert "make setup && make verify && make run" in texto
    for destino in re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", texto):
        if destino.startswith(("http://", "https://", "mailto:")):
            continue
        assert (README.parent / destino).resolve().exists(), f"enlace roto en el README: {destino}"
    assert "docs/runbook_m12.md" in texto
    assert "docs/informe_m12.md" in texto
    assert "artifacts/" in texto
