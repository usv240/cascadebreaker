"""SBAR output formatter with optional ANSI color for terminal display."""
import sys

# Initialize colorama on Windows so ANSI codes work in cmd/PowerShell
try:
    from colorama import init as colorama_init, Fore, Style
    colorama_init(autoreset=False)
    RESET   = Style.RESET_ALL
    BOLD    = Style.BRIGHT
    YELLOW  = Fore.YELLOW + Style.BRIGHT
    CYAN    = Fore.CYAN + Style.BRIGHT
    GREEN   = Fore.GREEN + Style.BRIGHT
    RED     = Fore.RED + Style.BRIGHT
    GRAY    = Fore.WHITE + Style.DIM
    WHITE   = Fore.WHITE + Style.BRIGHT
    MAGENTA = Fore.MAGENTA + Style.BRIGHT
except ImportError:
    RESET = BOLD = YELLOW = CYAN = GREEN = RED = GRAY = WHITE = MAGENTA = ""

SECTION_COLORS = {
    "SITUATION": BOLD + WHITE,
    "BACKGROUND": BOLD + YELLOW,
    "ASSESSMENT": BOLD + CYAN,
    "RECOMMENDATION": BOLD + GREEN,
    "ADVISORY": GRAY,
    "SPECIALIST HANDOFF": MAGENTA,
}


def format_sbar(sbar: str, use_color: bool = True) -> str:
    if not use_color:
        return sbar

    lines = sbar.splitlines()
    output = []
    current_color = RESET

    for line in lines:
        stripped = line.strip()
        # Check if this is a section header
        matched = False
        for section, color in SECTION_COLORS.items():
            if stripped.upper().startswith(section):
                current_color = color
                output.append(f"\n{color}{line}{RESET}")
                matched = True
                break
        if not matched:
            # Highlight NOVEL warnings
            if "⚠ NOVEL" in line or "NOVEL —" in line:
                output.append(f"{CYAN}{line}{RESET}")
            elif "VERDICT: REVIEW URGENTLY" in line.upper():
                output.append(f"{RED}{BOLD}{line}{RESET}")
            elif "VERDICT: REVIEW" in line.upper():
                output.append(f"{YELLOW}{BOLD}{line}{RESET}")
            elif "VERDICT: OK" in line.upper():
                output.append(f"{GREEN}{BOLD}{line}{RESET}")
            elif line.strip():
                output.append(f"{current_color}{line}{RESET}" if current_color != GRAY else f"{GRAY}{line}{RESET}")
            else:
                output.append(line)

    return "\n".join(output)


def print_whatif(result: dict, use_color: bool = True):
    sep = "=" * 60
    drug = result.get("drug_to_stop", "?")
    if use_color:
        print(f"\n{BOLD}{sep}{RESET}")
        print(f"{BOLD}  CASCADEBREAKER — WHAT-IF: Stop {drug.upper()}?{RESET}")
        print(f"{BOLD}{sep}{RESET}\n")
    else:
        print(f"\n{sep}")
        print(f"  CASCADEBREAKER — WHAT-IF: Stop {drug.upper()}?")
        print(f"{sep}\n")
    print(result.get("analysis", ""))
    if use_color:
        print(f"\n{GRAY}Runtime: {result.get('runtime_seconds', '?')}s | Tool calls: {result.get('tool_call_count', '?')}{RESET}\n")
    else:
        print(f"\nRuntime: {result.get('runtime_seconds', '?')}s | Tool calls: {result.get('tool_call_count', '?')}\n")


def print_result(result: dict, use_color: bool = True):
    sep = "=" * 60

    if use_color:
        print(f"\n{BOLD}{sep}{RESET}")
        print(f"{BOLD}  CASCADEBREAKER — {result['mode'].upper()} MODE{RESET}")
        print(f"{BOLD}{sep}{RESET}\n")
    else:
        print(f"\n{sep}")
        print(f"  CASCADEBREAKER — {result['mode'].upper()} MODE")
        print(f"{sep}\n")

    print(format_sbar(result["sbar"], use_color))

    if result.get("cbs"):
        cbs = result["cbs"]
        score = cbs["score"]
        level = cbs["level"]
        color = RED if level == "HIGH" else YELLOW if level == "MODERATE" else GREEN
        if use_color:
            print(f"\n{BOLD}Cascade Burden Score: {color}{score}/10 ({level}){RESET}")
        else:
            print(f"\nCascade Burden Score: {score}/10 ({level})")

    if result.get("patient_story"):
        story_sep = "─" * 60
        if use_color:
            print(f"\n{BOLD}{CYAN}{story_sep}{RESET}")
            print(f"{BOLD}{CYAN}  PATIENT STORY{RESET}")
            print(f"{BOLD}{CYAN}{story_sep}{RESET}\n")
        else:
            print(f"\n{story_sep}")
            print("  PATIENT STORY")
            print(f"{story_sep}\n")
        print(result["patient_story"])

    if use_color:
        print(f"\n{GRAY}Runtime: {result.get('runtime_seconds', '?')}s | Tool calls: {result.get('tool_call_count', '?')}{RESET}\n")
    else:
        print(f"\nRuntime: {result.get('runtime_seconds', '?')}s | Tool calls: {result.get('tool_call_count', '?')}\n")
