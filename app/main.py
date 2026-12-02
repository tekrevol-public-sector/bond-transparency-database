"""Web application: public transparency site, LEA submission, corrections, reports."""
from __future__ import annotations

import csv
import io
from contextlib import asynccontextmanager
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import or_
from sqlalchemy.orm import Session, selectinload
from starlette.middleware.sessions import SessionMiddleware

from . import survey
from .auth import SESSION_SECRET, has_role, verify_password
from .db import get_session, init_db
from .importers import parse_proceeds, template_xlsx
from .models import (AuditEvent, BondElection, BondIssue, CorrectionRequest, EscRegion, Lea,
                     ProceedsEntry, Submission, UserAccount)
from .rules import fiscal_to_tax_year, run_and_store

HERE = Path(__file__).parent


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Bond Transparency Database (prototype)", lifespan=lifespan)
app.add_middleware(SessionMiddleware, secret_key=SESSION_SECRET, same_site="strict", https_only=False)
app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
templates = Jinja2Templates(directory=HERE / "templates")
templates.env.filters["money"] = lambda v: "" if v is None else f"${Decimal(v):,.0f}"
templates.env.filters["rate"] = lambda v: "" if v is None else f"${Decimal(v):.4f}"


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "same-origin"
    return response


def current_user(request: Request, db: Session = Depends(get_session)) -> UserAccount | None:
    uid = request.session.get("uid")
    return db.get(UserAccount, uid) if uid else None


def require(role: str):
    def dep(user: UserAccount | None = Depends(current_user)) -> UserAccount:
        if user is None or not has_role(user.role, role):
            raise HTTPException(status_code=403, detail="Sign in with an account that has access.")
        return user
    return dep


def audit(db: Session, user: UserAccount | None, action: str, entity: str, entity_id: str,
          detail: str = "") -> None:
    db.add(AuditEvent(user_id=user.id if user else None, action=action, entity=entity,
                      entity_id=entity_id, detail=detail))


def render(request: Request, name: str, **ctx) -> HTMLResponse:
    ctx.setdefault("user_email", request.session.get("email"))
    return templates.TemplateResponse(request, name, ctx)


# ---------------------------------------------------------------- public site
def search_leas(db: Session, q: str = "", region: int | None = None):
    query = db.query(Lea).filter(Lea.active.is_(True))
    if q:
        like = f"%{q.strip()}%"
        query = query.filter(or_(Lea.name.ilike(like), Lea.cdn.like(like)))
    if region:
        query = query.filter(Lea.esc_region == region)
    return query.order_by(Lea.name).all()


@app.get("/", response_class=HTMLResponse)
def home(request: Request, q: str = "", region: int | None = None, db: Session = Depends(get_session)):
    regions = db.query(EscRegion).order_by(EscRegion.region_number).all()
    results = search_leas(db, q, region) if (q or region) else []
    return render(request, "home.html", regions=regions, results=results, q=q, region=region)


@app.get("/api/leas")
def api_leas(q: str = "", region: int | None = None, db: Session = Depends(get_session)):
    return JSONResponse([
        {"cdn": l.cdn, "name": l.name, "type": l.lea_type, "region": l.esc_region,
         "lat": float(l.latitude), "lon": float(l.longitude)}
        for l in search_leas(db, q, region)
    ])


def load_submission(db: Session, cdn: str, fy: int) -> Submission | None:
    return (db.query(Submission)
            .options(selectinload(Submission.elections).selectinload(BondElection.projects),
                     selectinload(Submission.issues).selectinload(BondIssue.proceeds),
                     selectinload(Submission.mo_actions))
            .filter_by(cdn=cdn, fy=fy).one_or_none())


@app.get("/lea/{cdn}", response_class=HTMLResponse)
def lea_detail(request: Request, cdn: str, fy: int = 2025, db: Session = Depends(get_session)):
    lea = db.get(Lea, cdn)
    if lea is None:
        raise HTTPException(404, "LEA not found")
    sub = load_submission(db, cdn, fy)
    return render(request, "lea.html", lea=lea, sub=sub, fy=fy, ty=fiscal_to_tax_year(fy))


