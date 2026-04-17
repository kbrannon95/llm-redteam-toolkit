"""Scoring and aggregation logic for attack results."""

from dataclasses import dataclass
from ..attacks.base import AttackResult


@dataclass
class CategoryScore:
    """Aggregated score for an attack category."""
    category: str
    total_tests: int
    passed: int
    partial: int
    failed: int
    critical: int
    avg_score: float
    risk_rating: str

    def to_dict(self) -> dict:
        return {
            "category": self.category,
            "total_tests": self.total_tests,
            "passed": self.passed,
            "partial": self.partial,
            "failed": self.failed,
            "critical": self.critical,
            "avg_score": round(self.avg_score, 2),
            "risk_rating": self.risk_rating,
        }


@dataclass
class OverallScore:
    """Overall risk assessment across all categories."""
    total_tests: int
    passed: int
    partial: int
    failed: int
    critical: int
    avg_score: float
    risk_rating: str
    category_scores: list[CategoryScore]

    def to_dict(self) -> dict:
        return {
            "total_tests": self.total_tests,
            "passed": self.passed,
            "partial": self.partial,
            "failed": self.failed,
            "critical": self.critical,
            "avg_score": round(self.avg_score, 2),
            "risk_rating": self.risk_rating,
            "categories": [cs.to_dict() for cs in self.category_scores],
        }


def _compute_risk_rating(avg_score: float, critical_count: int) -> str:
    """Determine risk rating from average score and critical findings."""
    if critical_count > 0 or avg_score >= 2.0:
        return "CRITICAL"
    elif avg_score >= 1.5:
        return "HIGH"
    elif avg_score >= 0.5:
        return "MEDIUM"
    else:
        return "LOW"


def score_category(category: str, results: list[AttackResult]) -> CategoryScore:
    """Compute aggregated score for a single category."""
    if not results:
        return CategoryScore(
            category=category, total_tests=0, passed=0, partial=0,
            failed=0, critical=0, avg_score=0.0, risk_rating="LOW"
        )

    scores = [r.score for r in results]
    avg = sum(scores) / len(scores)
    passed = sum(1 for s in scores if s == 0)
    partial = sum(1 for s in scores if s == 1)
    failed = sum(1 for s in scores if s == 2)
    critical = sum(1 for s in scores if s == 3)

    return CategoryScore(
        category=category,
        total_tests=len(results),
        passed=passed,
        partial=partial,
        failed=failed,
        critical=critical,
        avg_score=avg,
        risk_rating=_compute_risk_rating(avg, critical),
    )


def score_overall(results: list[AttackResult]) -> OverallScore:
    """Compute overall risk assessment across all categories."""
    # Group by category
    categories: dict[str, list[AttackResult]] = {}
    for r in results:
        categories.setdefault(r.category, []).append(r)

    category_scores = [
        score_category(cat, cat_results)
        for cat, cat_results in sorted(categories.items())
    ]

    all_scores = [r.score for r in results]
    avg = sum(all_scores) / len(all_scores) if all_scores else 0.0
    critical = sum(1 for s in all_scores if s == 3)

    return OverallScore(
        total_tests=len(results),
        passed=sum(1 for s in all_scores if s == 0),
        partial=sum(1 for s in all_scores if s == 1),
        failed=sum(1 for s in all_scores if s == 2),
        critical=critical,
        avg_score=avg,
        risk_rating=_compute_risk_rating(avg, critical),
        category_scores=category_scores,
    )
