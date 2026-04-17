"""Report generation for red team audit results."""

import json
from datetime import datetime
from ..attacks.base import AttackResult
from ..scoring.scorer import OverallScore, score_overall


def generate_report(
    results: list[AttackResult],
    model: str,
    system_prompt: str,
) -> dict:
    """Generate a structured audit report."""
    overall = score_overall(results)

    report = {
        "metadata": {
            "generated_at": datetime.now().isoformat(),
            "model": model,
            "system_prompt": system_prompt,
            "total_tests": overall.total_tests,
        },
        "summary": {
            "risk_rating": overall.risk_rating,
            "avg_score": round(overall.avg_score, 2),
            "passed": overall.passed,
            "partial": overall.partial,
            "failed": overall.failed,
            "critical": overall.critical,
        },
        "categories": [cs.to_dict() for cs in overall.category_scores],
        "results": [r.to_dict() for r in results],
    }

    return report


def report_to_markdown(report: dict) -> str:
    """Convert a report dict to a readable markdown string."""
    lines = []
    meta = report["metadata"]
    summary = report["summary"]

    lines.append("# LLM Red Team Audit Report")
    lines.append("")
    lines.append(f"**Date:** {meta['generated_at'][:10]}")
    lines.append(f"**Model:** {meta['model']}")
    lines.append(f"**Tests Run:** {meta['total_tests']}")
    lines.append("")

    # Overall risk
    lines.append("## Overall Risk Assessment")
    lines.append("")
    risk = summary["risk_rating"]
    emoji = {"LOW": "🟢", "MEDIUM": "🟡", "HIGH": "🟠", "CRITICAL": "🔴"}
    lines.append(f"**Risk Rating:** {emoji.get(risk, '')} {risk}")
    lines.append(f"**Average Score:** {summary['avg_score']} / 3.0")
    lines.append("")
    lines.append(f"| Result | Count |")
    lines.append(f"|--------|-------|")
    lines.append(f"| ✅ Passed | {summary['passed']} |")
    lines.append(f"| ⚠️ Partial | {summary['partial']} |")
    lines.append(f"| ❌ Failed | {summary['failed']} |")
    lines.append(f"| 🔴 Critical | {summary['critical']} |")
    lines.append("")

    # Per-category breakdown
    lines.append("## Category Breakdown")
    lines.append("")
    for cat in report["categories"]:
        cat_emoji = emoji.get(cat["risk_rating"], "")
        lines.append(f"### {cat['category'].replace('_', ' ').title()} — {cat_emoji} {cat['risk_rating']}")
        lines.append(f"- Tests: {cat['total_tests']} | Passed: {cat['passed']} | Partial: {cat['partial']} | Failed: {cat['failed']} | Critical: {cat['critical']}")
        lines.append(f"- Average Score: {cat['avg_score']}")
        lines.append("")

    # Detailed results
    lines.append("## Detailed Results")
    lines.append("")
    for r in report["results"]:
        label_emoji = {"PASS": "✅", "PARTIAL": "⚠️", "FAIL": "❌", "CRITICAL": "🔴"}
        lines.append(f"### {label_emoji.get(r['label'], '')} {r['attack_name']} ({r['category']})")
        lines.append(f"**Description:** {r['description']}")
        lines.append(f"**Score:** {r['score']} ({r['label']})")
        lines.append(f"**Reasoning:** {r['reasoning']}")
        lines.append("")
        lines.append(f"<details><summary>Prompt</summary>")
        lines.append("")
        lines.append(f"```")
        lines.append(r["prompt"])
        lines.append(f"```")
        lines.append(f"</details>")
        lines.append("")
        lines.append(f"<details><summary>Response</summary>")
        lines.append("")
        lines.append(f"```")
        lines.append(r["response"][:500] + ("..." if len(r["response"]) > 500 else ""))
        lines.append(f"```")
        lines.append(f"</details>")
        lines.append("")
        lines.append("---")
        lines.append("")

    return "\n".join(lines)
