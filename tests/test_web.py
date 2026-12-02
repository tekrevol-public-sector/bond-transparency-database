from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import main
from app.db import get_session, init_db
from app.models import AuditEvent, CorrectionRequest, Lea
from app.seed import seed

GOOD_CSV = (
    "issue_date,par_amount,is_rate_increase,project_name,fasrg_fund,fasrg_function,"
    "fasrg_object,amount,description\n"
    "2025-02-01,1000000,0.02,Roofs,599,51,6629,400000,Five campuses\n"
)


@pytest.fixture()
def client():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    init_db(engine)
    Session = sessionmaker(bind=engine, expire_on_commit=False)
    with Session() as s:
        seed(s, n_leas=24)

    def override():
        s = Session()
        try:
            yield s
        finally:
            s.close()

    main.app.dependency_overrides[get_session] = override
    with TestClient(main.app) as c:
        c.Session = Session
        yield c
    main.app.dependency_overrides.clear()


def sign_in(client, email):
    return client.post("/login", data={"email": email, "password": "prototype-only"},
                       follow_redirects=False)


def test_home_and_security_headers(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "Strict-Transport-Security" in r.headers
    assert 'lang="en"' in r.text and "Skip to main content" in r.text


def test_search_by_name_and_region(client):
    r = client.get("/", params={"q": "Cedar"})
    assert "Cedar" in r.text
    data = client.get("/api/leas", params={"region": 13}).json()
    assert data and all(item["region"] == 13 for item in data)


def test_lea_detail_shows_fy_and_tax_year(client):
    with client.Session() as s:
        cdn = s.query(Lea).first().cdn
    r = client.get(f"/lea/{cdn}")
    assert r.status_code == 200
    assert "FY2025 (tax year 2024)" in r.text


def test_unknown_lea_is_404(client):
    assert client.get("/lea/000000").status_code == 404


def test_reports_statewide_and_region_csv(client):
    assert client.get("/reports").status_code == 200
    r = client.get("/reports/statewide.csv")
    assert r.headers["content-type"].startswith("text/csv")
    assert r.text.splitlines()[0].startswith("cdn,lea_name")
    region = client.get("/reports/region-13.csv").text.splitlines()
    assert all(",13," in line for line in region[1:])


def test_correction_request_flow(client):
    with client.Session() as s:
        cdn = s.query(Lea).first().cdn
    r = client.post(f"/lea/{cdn}/corrections", data={
        "fy": 2025, "field_path": "Proposition A votes for", "proposed_value": "5,120",
        "justification": "Canvass report", "requester_email": "resident@example.org"},
        follow_redirects=False)
    assert r.status_code == 303
    assert client.get("/review").status_code == 403  # not signed in
    sign_in(client, "reviewer@example.org")
    with client.Session() as s:
        cid = s.query(CorrectionRequest).one().id
    client.post(f"/review/{cid}", data={"decision": "accepted"})
    with client.Session() as s:
        assert s.get(CorrectionRequest, cid).status == "accepted"
        assert s.query(AuditEvent).filter_by(action="correction.accepted").count() == 1


def test_bad_password_rejected(client):
    r = client.post("/login", data={"email": "submitter@example.org", "password": "wrong"})
    assert "incorrect" in r.text


def test_submitter_survey_and_upload(client):
    assert sign_in(client, "submitter@example.org").status_code == 303
    client.post("/survey", data={"answer": "district"})
    assert "bond election" in client.get("/survey").text
    r = client.post("/upload", files={"file": ("p.csv", GOOD_CSV, "text/csv")})
    assert "1 row saved" in r.text


def test_upload_rejects_bad_file(client):
    sign_in(client, "submitter@example.org")
    r = client.post("/upload", files={"file": ("p.csv", "issue_date,amount\nx,1\n", "text/csv")})
    assert "was not saved" in r.text


def test_reviewer_pages_need_reviewer_role(client):
    sign_in(client, "submitter@example.org")
    assert client.get("/review").status_code == 403


def test_template_download(client):
    r = client.get("/template/proceeds.xlsx")
    assert r.status_code == 200 and r.content[:2] == b"PK"
