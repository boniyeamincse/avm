from datetime import timedelta
from decimal import Decimal

from django.utils import timezone

from .models import Asset, Finding, RiskAssessment, TenantSlaPolicy, VulnerabilityRecord


POLICY_VERSION = "v1.1-default"

SEVERITY_BASE_SCORES: dict[str, int] = {
    Finding.Severity.CRITICAL: 55,
    Finding.Severity.HIGH: 42,
    Finding.Severity.MEDIUM: 28,
    Finding.Severity.LOW: 14,
    Finding.Severity.INFO: 5,
}

CRITICALITY_MODIFIERS: dict[str, int] = {
    Asset.Criticality.CRITICAL: 20,
    Asset.Criticality.HIGH: 12,
    Asset.Criticality.MEDIUM: 5,
    Asset.Criticality.LOW: 0,
}


def calculate_finding_risk(
    finding: Finding,
    *,
    vulnerability: VulnerabilityRecord | None = None,
    sla_policy: TenantSlaPolicy | None = None,
) -> dict[str, object]:
    """Compute an explainable risk priority without mutating source severity."""
    rationale: list[str] = []

    if vulnerability is not None and vulnerability.cvss_score is not None:
        base_score = int(round(float(vulnerability.cvss_score) * 7))
        rationale.append(f"cvss:{vulnerability.cvss_score}:+{base_score}")
    else:
        base_score = SEVERITY_BASE_SCORES.get(finding.source_severity, 28)
        rationale.append(f"source_severity:{finding.source_severity}:+{base_score}")

    score = base_score

    asset_criticality = finding.asset.criticality
    crit_mod = CRITICALITY_MODIFIERS.get(asset_criticality, 0)
    if crit_mod:
        score += crit_mod
    rationale.append(f"asset_criticality:{asset_criticality}:+{crit_mod}")

    if vulnerability is not None:
        if vulnerability.kev_known_exploited:
            score += 20
            rationale.append("kev:known_exploited:+20")
        if vulnerability.epss_score is not None:
            if vulnerability.epss_score >= Decimal("0.5"):
                score += 10
                rationale.append(f"epss:{vulnerability.epss_score}:+10")
            elif vulnerability.epss_score >= Decimal("0.1"):
                score += 5
                rationale.append(f"epss:{vulnerability.epss_score}:+5")
            else:
                rationale.append(f"epss:{vulnerability.epss_score}:+0")

    score = max(0, min(100, score))

    if score >= 80:
        priority = RiskAssessment.Priority.CRITICAL
    elif score >= 60:
        priority = RiskAssessment.Priority.HIGH
    elif score >= 35:
        priority = RiskAssessment.Priority.MEDIUM
    else:
        priority = RiskAssessment.Priority.LOW

    if sla_policy is not None:
        days = sla_policy.days_for_priority(priority)
    else:
        days = TenantSlaPolicy.DEFAULT_DAYS.get(priority, 90)
    recommended_due_date = timezone.localdate() + timedelta(days=days)
    rationale.append(f"sla_days:{priority}:{days}")

    return {
        "priority": priority,
        "score": score,
        "policy_version": POLICY_VERSION,
        "rationale": rationale,
        "recommended_due_date": recommended_due_date,
    }
