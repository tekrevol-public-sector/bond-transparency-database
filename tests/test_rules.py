from datetime import date
from decimal import Decimal

from app.models import (BondElection, BondIssue, EscRegion, FiscalYear, Lea, MoTaxAction,
                        ProceedsEntry, Submission, ValidationRule)
from app.rules import can_certify, evaluate, fiscal_to_tax_year, fiscal_year_for, run_and_store


def make_submission(session, lea_type="district"):
    session.add(EscRegion(region_number=13, name="Region 13", headquarters_city="Austin"))
    lea = Lea(cdn="999901", name="Sample ISD", lea_type=lea_type, esc_region=13,
              county="Sample", latitude=Decimal("30.2"), longitude=Decimal("-97.7"))
    session.add_all([lea, FiscalYear(fy=2025, collection_opens=date(2025, 9, 1),
                                     collection_closes=date(2025, 12, 1))])
    sub = Submission(cdn="999901", fy=2025, lea=lea)
    session.add(sub)
    session.flush()
    return sub


def rules(session):
    return {r.code: r for r in session.query(ValidationRule).all()}


def election(**kw):
    base = dict(election_date=date(2024, 11, 5), proposition_label="A",
                ballot_language="Sample", principal_amount=Decimal("1000000"),
                projected_is_rate=Decimal("0.2500"), votes_for=600, votes_against=400,
                result="passed")
    base.update(kw)
    return BondElection(**base)


def codes(findings):
    return {f.code for f in findings}


def test_clean_district_submission_has_no_findings(session):
    sub = make_submission(session)
    sub.elections.append(election())
    assert evaluate(sub, rules(session)) == []


def test_high_is_rate_is_a_warning_not_an_error(session):
    sub = make_submission(session)
    sub.elections.append(election(projected_is_rate=Decimal("0.6200")))
    f = evaluate(sub, rules(session))
    assert codes(f) == {"IS_RATE_HIGH"}
    assert f[0].severity == "warning"


def test_threshold_comes_from_data_not_code(session):
    sub = make_submission(session)
    sub.elections.append(election(projected_is_rate=Decimal("0.6200")))
    session.get(ValidationRule, "IS_RATE_HIGH").threshold = Decimal("0.7000")
    assert evaluate(sub, rules(session)) == []


def test_result_must_match_votes(session):
    sub = make_submission(session)
    sub.elections.append(election(votes_for=300, votes_against=700, result="passed"))
    assert "RESULT_MISMATCH" in codes(evaluate(sub, rules(session)))


def test_missing_votes_on_decided_election(session):
    sub = make_submission(session)
    sub.elections.append(election(votes_for=None, votes_against=None))
    assert "VOTES_MISSING" in codes(evaluate(sub, rules(session)))


def test_off_cycle_election_date_warns(session):
    sub = make_submission(session)
    sub.elections.append(election(election_date=date(2025, 3, 1)))
    assert "ELECTION_DATE" in codes(evaluate(sub, rules(session)))


def test_vatre_must_be_in_november(session):
    sub = make_submission(session)
    sub.mo_actions.append(MoTaxAction(proposed_rate=Decimal("0.8000"),
                                      election_date=date(2025, 5, 3),
                                      votes_for=10, votes_against=5, result="passed"))
    assert "VATRE_NOT_NOV" in codes(evaluate(sub, rules(session)))


def test_charter_cannot_report_elections(session):
    sub = make_submission(session, lea_type="charter")
    sub.elections.append(election())
    assert "CHARTER_ELECTION" in codes(evaluate(sub, rules(session)))


def test_proceeds_cannot_exceed_par_and_need_fasrg_codes(session):
    sub = make_submission(session)
    issue = BondIssue(issue_date=date(2025, 2, 1), par_amount=Decimal("100000"))
    issue.proceeds.append(ProceedsEntry(fasrg_fund="599", fasrg_function="81",
                                        fasrg_object="6629", amount=Decimal("90000")))
    issue.proceeds.append(ProceedsEntry(fasrg_fund="59", fasrg_function="81",
                                        fasrg_object="6629", amount=Decimal("20000")))
    sub.issues.append(issue)
    assert {"PROCEEDS_OVER_PAR", "FASRG_FORMAT"} <= codes(evaluate(sub, rules(session)))


def test_errors_block_and_warnings_need_acknowledgement(session):
    sub = make_submission(session)
    sub.elections.append(election(projected_is_rate=Decimal("0.6200")))
    findings = run_and_store(session, sub)
    assert not can_certify(findings, set())
    assert can_certify(findings, {"IS_RATE_HIGH|election:A"})
    assert len(sub.findings) == 1


def test_fiscal_and_tax_year_helpers():
    assert fiscal_to_tax_year(2025) == 2024
    assert fiscal_year_for(date(2024, 9, 1)) == 2025
    assert fiscal_year_for(date(2025, 8, 31)) == 2025
