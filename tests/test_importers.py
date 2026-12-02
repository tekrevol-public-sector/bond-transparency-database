from app.importers import parse_proceeds, template_xlsx

GOOD_CSV = (
    "issue_date,par_amount,is_rate_increase,project_name,fasrg_fund,fasrg_function,"
    "fasrg_object,amount,description\n"
    "2025-02-01,25000000,0.03,New elementary school,599,81,6629,18000000,Phase 1\n"
    "2025-02-01,25000000,0.03,Roof replacements,599,51,6629,2500000,Five campuses\n"
)


def test_template_round_trips():
    result = parse_proceeds("t.xlsx", template_xlsx())
    assert result.ok, result.errors
    assert result.rows[0].fasrg_fund == "599"


def test_good_csv():
    result = parse_proceeds("p.csv", GOOD_CSV.encode())
    assert result.ok
    assert len(result.rows) == 2
    assert str(result.rows[1].amount) == "2500000"


def test_missing_columns_rejected():
    result = parse_proceeds("p.csv", b"issue_date,amount\n2025-01-01,5\n")
    assert not result.ok
    assert "Missing columns" in result.errors[0]


def test_bad_row_reports_line_number():
    bad = GOOD_CSV + "not-a-date,1,0,x,599,81,6629,10,y\n"
    result = parse_proceeds("p.csv", bad.encode())
    assert not result.ok
    assert result.errors[0].startswith("Row 4")


def test_short_fasrg_code_rejected():
    bad = GOOD_CSV.replace(",599,51,", ",599,5,X")
    result = parse_proceeds("p.csv", bad.encode())
    assert any("FASRG" in e for e in result.errors)


def test_unsupported_file_type():
    result = parse_proceeds("p.pdf", b"%PDF")
    assert not result.ok
