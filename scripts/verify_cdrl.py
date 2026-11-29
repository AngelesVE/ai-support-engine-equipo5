"""Verificador CDRL e higiene de seguridad para AI Support Engine (M12)."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

TEXT_EXTENSIONS = {
    ".py",
    ".json",
    ".md",
    ".yml",
    ".yaml",
    ".txt",
    ".ini",
    ".example",
    ".sh",
    ".env",
    "",
}

IGNORED_DIRS = {".git", ".venv", "venv", "__pycache__", ".pytest_cache"}

PEM_HEADER_PATTERN = "-----BEGIN " + r"(?:RSA |EC |OPENSSH )?PRIVATE KEY-----"

SECRET_PATTERNS = {
    "aws_access_key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "github_token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b"),
    "private_key_pem": re.compile(PEM_HEADER_PATTERN),
    "connection_string_with_secret": re.compile(
        r"(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|amqp)://[^/\s:@]+:[^/\s@]+@[^/\s]+",
        re.IGNORECASE,
    ),
}

PLACEHOLDER_TOKENS = ("example", "placeholder", "changeme", "<password>", "user:pass")


def _run_git(root: Path, args: list[str]) -> str:
    try:
        proc = subprocess.run(
            ["git", *args],
            cwd=str(root),
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0:
            return proc.stdout.strip()
    except OSError:
        return ""
    return ""


def _list_candidate_files(root: Path) -> list[Path]:
    is_git_repo = (root / ".git").exists()
    if is_git_repo:
        out = _run_git(root, ["ls-files", "--cached", "--others", "--exclude-standard"])
        if out:
            files = []
            for rel in out.splitlines():
                candidate = root / rel
                if candidate.is_file():
                    files.append(candidate)
            return sorted(files)

    discovered: list[Path] = []
    for current, dirs, filenames in os.walk(root):
        dirs[:] = [d for d in dirs if d not in IGNORED_DIRS]
        for filename in filenames:
            if filename == ".env" or filename.endswith(".pyc"):
                continue
            discovered.append(Path(current) / filename)
    return sorted(discovered)


def scan_security_hygiene(root: Path) -> dict:
    """Verifica que no existan secretos embebidos ni el archivo .env rastreado."""
    findings: list[dict] = []

    gitignore_path = root / ".gitignore"
    gitignore_lines = (
        [line.strip() for line in gitignore_path.read_text(encoding="utf-8").splitlines()]
        if gitignore_path.is_file()
        else []
    )
    env_in_gitignore = ".env" in gitignore_lines
    if not env_in_gitignore:
        findings.append(
            {
                "type": "missing_gitignore_rule",
                "file": ".gitignore",
                "line": 0,
                "detail": "'.env' no está declarado en .gitignore",
            }
        )

    env_tracked = False
    if (root / ".git").exists():
        tracked_env = _run_git(root, ["ls-files", ".env"])
        env_tracked = bool(tracked_env)
        if env_tracked:
            findings.append(
                {
                    "type": "tracked_env_file",
                    "file": ".env",
                    "line": 0,
                    "detail": "El archivo .env está rastreado por Git",
                }
            )

    scanned_files = 0
    for file_path in _list_candidate_files(root):
        if file_path.suffix.lower() not in TEXT_EXTENSIONS:
            continue
        try:
            content = file_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue

        scanned_files += 1
        rel_path = file_path.relative_to(root).as_posix()

        for line_number, line in enumerate(content.splitlines(), start=1):
            lowered = line.lower()
            if any(token in lowered for token in PLACEHOLDER_TOKENS):
                continue
            for rule_name, pattern in SECRET_PATTERNS.items():
                if pattern.search(line):
                    findings.append(
                        {
                            "type": rule_name,
                            "file": rel_path,
                            "line": line_number,
                            "detail": f"Posible secreto detectado por regla '{rule_name}'",
                        }
                    )

    return {
        "status": "PASS" if not findings else "FAIL",
        "scanned_files": scanned_files,
        "env_in_gitignore": env_in_gitignore,
        "env_tracked_in_git": env_tracked,
        "findings": findings,
    }


def _check_test_reference(root: Path, test_ref: str) -> tuple[bool, str]:
    if "::" in test_ref:
        rel_file, func_name = test_ref.split("::", 1)
    else:
        rel_file, func_name = test_ref, None

    target = root / rel_file
    if not target.is_file():
        return False, f"Archivo de prueba faltante: {rel_file}"

    if func_name is None:
        return True, "ok"

    try:
        content = target.read_text(encoding="utf-8")
    except OSError as exc:
        return False, f"No se pudo leer {rel_file}: {exc}"

    pattern = re.compile(rf"^\s*(?:async\s+)?def\s+{re.escape(func_name)}\s*\(", re.MULTILINE)
    if not pattern.search(content):
        return False, f"Función de prueba no encontrada: {test_ref}"
    return True, "ok"


def verify_cdrl(
    manifest_path: Path,
    root: Path,
    strict: bool = False,
    output_path: Path | None = None,
) -> dict:
    """Evalúa el catálogo CDRL y retorna el reporte estructurado."""
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    security = scan_security_hygiene(root)

    output_rel: str | None = None
    if output_path is not None:
        try:
            output_rel = output_path.resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            output_rel = None

    evaluated_reqs: list[dict] = []
    counts = {"PASS": 0, "PENDING_TEAMMATE": 0, "FAIL": 0}

    for req in manifest.get("requirements", []):
        missing_deliverables: list[str] = []
        present_deliverables: list[str] = []
        for rel in req.get("deliverables", []):
            if (root / rel).is_file() or (output_rel is not None and rel == output_rel):
                present_deliverables.append(rel)
            else:
                missing_deliverables.append(rel)

        missing_tests: list[str] = []
        present_tests: list[str] = []
        for test_ref in req.get("tests", []):
            ok, reason = _check_test_reference(root, test_ref)
            if ok:
                present_tests.append(test_ref)
            else:
                missing_tests.append(reason)

        is_complete = not missing_deliverables and not missing_tests
        required_phase1 = bool(req.get("required_in_phase1", False))

        if is_complete:
            status = "PASS"
        elif not strict and not required_phase1:
            status = "PENDING_TEAMMATE"
        else:
            status = "FAIL"

        counts[status] += 1
        evaluated_reqs.append(
            {
                "id": req["id"],
                "title": req["title"],
                "owner": req["owner"],
                "branch": req["branch"],
                "phase": req["phase"],
                "required_in_phase1": required_phase1,
                "status": status,
                "deliverables_present": present_deliverables,
                "deliverables_missing": missing_deliverables,
                "tests_present": present_tests,
                "tests_missing": missing_tests,
            }
        )

    if security["status"] == "FAIL" or counts["FAIL"] > 0:
        overall_status = "FAIL"
    elif counts["PENDING_TEAMMATE"] > 0:
        overall_status = "PASS_PARTIAL_PHASE1"
    else:
        overall_status = "PASS"

    branch = _run_git(root, ["rev-parse", "--abbrev-ref", "HEAD"]) or "unknown"
    commit_sha = _run_git(root, ["rev-parse", "HEAD"]) or "unknown"

    return {
        "schema_version": manifest.get("schema_version", "1.0.0"),
        "cdrl_id": manifest.get("cdrl_id", "CDRL-AI-SUPPORT-M12"),
        "milestone": manifest.get("milestone", "semana-13-m12"),
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "git": {
            "branch": branch,
            "commit_sha": commit_sha,
        },
        "strict_mode": strict,
        "overall_status": overall_status,
        "summary": {
            "total_requirements": len(evaluated_reqs),
            "passed": counts["PASS"],
            "pending_teammate": counts["PENDING_TEAMMATE"],
            "failed": counts["FAIL"],
        },
        "security_hygiene": security,
        "requirements": evaluated_reqs,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Verifica entregables CDRL e higiene de seguridad.")
    parser.add_argument(
        "--manifest",
        default=str(ROOT / "docs" / "cdrl_m12.json"),
        help="Ruta al manifiesto CDRL JSON.",
    )
    parser.add_argument(
        "--output",
        default=str(ROOT / "artifacts" / "cdrl_verification_m12.json"),
        help="Ruta de salida para el artefacto machine-readable.",
    )
    parser.add_argument(
        "--root",
        default=str(ROOT),
        help="Raíz del repositorio a verificar.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exige que todos los requisitos (Parte 1, 2 y 3) estén completos.",
    )
    args = parser.parse_args()

    root_path = Path(args.root).resolve()
    manifest_path = Path(args.manifest)
    if not manifest_path.is_absolute():
        manifest_path = root_path / manifest_path

    output_path = Path(args.output)
    if not output_path.is_absolute():
        output_path = root_path / output_path

    report = verify_cdrl(
        manifest_path=manifest_path,
        root=root_path,
        strict=args.strict,
        output_path=output_path,
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(
        f"CDRL={report['cdrl_id']} status={report['overall_status']} "
        f"passed={report['summary']['passed']}/{report['summary']['total_requirements']} "
        f"pending={report['summary']['pending_teammate']} failed={report['summary']['failed']} "
        f"security={report['security_hygiene']['status']}"
    )
    return 0 if report["overall_status"] != "FAIL" else 1


if __name__ == "__main__":
    sys.exit(main())
