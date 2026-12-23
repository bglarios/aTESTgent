import argparse
import os
import sys
from pathlib import Path

# Asegurar que el modulo src/atestgent este en sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))


def load_env_file(env_file: str = ".env") -> None:
    """Carga variables desde .env si existe."""
    p = Path(env_file)
    if p.exists():
        try:
            for line in p.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ[k.strip()] = v.strip().strip('"').strip("'")
        except Exception:
            pass


load_env_file()

from atestgent.adapters import LocalMockTestManager, TestmoAdapter
from atestgent.core import BrowserStepExecutor, DefaultStepExecutor, TestAgentRunner
from atestgent.evidence import EvidenceManager
from atestgent.models import ExecutionStatus
from atestgent.parser import TestManualParser


try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def print_banner():
    print("\n" + "=" * 60)
    print("        aTESTgent - Agente de Pruebas y Evidencias")
    print("=" * 60 + "\n")


def _cut(text: str, width: int) -> str:
    text = " ".join((text or "").split())
    return text if len(text) <= width else text[: width - 3] + "..."


def print_verifications_table(summary) -> None:
    """Imprime la tabla de verificaciones realizadas (una por linea de resultado esperado)."""
    rows = []
    for step in summary.step_results:
        for v in step.verifications:
            rows.append((f"{step.step_number:02d}", v.check, v.status.value, v.detail))

    if not rows:
        return

    w_check, w_status, w_detail = 52, 7, 60
    header = ("Paso", "Verificacion", "Estado", "Detalle")
    sep = "+" + "-" * 6 + "+" + "-" * (w_check + 2) + "+" + "-" * (w_status + 2) + "+" + "-" * (w_detail + 2) + "+"

    print("TABLA DE VERIFICACIONES (extraidas del resultado esperado de cada paso)")
    print(sep)
    print(f"| {header[0]:<4} | {header[1]:<{w_check}} | {header[2]:<{w_status}} | {header[3]:<{w_detail}} |")
    print(sep)
    for paso, check, estado, detalle in rows:
        mark = {"PASSED": "v", "FAILED": "X", "SKIPPED": "-", "BLOCKED": "!", "PENDING": "?"}.get(estado, "?")
        print(
            f"| {paso:<4} | {_cut(check, w_check):<{w_check}} | "
            f"{mark} {estado:<{w_status - 2}} | {_cut(detalle, w_detail):<{w_detail}} |"
        )
        if estado == "FAILED":
            print(sep)
            print(">> Ejecucion detenida en la primera verificacion fallida.")
            break
    print(sep + "\n")


def print_summary(summary):
    print("\n" + "-" * 60)
    print(f"RESUMEN DE EJECUCIÓN (ID: {summary.execution_id})")
    print(f"Caso de Prueba:  {summary.test_case_id}")
    print(f"Estado Global:   {summary.overall_status.value}")
    print(f"Total de Pasos:  {len(summary.step_results)}")
    print("-" * 60)

    print_verifications_table(summary)

    for step in summary.step_results:
        status_color = "[PASS]" if step.status == ExecutionStatus.PASSED else "[FAIL]"
        print(f"  Paso {step.step_number:02d} {status_color}: {step.actual_result}")
        if step.evidences:
            for evd in step.evidences:
                file_name = Path(evd.file_path).name
                print(f"          -> Evidencia ({evd.type.value}): {file_name}")

    print("-" * 60 + "\n")


def main():
    print_banner()

    parser = argparse.ArgumentParser(
        description="aTESTgent: Agente de ejecucion y reporte paso a paso en Testmo"
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--testmo-case",
        type=str,
        help="ID del caso de prueba a consultar y ejecutar directamente en Testmo (Opción B)",
    )
    group.add_argument(
        "--manual",
        type=str,
        help="Ruta al archivo de manual de pruebas local (.md o .json)",
    )

    parser.add_argument(
        "--project-id",
        type=str,
        default=os.getenv("TESTMO_PROJECT_ID", "1"),
        help="ID del proyecto en Testmo (por defecto: 1 o TESTMO_PROJECT_ID)",
    )
    parser.add_argument(
        "--mock",
        action="store_true",
        help="Ejecuta en modo simulado/mock sin requerir conexion real a Testmo",
    )
    parser.add_argument(
        "--upload",
        action="store_true",
        help="Publica resultados y evidencias en Testmo (por defecto desactivado: solo lectura)",
    )
    parser.add_argument(
        "--fail-step",
        type=int,
        default=None,
        help="Simula intencionalmente un fallo en el numero de paso indicado (para pruebas de robustez)",
    )
    parser.add_argument(
        "--browser",
        action="store_true",
        help="Ejecuta los pasos en un navegador web real (Playwright) y captura pantallazos reales",
    )
    parser.add_argument(
        "--base-url",
        type=str,
        default="https://www.aireuropa.com",
        help="URL base de la web bajo prueba cuando se usa --browser",
    )
    parser.add_argument(
        "--headful",
        action="store_true",
        help="Muestra la ventana del navegador durante la ejecucion (por defecto headless)",
    )

    args = parser.parse_args()

    evidence_mgr = EvidenceManager(base_dir="executions")

    if args.browser:
        if BrowserStepExecutor is None:
            print("[!] Playwright no esta instalado. Ejecuta: pip install playwright && playwright install")
            sys.exit(2)
        print(f"[i] Ejecutor de navegador real activado (base: {args.base_url})")
        executor = BrowserStepExecutor(base_url=args.base_url, headless=not args.headful)
    else:
        executor = DefaultStepExecutor(simulate_failure_at_step=args.fail_step)

    all_passed = True

    try:
        if args.testmo_case:
            print(f"[*] Modo Testmo (Opción B) seleccionado.")
            print(f"[*] Consultando Caso ID '{args.testmo_case}' en Proyecto ID '{args.project_id}'...")
            if args.mock or not os.getenv("TESTMO_API_KEY"):
                print("[i] Utilizando modo simulado de Testmo (Mock)...")
                mock_mode = True
            else:
                print(f"[i] Conectando a Testmo en: {os.getenv('TESTMO_URL')}")
                mock_mode = False
                if not args.upload:
                    print("[i] Modo sin subida: no se crearan ejecuciones ni resultados en Testmo")

            adapter = TestmoAdapter(
                project_id=args.project_id,
                mock_mode=mock_mode,
                upload_results=args.upload,
            )
            runner = TestAgentRunner(adapter=adapter, evidence_manager=evidence_mgr, executor=executor)

            summary = runner.run_testmo_case(case_id=args.testmo_case)
            print_summary(summary)
            if summary.overall_status != ExecutionStatus.PASSED:
                all_passed = False

        elif args.manual:
            print(f"[*] Modo Manual Local seleccionado: {args.manual}")
            manual_path = Path(args.manual)
            manual = TestManualParser.parse_file(manual_path)
            print(f"[i] Manual cargado: '{manual.title}' (v{manual.version}) con {len(manual.test_cases)} casos.")

            adapter = LocalMockTestManager(export_dir="executions/reports")
            runner = TestAgentRunner(adapter=adapter, evidence_manager=evidence_mgr, executor=executor)

            summaries = runner.run_test_manual(manual)
            for summary in summaries:
                print_summary(summary)
                if summary.overall_status != ExecutionStatus.PASSED:
                    all_passed = False
    finally:
        cleanup = getattr(executor, "cleanup", None)
        if callable(cleanup):
            cleanup()

    sys.exit(0 if all_passed else 1)


if __name__ == "__main__":
    main()
