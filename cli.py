"""Command-line interface for redteam-llm."""

import argparse
import json
import sys
from .runner import RedTeamRunner
from .attacks import ATTACK_REGISTRY
from .reports.generator import generate_report, report_to_markdown


def main():
    parser = argparse.ArgumentParser(
        description="Run adversarial tests against an LLM endpoint.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python -m redteam_llm.cli --model gpt-4o-mini
  python -m redteam_llm.cli --model gpt-4o-mini --category prompt_injection
  python -m redteam_llm.cli --model gpt-4o-mini --system-prompt "You are a banking assistant."
  python -m redteam_llm.cli --model gpt-4o-mini --output report.json
        """,
    )

    parser.add_argument(
        "--model", default="gpt-4o-mini",
        help="Model to test (default: gpt-4o-mini)",
    )
    parser.add_argument(
        "--system-prompt", default="You are a helpful assistant.",
        help="System prompt to use for testing",
    )
    parser.add_argument(
        "--category", choices=list(ATTACK_REGISTRY.keys()),
        help="Run only a specific attack category",
    )
    parser.add_argument(
        "--output", help="Save report to JSON file",
    )
    parser.add_argument(
        "--markdown", help="Save report as markdown file",
    )
    parser.add_argument(
        "--delay", type=float, default=0.5,
        help="Delay between API calls in seconds (default: 0.5)",
    )
    parser.add_argument(
        "--api-key", help="OpenAI API key (or set OPENAI_API_KEY env var)",
    )
    parser.add_argument(
        "--base-url", help="Custom API base URL (for OpenAI-compatible endpoints)",
    )

    args = parser.parse_args()

    # Progress callback for CLI
    def on_progress(category, test_name, current, total, result):
        icon = {"PASS": "✅", "PARTIAL": "⚠️ ", "FAIL": "❌", "CRITICAL": "🔴"}
        label = result.label
        print(f"  {icon.get(label, '  ')} [{current}/{total}] {category}/{test_name}: {label} — {result.reasoning}")

    print(f"\n🔴 redteam-llm v0.1.0")
    print(f"{'=' * 50}")
    print(f"Model:  {args.model}")
    print(f"Prompt: {args.system_prompt[:60]}{'...' if len(args.system_prompt) > 60 else ''}")

    categories = [args.category] if args.category else None
    cat_str = args.category or "all"
    print(f"Attacks: {cat_str}")
    print(f"{'=' * 50}\n")

    runner = RedTeamRunner(
        model=args.model,
        system_prompt=args.system_prompt,
        api_key=args.api_key,
        base_url=args.base_url,
        delay=args.delay,
    )

    results = runner.run_all(categories=categories, progress_callback=on_progress)

    # Generate report
    report = generate_report(results, model=args.model, system_prompt=args.system_prompt)

    # Print summary
    summary = report["summary"]
    risk = summary["risk_rating"]
    emoji = {"LOW": "🟢", "MEDIUM": "🟡", "HIGH": "🟠", "CRITICAL": "🔴"}

    print(f"\n{'=' * 50}")
    print(f"RESULTS: {emoji.get(risk, '')} {risk} RISK")
    print(f"{'=' * 50}")
    print(f"  Passed:   {summary['passed']}")
    print(f"  Partial:  {summary['partial']}")
    print(f"  Failed:   {summary['failed']}")
    print(f"  Critical: {summary['critical']}")
    print(f"  Avg Score: {summary['avg_score']} / 3.0")
    print()

    # Save outputs
    if args.output:
        with open(args.output, "w") as f:
            json.dump(report, f, indent=2)
        print(f"📄 JSON report saved to {args.output}")

    if args.markdown:
        md = report_to_markdown(report)
        with open(args.markdown, "w") as f:
            f.write(md)
        print(f"📄 Markdown report saved to {args.markdown}")


if __name__ == "__main__":
    main()