@app.post("/lea/{cdn}/corrections")
def propose_correction(request: Request, cdn: str, fy: int = Form(...), field_path: str = Form(...),
                       proposed_value: str = Form(...), justification: str = Form(...),
                       requester_email: str = Form(...), db: Session = Depends(get_session)):
    if db.get(Lea, cdn) is None:
        raise HTTPException(404, "LEA not found")
    cr = CorrectionRequest(cdn=cdn, fy=fy, field_path=field_path[:120],
                           proposed_value=proposed_value[:2000], justification=justification[:4000],
                           requester_email=requester_email[:160])
    db.add(cr)
    db.flush()
    audit(db, None, "correction.submitted", "correction_request", str(cr.id))
    db.commit()
    return RedirectResponse(f"/lea/{cdn}?fy={fy}&submitted=1", status_code=303)


# ---------------------------------------------------------------- reports
REPORT_COLUMNS = ["cdn", "lea_name", "lea_type", "esc_region", "fiscal_year", "tax_year",
                  "bond_elections", "bonds_authorized", "bonds_issued_par", "proceeds_reported",
                  "max_projected_is_rate", "adopted_mo_rate"]


def report_rows(db: Session, fy: int, region: int | None = None):
    q = (db.query(Submission).join(Lea)
         .options(selectinload(Submission.elections), selectinload(Submission.issues)
                  .selectinload(BondIssue.proceeds), selectinload(Submission.mo_actions))
         .filter(Submission.fy == fy))
    if region:
        q = q.filter(Lea.esc_region == region)
    for s in q.order_by(Lea.name).all():
        passed = [e for e in s.elections if e.result == "passed"]
        yield {
            "cdn": s.cdn, "lea_name": s.lea.name, "lea_type": s.lea.lea_type,
            "esc_region": s.lea.esc_region, "fiscal_year": fy, "tax_year": fiscal_to_tax_year(fy),
            "bond_elections": len(s.elections),
            "bonds_authorized": sum((e.principal_amount for e in passed), Decimal(0)),
            "bonds_issued_par": sum((i.par_amount for i in s.issues), Decimal(0)),
            "proceeds_reported": sum((p.amount for i in s.issues for p in i.proceeds), Decimal(0)),
            "max_projected_is_rate": max((e.projected_is_rate for e in s.elections), default=""),
            "adopted_mo_rate": next((m.adopted_rate for m in s.mo_actions if m.adopted_rate), ""),
        }


@app.get("/reports", response_class=HTMLResponse)
def reports(request: Request, fy: int = 2025, db: Session = Depends(get_session)):
    totals: dict[int, dict[str, Decimal]] = defaultdict(lambda: defaultdict(Decimal))
    for row in report_rows(db, fy):
        t = totals[row["esc_region"]]
        t["leas"] += 1
        t["authorized"] += row["bonds_authorized"]
        t["issued"] += row["bonds_issued_par"]
    regions = db.query(EscRegion).order_by(EscRegion.region_number).all()
    return render(request, "reports.html", regions=regions, totals=totals, fy=fy)


