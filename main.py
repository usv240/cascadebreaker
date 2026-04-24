"""CascadeBreaker CLI entry point."""
import argparse
import os
import sys
from pathlib import Path

# Force UTF-8 output on Windows terminals
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from dotenv import load_dotenv

load_dotenv()


def cmd_detective(args):
    from cascade_agent import run_detective
    from output.formatter import print_result

    print(f"\nRunning Cascade Detective on patient {args.patient}...")
    result = run_detective(
        patient_id=args.patient,
        fhir_token=os.getenv("FHIR_TOKEN", ""),
        fhir_base=os.getenv("FHIR_BASE_URL", ""),
        generate_story=not args.no_story,
    )
    print_result(result, use_color=not args.no_color)


def cmd_guardian(args):
    from guardian_agent import run_guardian
    from output.formatter import print_result

    print(f"\nRunning Guardian Mode for patient {args.patient}...")
    print(f"Proposed drug: {args.drug} | Indication: {args.indication}\n")
    result = run_guardian(
        patient_id=args.patient,
        proposed_drug=args.drug,
        indication=args.indication,
        fhir_token=os.getenv("FHIR_TOKEN", ""),
        fhir_base=os.getenv("FHIR_BASE_URL", ""),
    )
    print_result(result, use_color=not args.no_color)


def cmd_demo(_args):
    """Run the full Margaret demo scenario."""
    from cascade_agent import run_detective
    from guardian_agent import run_guardian
    from output.formatter import print_result

    patient = os.getenv("DEFAULT_PATIENT_ID", "margaret-001")
    token = os.getenv("FHIR_TOKEN", "")
    base = os.getenv("FHIR_BASE_URL", "")

    print("\n" + "=" * 60)
    print("  CASCADEBREAKER DEMO — Margaret Thompson, 79F")
    print("=" * 60)

    print("\n[1/2] Running Cascade Detective...")
    det = run_detective(patient, fhir_token=token, fhir_base=base, generate_story=True)
    print_result(det)

    print("\n[2/2] Running Guardian Mode (oxybutynin pre-check)...")
    grd = run_guardian(
        patient_id=patient,
        proposed_drug="oxybutynin",
        indication="urge urinary incontinence",
        fhir_token=token,
        fhir_base=base,
    )
    print_result(grd)

    print("\n" + "=" * 60)
    print("  Demo complete.")
    print("=" * 60 + "\n")


def cmd_whatif(args):
    from whatif_agent import run_whatif
    from output.formatter import print_whatif

    print(f"\nRunning What-If analysis for patient {args.patient}...")
    print(f"Drug to consider stopping: {args.drug}\n")
    result = run_whatif(
        patient_id=args.patient,
        drug_to_stop=args.drug,
        fhir_token=os.getenv("FHIR_TOKEN", ""),
        fhir_base=os.getenv("FHIR_BASE_URL", ""),
    )
    print_whatif(result, use_color=not args.no_color)


def cmd_review(args):
    from review.self_review import run_self_review
    run_self_review(args.log)


def cmd_mcp(_args):
    """Start the MCP server."""
    import uvicorn
    from mcp_server import create_app_with_sharp_middleware

    app = create_app_with_sharp_middleware()
    uvicorn.run(app, host="0.0.0.0", port=8000, forwarded_allow_ips="*")


def main():
    parser = argparse.ArgumentParser(prog="cascadebreaker", description="CascadeBreaker — Prescribing Cascade Detection")
    sub = parser.add_subparsers(dest="command", required=True)

    # detective
    p_det = sub.add_parser("detective", help="Analyze patient for existing cascades")
    p_det.add_argument("--patient", default=os.getenv("DEFAULT_PATIENT_ID", "margaret-001"))
    p_det.add_argument("--no-story", action="store_true", help="Skip Patient Story generation")
    p_det.add_argument("--no-color", action="store_true")
    p_det.set_defaults(func=cmd_detective)

    # guardian
    p_grd = sub.add_parser("guardian", help="Pre-prescription cascade check")
    p_grd.add_argument("--patient", default=os.getenv("DEFAULT_PATIENT_ID", "margaret-001"))
    p_grd.add_argument("--drug", required=True)
    p_grd.add_argument("--indication", required=True)
    p_grd.add_argument("--no-color", action="store_true")
    p_grd.set_defaults(func=cmd_guardian)

    # demo
    p_demo = sub.add_parser("demo", help="Run full Margaret demo scenario")
    p_demo.add_argument("--no-color", action="store_true")
    p_demo.set_defaults(func=cmd_demo)

    # whatif
    p_wi = sub.add_parser("whatif", help="Deprescribing analysis: what happens if a drug is stopped?")
    p_wi.add_argument("--patient", default=os.getenv("DEFAULT_PATIENT_ID", "margaret-001"))
    p_wi.add_argument("--drug", required=True, help="Drug to consider stopping")
    p_wi.add_argument("--no-color", action="store_true")
    p_wi.set_defaults(func=cmd_whatif)

    # review
    p_rev = sub.add_parser("review", help="Run AI self-review on a log file")
    p_rev.add_argument("--log", default=str(Path(__file__).parent / "logs" / "latest_detective.json"))
    p_rev.set_defaults(func=cmd_review)

    # mcp
    p_mcp = sub.add_parser("mcp", help="Start the MCP server on port 8000")
    p_mcp.set_defaults(func=cmd_mcp)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
