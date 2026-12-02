import pytest

from app.survey import START, STEPS, SurveyError, next_step, validate_graph, walk


def test_graph_is_complete_and_reachable():
    validate_graph()


def test_district_full_path():
    path = walk({"lea_type": "district", "d_bond_election": "yes", "d_bond_issued": "yes",
                 "d_mo": "yes", "d_vatre": "yes"})
    assert path == ["lea_type", "d_bond_election", "d_election_form", "d_bond_issued",
                    "d_proceeds_upload", "d_mo", "d_vatre", "d_vatre_form", "review"]


def test_district_nothing_to_report_goes_straight_to_review():
    path = walk({"lea_type": "district", "d_bond_election": "no", "d_bond_issued": "no",
                 "d_mo": "no"})
    assert path[-1] == "review"
    assert "d_election_form" not in path


def test_charter_path_never_asks_about_elections():
    path = walk({"lea_type": "charter", "c_bond_issued": "yes"})
    assert path == ["lea_type", "c_bond_issued", "c_projects_form", "c_proceeds_upload", "review"]
    assert not any(STEPS[s].key.startswith("d_") for s in path)


def test_invalid_answer_is_rejected():
    with pytest.raises(SurveyError):
        next_step(START, "university")


def test_missing_answer_is_rejected():
    with pytest.raises(SurveyError):
        next_step("d_bond_election")
