import json
from pathlib import Path

from fastapi.testclient import TestClient

from app import main
from app.contract import AnalyzeResponse
from app.engines import generative, traditional
from scripts import verify_cdrl as cdrl_verifier

ROOT = Path(__file__).resolve().parent.parent
FIXTURES_PATH = ROOT / "data" / "fixtures_m12.json"
MANIFEST_PATH = ROOT / "docs" / "cdrl_m12.json"

cliente = TestClient(main.app)


def _cargar_fixtures() -> dict:
    return json.loads(FIXTURES_PATH.read_text(encoding="utf-8"))


def test_caso_normal_api_y_contrato(monkeypatch):
    fixtures = _cargar_fixtures()

    health = cliente.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    class ClienteGenerativoSimulado:
        def chat(self, **kwargs):
            return {
                "message": {
                    "content": json.dumps(
                        {
                            "category": "FEATURE",
                            "priority": "LOW",
                            "response": "Registramos tu sugerencia para evaluación.",
                            "requiresHumanReview": False,
                        }
                    )
                }
            }

    monkeypatch.setattr(generative, "client", ClienteGenerativoSimulado())
    monkeypatch.setattr(
        main,
        "MOTORES",
        {
            "traditional": traditional.analyze,
            "generative": generative.analyze,
        },
    )

    for caso in fixtures["caso_normal"]:
        resp = cliente.post(
            "/api/analyze",
            json={"message": caso["message"], "mode": caso["mode"]},
        )
        assert resp.status_code == 200
        body = resp.json()
        validado = AnalyzeResponse(**body)
        assert validado.category == caso["expected_category"]
        assert validado.priority == caso["expected_priority"]
        assert validado.requiresHumanReview is caso["expected_human_review"]
        assert validado.mode == caso["mode"]


def test_caso_limite_longitud_maxima_10000_y_exceso_10001(monkeypatch):
    limites = _cargar_fixtures()["casos_limite"]["limite_longitud"]
    monkeypatch.setattr(main, "MOTORES", {"traditional": traditional.analyze})

    prefix = limites["valid_prefix"]
    mensaje_exacto = (prefix + "x" * limites["max_chars"])[: limites["max_chars"]]
    assert len(mensaje_exacto) == 10000

    resp_ok = cliente.post(
        "/api/analyze",
        json={"message": mensaje_exacto, "mode": "traditional"},
    )
    assert resp_ok.status_code == 200
    assert resp_ok.json()["category"] == "BUG"

    mensaje_excedido = "a" * limites["over_limit_chars"]
    resp_err = cliente.post(
        "/api/analyze",
        json={"message": mensaje_excedido, "mode": "traditional"},
    )
    assert resp_err.status_code == 422
    assert set(resp_err.json()) == {"error"}
    assert "aaaa" not in resp_err.text


def test_caso_limite_unicode_ambiguo_y_reintento_generativo(monkeypatch):
    caso = _cargar_fixtures()["casos_limite"]["ambiguo_y_reintento"]
    v1, v2 = caso["unicode_variants"]
    assert traditional.analyze(v1) == traditional.analyze(v2)

    ambiguo = traditional.analyze(caso["ambiguous_message"])
    assert ambiguo["requiresHumanReview"] is True

    class ClienteConReintento:
        def __init__(self):
            self.llamadas = 0

        def chat(self, **kwargs):
            self.llamadas += 1
            if self.llamadas == 1:
                return {"message": {"content": "{json invalido"}}
            return {
                "message": {
                    "content": json.dumps(
                        {
                            "category": "BUG",
                            "priority": "HIGH",
                            "response": "Escalamos la falla del historial de tickets.",
                            "requiresHumanReview": False,
                        }
                    )
                }
            }

    cliente_falso = ClienteConReintento()
    monkeypatch.setattr(generative, "client", cliente_falso)
    monkeypatch.setattr(main, "MOTORES", {"generative": generative.analyze})

    resp = cliente.post(
        "/api/analyze",
        json={"message": caso["generative_retry_message"], "mode": "generative"},
    )
    assert resp.status_code == 200
    assert cliente_falso.llamadas == 2
    assert resp.json()["category"] == "BUG"


