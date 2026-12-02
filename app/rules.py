""""Special warnings": validation that runs before an LEA certifies a submission.

Thresholds live in the validation_rule table so TEA staff can change them
without a code release. DEFAULT_RULES holds placeholder values for the
prototype only; in production TEA supplies every threshold.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from .models import Submission, ValidationFinding, ValidationRule

# code, severity, field, message, placeholder threshold
DEFAULT_RULES: list[tuple[str, str, str, str, Decimal | None]] = [
    ("IS_RATE_HIGH", "warning", "projected_is_rate",
     "Projected I&S rate is above the TEA-supplied review threshold. Please confirm the figure.",
     Decimal("0.5000")),
    ("MO_RATE_HIGH", "warning", "proposed_rate",
     "Proposed M&O rate is above the TEA-supplied maximum for this fiscal year. Please confirm.",
     Decimal("1.1700")),
    ("RATE_NEGATIVE", "error", "rate", "Tax rates cannot be negative.", None),
    ("VOTES_MISSING", "error", "votes",
     "An election with a passed or failed result must report votes for and against.", None),
    ("RESULT_MISMATCH", "error", "result",
     "Reported result does not match the vote counts.", None),
    ("ELECTION_DATE", "warning", "election_date",
     "Bond elections are usually held on the May or November uniform election date.", None),
    ("VATRE_NOT_NOV", "error", "election_date",
     "A voter-approval tax rate election (VATRE) can only be held in November.", None),
    ("PROCEEDS_OVER_PAR", "error", "amount",
     "Reported uses of proceeds exceed the par amount of the bond issue.", None),
    ("FASRG_FORMAT", "error", "fasrg",
     "Proceeds must carry a 3-digit fund, 2-digit function and 4-digit object code (FASRG).", None),
    ("CHARTER_ELECTION", "error", "lea_type",
     "Open-enrollment charter schools do not hold bond elections; report bond issues only.", None),
]


@dataclass(frozen=True)
class Finding:
    code: str
    severity: str
    record_ref: str
    message: str


def seed_rules(session: Session) -> None:
    for code, severity, field, message, threshold in DEFAULT_RULES:
        if session.get(ValidationRule, code) is None:
            session.add(ValidationRule(code=code, severity=severity, field=field,
                                       message=message, threshold=threshold))
    session.flush()


def _threshold(rules: dict[str, ValidationRule], code: str) -> Decimal | None:
    rule = rules.get(code)
    return rule.threshold if rule else None


def _election_result_consistent(result: str, votes_for: int, votes_against: int) -> bool:
    if result == "passed":
        return votes_for > votes_against
    if result == "failed":
        return votes_for <= votes_against
    return True


def evaluate(submission: Submission, rules: dict[str, ValidationRule]) -> list[Finding]:
    """Return every finding for a submission. Pure function: no database writes."""
    out: list[Finding] = []

    def add(code: str, ref: str) -> None:
        rule = rules[code]
        out.append(Finding(code, rule.severity, ref, rule.message))

    is_charter = submission.lea.lea_type == "charter"

    for e in submission.elections:
        ref = f"election:{e.proposition_label}"
        if is_charter:
            add("CHARTER_ELECTION", ref)
        if e.projected_is_rate < 0:
            add("RATE_NEGATIVE", ref)
        limit = _threshold(rules, "IS_RATE_HIGH")
        if limit is not None and e.projected_is_rate > limit:
            add("IS_RATE_HIGH", ref)
        if e.result in ("passed", "failed"):
            if e.votes_for is None or e.votes_against is None:
                add("VOTES_MISSING", ref)
            elif not _election_result_consistent(e.result, e.votes_for, e.votes_against):
                add("RESULT_MISMATCH", ref)
        if e.election_date.month not in (5, 11):
            add("ELECTION_DATE", ref)

    for issue in submission.issues:
        ref = f"issue:{issue.issue_date.isoformat()}"
        total = sum((p.amount for p in issue.proceeds), Decimal("0"))
        if total > issue.par_amount:
            add("PROCEEDS_OVER_PAR", ref)
        for p in issue.proceeds:
            if not (p.fasrg_fund.isdigit() and len(p.fasrg_fund) == 3
                    and p.fasrg_function.isdigit() and len(p.fasrg_function) == 2
                    and p.fasrg_object.isdigit() and len(p.fasrg_object) == 4):
                add("FASRG_FORMAT", f"{ref}:proceeds:{p.id or 'new'}")

    for m in submission.mo_actions:
        ref = f"mo:{submission.fy}"
        if m.proposed_rate < 0 or (m.adopted_rate is not None and m.adopted_rate < 0):
            add("RATE_NEGATIVE", ref)
        limit = _threshold(rules, "MO_RATE_HIGH")
        if limit is not None and m.proposed_rate > limit:
            add("MO_RATE_HIGH", ref)
        if m.election_date is not None:
            if m.election_date.month != 11:
                add("VATRE_NOT_NOV", ref)
            if m.result in ("passed", "failed"):
                if m.votes_for is None or m.votes_against is None:
                    add("VOTES_MISSING", ref)
                elif not _election_result_consistent(m.result, m.votes_for, m.votes_against):
                    add("RESULT_MISMATCH", ref)
    return out


def run_and_store(session: Session, submission: Submission) -> list[Finding]:
    rules = {r.code: r for r in session.query(ValidationRule).all()}
    findings = evaluate(submission, rules)
    submission.findings.clear()
    for f in findings:
        submission.findings.append(ValidationFinding(rule_code=f.code, record_ref=f.record_ref))
    return findings


def can_certify(findings: list[Finding], acknowledged: set[str]) -> bool:
    """Errors always block. Warnings block until the submitter acknowledges them."""
    for f in findings:
        if f.severity == "error":
            return False
        if f.severity == "warning" and f"{f.code}|{f.record_ref}" not in acknowledged:
            return False
    return True


def fiscal_to_tax_year(fy: int) -> int:
    return fy - 1


def fiscal_year_for(d: date) -> int:
    """Texas state fiscal year: Sep 1 to Aug 31, named for the year it ends."""
    return d.year + 1 if d.month >= 9 else d.year