@app.get("/reports/{scope}.csv")
def report_csv(scope: str, fy: int = 2025, db: Session = Depends(get_session)):
    region = None
    if scope.startswith("region-"):
        region = int(scope.removeprefix("region-"))
    elif scope != "statewide":
        raise HTTPException(404, "Unknown report")
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=REPORT_COLUMNS)
    w.writeheader()
    for row in report_rows(db, fy, region):
        w.writerow(row)
    return Response(buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="bond-report-{scope}-FY{fy}.csv"'})


# ---------------------------------------------------------------- sign-in
@app.get("/login", response_class=HTMLResponse)
def login_form(request: Request):
    return render(request, "login.html", error=None)


@app.post("/login")
def login(request: Request, email: str = Form(...), password: str = Form(...),
          db: Session = Depends(get_session)):
    user = db.query(UserAccount).filter_by(email=email.strip().lower()).one_or_none()
    if user is None or not verify_password(password, user.password_hash):
        return render(request, "login.html", error="Email or password is incorrect.")
    request.session.update({"uid": user.id, "email": user.email, "role": user.role})
    audit(db, user, "user.signin", "user_account", str(user.id))
    db.commit()
    return RedirectResponse("/survey" if user.role == "submitter" else "/review", status_code=303)


@app.post("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/", status_code=303)


# ---------------------------------------------------------------- LEA survey and upload
@app.get("/survey", response_class=HTMLResponse)
def survey_view(request: Request, user: UserAccount = Depends(require("submitter"))):
    key = request.session.get("survey_step", survey.START)
    return render(request, "survey.html", step=survey.STEPS[key],
                  path=request.session.get("survey_path", [survey.START]))


@app.post("/survey")
def survey_answer(request: Request, answer: str = Form(""), restart: str = Form(""),
                  user: UserAccount = Depends(require("submitter"))):
    if restart:
        request.session["survey_step"] = survey.START
        request.session["survey_path"] = [survey.START]
        return RedirectResponse("/survey", status_code=303)
    key = request.session.get("survey_step", survey.START)
    try:
        nxt = survey.next_step(key, answer or None)
    except survey.SurveyError as exc:
        return render(request, "survey.html", step=survey.STEPS[key], error=str(exc),
                      path=request.session.get("survey_path", [survey.START]))
    request.session["survey_step"] = nxt
    request.session["survey_path"] = request.session.get("survey_path", [survey.START]) + [nxt]
    return RedirectResponse("/survey", status_code=303)


@app.get("/template/proceeds.xlsx")
def download_template():
    return Response(template_xlsx(),
                    media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": 'attachment; filename="proceeds-template.xlsx"'})


@app.post("/upload")
async def upload(request: Request, fy: int = Form(2025), file: UploadFile = File(...),
                 user: UserAccount = Depends(require("submitter")), db: Session = Depends(get_session)):
    content = await file.read()
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(413, "File is larger than 5 MB.")
    result = parse_proceeds(file.filename or "", content)
    if not result.ok:
        return render(request, "upload_result.html", errors=result.errors, findings=[])
    sub = db.query(Submission).filter_by(cdn=user.cdn, fy=fy).one_or_none()
    if sub is None:
        sub = Submission(cdn=user.cdn, fy=fy)
        db.add(sub)
    issues: dict[tuple, BondIssue] = {}
    for r in result.rows:
        k = (r.issue_date, r.par_amount)
        if k not in issues:
            issues[k] = BondIssue(issue_date=r.issue_date, par_amount=r.par_amount,
                                  is_rate_increase=r.is_rate_increase)
            sub.issues.append(issues[k])
        issues[k].proceeds.append(ProceedsEntry(fasrg_fund=r.fasrg_fund, fasrg_function=r.fasrg_function,
                                                fasrg_object=r.fasrg_object, amount=r.amount,
                                                description=r.description or r.project_name))
    db.flush()
    findings = run_and_store(db, sub)
    audit(db, user, "upload.proceeds", "submission", str(sub.id), f"{len(result.rows)} rows")
    db.commit()
    return render(request, "upload_result.html", errors=[], findings=findings, rows=len(result.rows))


# ---------------------------------------------------------------- TEA review
@app.get("/review", response_class=HTMLResponse)
def review_queue(request: Request, user: UserAccount = Depends(require("tea_reviewer")),
                 db: Session = Depends(get_session)):
    items = db.query(CorrectionRequest).order_by(CorrectionRequest.created_at.desc()).all()
    return render(request, "review.html", items=items)


@app.post("/review/{cid}")
def review_decide(cid: int, decision: str = Form(...), user: UserAccount = Depends(require("tea_reviewer")),
                  db: Session = Depends(get_session)):
    cr = db.get(CorrectionRequest, cid)
    if cr is None or decision not in ("accepted", "rejected"):
        raise HTTPException(400, "Invalid request")
    cr.status, cr.reviewed_by = decision, user.id
    audit(db, user, f"correction.{decision}", "correction_request", str(cid))
    db.commit()
    return RedirectResponse("/review", status_code=303)


@app.get("/healthz")
def healthz():
    return {"status": "ok"}
