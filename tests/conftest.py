from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import init_db
from app.rules import seed_rules


@pytest.fixture()
def session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False},
                           poolclass=StaticPool)
    init_db(engine)
    s = sessionmaker(bind=engine, expire_on_commit=False)()
    seed_rules(s)
    s.commit()
    yield s
    s.close()
