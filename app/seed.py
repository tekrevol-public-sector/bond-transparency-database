"""Load synthetic sample data.

Every LEA, CDN, amount and vote count here is invented for demonstration.
Region numbers and headquarters cities follow the 20 Texas ESC regions.
"""
from __future__ import annotations

import random
from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from .auth import hash_password
from .db import SessionLocal, init_db
from .models import (BondElection, BondIssue, BondProject, EscRegion, FiscalYear, Lea,
                     MoTaxAction, ProceedsEntry, Submission, UserAccount)
from .rules import seed_rules

REGIONS = [
    (1, "Edinburg"), (2, "Corpus Christi"), (3, "Victoria"), (4, "Houston"), (5, "Beaumont"),
    (6, "Huntsville"), (7, "Kilgore"), (8, "Mount Pleasant"), (9, "Wichita Falls"),
    (10, "Richardson"), (11, "Fort Worth"), (12, "Waco"), (13, "Austin"), (14, "Abilene"),
    (15, "San Angelo"), (16, "Amarillo"), (17, "Lubbock"), (18, "Midland"), (19, "El Paso"),
    (20, "San Antonio"),
]
# Approximate region centers, used only to place synthetic LEAs on the map.
CENTERS = {
    1: (26.3, -98.2), 2: (27.8, -97.4), 3: (28.8, -97.0), 4: (29.8, -95.4), 5: (30.1, -94.1),
    6: (30.7, -95.6), 7: (32.4, -94.9), 8: (33.2, -95.0), 9: (33.9, -98.5), 10: (32.9, -96.7),
    11: (32.8, -97.3), 12: (31.5, -97.1), 13: (30.3, -97.7), 14: (32.4, -99.7), 15: (31.5, -100.4),
    16: (35.2, -101.8), 17: (33.6, -101.9), 18: (32.0, -102.1), 19: (31.8, -106.4), 20: (29.4, -98.5),
}
PREFIXES = ["Cedar", "Mesa", "Live Oak", "Prairie", "Red River", "Bluebonnet", "Pecan",
            "Caprock", "Brazos", "Lone Pine", "Coastal", "Mesquite", "Granite", "Sabine"]


def seed(session: Session, n_leas: int = 60, rng_seed: int = 7) -> None:
    rng = random.Random(rng_seed)
    seed_rules(session)
    for number, city in REGIONS:
        session.add(EscRegion(region_number=number, name=f"Region {number}", headquarters_city=city))
    for fy in range(2025, 2030):
        session.add(FiscalYear(fy=fy, collection_opens=date(fy, 9, 1),
                               collection_closes=date(fy, 12, 15)))
    session.flush()

    leas = []
    for i in range(n_leas):
        region = REGIONS[i % 20][0]
        lat, lon = CENTERS[region]
        charter = i % 6 == 5
        name = f"{PREFIXES[i % len(PREFIXES)]} {'Academy' if charter else 'ISD'} (sample {i + 1})"
        lea = Lea(cdn=f"9{i:05d}", name=name, lea_type="charter" if charter else "district",
                  esc_region=region, county="Sample County",
                  latitude=Decimal(str(round(lat + rng.uniform(-0.6, 0.6), 4))),
                  longitude=Decimal(str(round(lon + rng.uniform(-0.6, 0.6), 4))))
        session.add(lea)
        leas.append(lea)
    session.flush()

    for lea in leas:
        sub = Submission(cdn=lea.cdn, fy=2025, status="accepted")
        session.add(sub)
        if lea.lea_type == "district" and rng.random() < 0.6:
            principal = Decimal(rng.randrange(20, 400)) * Decimal("1000000")
            votes_for, votes_against = rng.randrange(800, 9000), rng.randrange(500, 8000)
            e = BondElection(election_date=date(2024, 11, 5), proposition_label="A",
                             ballot_language=(f"The issuance of ${principal:,.0f} of bonds for the "
                                              "construction, acquisition and equipment of school "
                                              "facilities, and levying the tax in payment thereof."),
                             principal_amount=principal,
                             projected_is_rate=Decimal(str(round(rng.uniform(0.15, 0.45), 4))),
                             votes_for=votes_for, votes_against=votes_against,
                             result="passed" if votes_for > votes_against else "failed")
            sub.elections.append(e)
            e.projects.append(BondProject(name="New elementary school", project_type="new",
                                          budget=principal * Decimal("0.6"), size_sq_ft=Decimal(95000)))
            e.projects.append(BondProject(name="Safety and security upgrades", project_type="renovation",
                                          budget=principal * Decimal("0.4")))
            if e.result == "passed":
                issue = BondIssue(issue_date=date(2025, 3, 1), par_amount=principal / 2,
                                  is_rate_increase=Decimal("0.0200"))
                issue.proceeds.append(ProceedsEntry(fasrg_fund="599", fasrg_function="81",
                                                    fasrg_object="6629", amount=principal / 4,
                                                    description="Construction, phase 1"))
                sub.issues.append(issue)
        if lea.lea_type == "charter" and rng.random() < 0.5:
            par = Decimal(rng.randrange(5, 60)) * Decimal("1000000")
            issue = BondIssue(issue_date=date(2025, 1, 15), par_amount=par)
            issue.proceeds.append(ProceedsEntry(fasrg_fund="599", fasrg_function="81",
                                                fasrg_object="6629", amount=par * Decimal("0.7"),
                                                description="Campus acquisition and renovation"))
            sub.issues.append(issue)
        if lea.lea_type == "district":
            sub.mo_actions.append(MoTaxAction(
                proposed_rate=Decimal(str(round(rng.uniform(0.70, 0.90), 4))),
                adopted_rate=Decimal(str(round(rng.uniform(0.70, 0.90), 4)))))

    session.add_all([
        UserAccount(email="submitter@example.org", password_hash=hash_password("prototype-only"),
                    role="submitter", cdn=leas[0].cdn),
        UserAccount(email="reviewer@example.org", password_hash=hash_password("prototype-only"),
                    role="tea_reviewer"),
    ])
    session.commit()


if __name__ == "__main__":
    init_db()
    with SessionLocal() as s:
        if s.query(EscRegion).count() == 0:
            seed(s)
            print("Synthetic sample data loaded into bond.db")
        else:
            print("Database already has data")
