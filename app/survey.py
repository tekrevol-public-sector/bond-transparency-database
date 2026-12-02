"""Branching LEA survey.

The survey is a small graph: each step asks one question, and the answer picks
the next step. District and charter paths differ, as the statute requires
different data from each. The definition is plain data so TEA can review it
and so it can be rendered as accessible HTML forms.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Step:
    key: str
    prompt: str
    kind: str  # choice | yesno | upload | form | done
    options: tuple[str, ...] = ()
    next: dict[str, str] = field(default_factory=dict)  # answer -> next key
    default_next: str | None = None
    help: str = ""


STEPS: dict[str, Step] = {s.key: s for s in [
    Step("lea_type", "What type of local education agency are you reporting for?", "choice",
         options=("district", "charter"),
         next={"district": "d_bond_election", "charter": "c_bond_issued"},
         help="Open-enrollment charter schools, including charter districts, choose 'charter'."),

    # District path
    Step("d_bond_election", "Did the district hold, or does it plan, a bond election in this fiscal year?",
         "yesno", next={"yes": "d_election_form", "no": "d_bond_issued"}),
    Step("d_election_form", "Bond election details: ballot language, projected I&S rate, results and projects.",
         "form", default_next="d_bond_issued"),
    Step("d_bond_issued", "Did the district issue bonds in this fiscal year?",
         "yesno", next={"yes": "d_proceeds_upload", "no": "d_mo"}),
    Step("d_proceeds_upload", "Upload the bond issue and use-of-proceeds template (Excel or CSV).",
         "upload", default_next="d_mo"),
    Step("d_mo", "Did the district propose or adopt a maintenance and operations (M&O) tax rate?",
         "yesno", next={"yes": "d_vatre", "no": "review"}),
    Step("d_vatre", "Was the M&O rate subject to a voter-approval tax rate election (VATRE)?",
         "yesno", next={"yes": "d_vatre_form", "no": "d_mo_form"},
         help="VATREs are held only on the November uniform election date."),
    Step("d_vatre_form", "VATRE details: ballot language, proposed rate and results.", "form",
         default_next="review"),
    Step("d_mo_form", "Proposed and adopted M&O tax rate.", "form", default_next="review"),

    # Charter path (no elections; FASRG-coded accounting of proceeds)
    Step("c_bond_issued", "Were bonds issued for the charter school in this fiscal year?",
         "yesno", next={"yes": "c_projects_form", "no": "review"}),
    Step("c_projects_form", "List the projects to be funded with the bond.", "form",
         default_next="c_proceeds_upload"),
    Step("c_proceeds_upload", "Upload the use-of-proceeds template coded to FASRG fund, function and object.",
         "upload", default_next="review"),

    Step("review", "Review warnings, then certify the submission.", "done"),
]}

START = "lea_type"


class SurveyError(ValueError):
    pass


def next_step(current: str, answer: str | None = None) -> str:
    step = STEPS.get(current)
    if step is None:
        raise SurveyError(f"Unknown step: {current}")
    if step.kind in ("choice", "yesno"):
        if answer is None:
            raise SurveyError(f"Step {current} needs an answer")
        allowed = step.options if step.kind == "choice" else ("yes", "no")
        if answer not in allowed:
            raise SurveyError(f"'{answer}' is not a valid answer for {current}")
        return step.next[answer]
    if step.kind == "done":
        return current
    assert step.default_next is not None
    return step.default_next


def walk(answers: dict[str, str]) -> list[str]:
    """Return the ordered path of steps that a set of answers produces."""
    path = [START]
    current = START
    for _ in range(len(STEPS) + 1):
        step = STEPS[current]
        if step.kind == "done":
            return path
        current = next_step(current, answers.get(current))
        path.append(current)
    raise SurveyError("Survey graph has a cycle")


def validate_graph() -> None:
    """Every step must be reachable and every edge must point at a real step."""
    for step in STEPS.values():
        targets = list(step.next.values()) + ([step.default_next] if step.default_next else [])
        for t in targets:
            if t not in STEPS:
                raise SurveyError(f"{step.key} points at missing step {t}")
    reachable, frontier = {START}, [START]
    while frontier:
        s = STEPS[frontier.pop()]
        for t in list(s.next.values()) + ([s.default_next] if s.default_next else []):
            if t not in reachable:
                reachable.add(t)
                frontier.append(t)
    missing = set(STEPS) - reachable
    if missing:
        raise SurveyError(f"Unreachable steps: {sorted(missing)}")