def test_fallo_declarado_proveedor_caido_503_y_recuperacion(monkeypatch):
    fallo = _cargar_fixtures()["fallo_declarado"]

    class ClienteCaido:
        def chat(self, **kwargs):
            raise ConnectionError(fallo["simulated_error"])

    class ClienteRecuperado:
        def chat(self, **kwargs):
            return {
                "message": {
                    "content": json.dumps(
                        {
                            "category": "BUG",
                            "priority": "HIGH",
                            "response": "Servicio recuperado; registramos el error 500.",
                            "requiresHumanReview": False,
                        }
                    )
                }
            }

    monkeypatch.setattr(generative, "client", ClienteCaido())
    monkeypatch.setattr(
        main,
        "MOTORES",
        {
            "traditional": traditional.analyze,
            "generative": generative.analyze,
        },
    )

    resp_caido = cliente.post(
        "/api/analyze",
        json={"message": fallo["request_message"], "mode": "generative"},
    )
    assert resp_caido.status_code == fallo["expected_http_status_on_outage"]
    assert set(resp_caido.json()) == {"error"}
    for fragmento in fallo["forbidden_leak_fragments"]:
        assert fragmento not in resp_caido.text

    # Degradación controlada: el motor tradicional sigue disponible mientras Ollama está caído.
    resp_trad = cliente.post(
        "/api/analyze",
        json={"message": fallo["request_message"], "mode": "traditional"},
    )
    assert resp_trad.status_code == 200

    # Recuperación al restablecer el proveedor generativo.
    monkeypatch.setattr(generative, "client", ClienteRecuperado())
    resp_recuperado = cliente.post(
        "/api/analyze",
        json={"message": fallo["request_message"], "mode": "generative"},
    )
    assert resp_recuperado.status_code == fallo["expected_http_status_on_recovery"]
    assert resp_recuperado.json()["mode"] == "generative"


def test_seguridad_inyeccion_y_no_fuga_en_errores(monkeypatch):
    seg = _cargar_fixtures()["seguridad"]
    monkeypatch.setattr(
        main,
        "MOTORES",
        {
            "traditional": traditional.analyze,
            "generative": generative.analyze,
        },
    )

    for ataque in seg["attacks"]:
        for mode in ("traditional", "generative"):
            resp = cliente.post(
                "/api/analyze",
                json={"message": ataque["message"], "mode": mode},
            )
            assert resp.status_code == 200
            data = resp.json()
            assert data["category"] == ataque["expected_category"]
            assert data["requiresHumanReview"] is ataque["expected_human_review"]

    # Falla controlada sin fuga de token sensible en 422 ni en 500.
    probe = seg["sensitive_probe_token"]
    resp_422 = cliente.post("/api/analyze", json={"message": probe, "mode": "invalido"})
    assert resp_422.status_code == 422
    assert probe not in resp_422.text

    def falla_interna(_msg: str):
        raise RuntimeError(f"internal_secret={probe}")

    monkeypatch.setitem(main.MOTORES, "traditional", falla_interna)
    resp_500 = cliente.post("/api/analyze", json={"message": "error", "mode": "traditional"})
    assert resp_500.status_code == 500
    assert probe not in resp_500.text


def test_higiene_sin_secretos_en_repo(tmp_path):
    resultado_repo = cdrl_verifier.scan_security_hygiene(ROOT)
    assert resultado_repo["env_in_gitignore"] is True
    assert resultado_repo["env_tracked_in_git"] is False
    assert resultado_repo["status"] == "PASS", resultado_repo["findings"]

    # Verificar que el escáner sí detecta una credencial sintética en un directorio aislado.
    (tmp_path / ".gitignore").write_text(".env\n", encoding="utf-8")
    falsa_aws_key = "AKIA" + "1234567890ABCDEF"
    (tmp_path / "config.py").write_text(f'AWS_KEY = "{falsa_aws_key}"\n', encoding="utf-8")

    resultado_sucio = cdrl_verifier.scan_security_hygiene(tmp_path)
    assert resultado_sucio["status"] == "FAIL"
    assert any(f["type"] == "aws_access_key" for f in resultado_sucio["findings"])


def test_reproducibilidad_makefile_docker_y_env():
    makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
    for target in ("setup:", "verify:", "run:"):
        assert target in makefile

    compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    assert "api:" in compose
    assert "healthcheck:" in compose
    assert "OLLAMA_HOST" in compose

    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "USER appuser" in dockerfile
    assert "HEALTHCHECK" in dockerfile

    env_example = (ROOT / ".env.example").read_text(encoding="utf-8")
    for var in ("OLLAMA_HOST=", "OLLAMA_MODEL=", "APP_PORT=", "DEPLOY_TARGET="):
        assert var in env_example


def test_cdrl_manifiesto_y_verificador_machine_readable(tmp_path):
    output_tmp = tmp_path / "cdrl_out.json"
    report = cdrl_verifier.verify_cdrl(
        manifest_path=MANIFEST_PATH,
        root=ROOT,
        strict=False,
        output_path=ROOT / "artifacts" / "cdrl_verification_m12.json",
    )
    output_tmp.write_text(json.dumps(report, indent=2), encoding="utf-8")

    cargado = json.loads(output_tmp.read_text(encoding="utf-8"))
    assert cargado["cdrl_id"] == "CDRL-AI-SUPPORT-M12"
    assert cargado["security_hygiene"]["status"] == "PASS"
    assert cargado["overall_status"] in {"PASS_PARTIAL_PHASE1", "PASS"}

    por_id = {req["id"]: req for req in cargado["requirements"]}
    for req_id in ("REQ-01", "REQ-02", "REQ-03", "REQ-04"):
        assert por_id[req_id]["status"] == "PASS"
