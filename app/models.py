"""SQLAlchemy data model. Mirrors docs/ERD.md."""
from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

Money = Numeric(14, 2)
Rate = Numeric(8, 4)  # dollars per $100 of taxable value


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class EscRegion(Base):
    __tablename__ = "esc_region"
    region_number: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    headquarters_city: Mapped[str] = mapped_column(String(80))
    leas: Mapped[list["Lea"]] = relationship(back_populates="region")


class Lea(Base):
    __tablename__ = "lea"
    cdn: Mapped[str] = mapped_column(String(6), primary_key=True)
    name: Mapped[str] = mapped_column(String(160), index=True)
    lea_type: Mapped[str] = mapped_column(String(10))  # district | charter
    esc_region: Mapped[int] = mapped_column(ForeignKey("esc_region.region_number"))
    county: Mapped[str] = mapped_column(String(60))
    latitude: Mapped[Decimal] = mapped_column(Numeric(9, 6))
    longitude: Mapped[Decimal] = mapped_column(Numeric(9, 6))
    active: Mapped[bool] = mapped_column(Boolean, default=True)

    region: Mapped[EscRegion] = relationship(back_populates="leas")
    submissions: Mapped[list["Submission"]] = relationship(back_populates="lea")


class FiscalYear(Base):
    __tablename__ = "fiscal_year"
    fy: Mapped[int] = mapped_column(Integer, primary_key=True)
    collection_opens: Mapped[date] = mapped_column(Date)
    collection_closes: Mapped[date] = mapped_column(Date)

    @property
    def tax_year(self) -> int:
        """Texas state FY runs Sep-Aug; FY2025 data uses tax year 2024."""
        return self.fy - 1


class UserAccount(Base):
    __tablename__ = "user_account"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(160), unique=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(String(20))  # submitter | tea_reviewer | tea_admin
    cdn: Mapped[str | None] = mapped_column(ForeignKey("lea.cdn"), nullable=True)
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, default=False)


class Submission(Base):
    __tablename__ = "submission"
    __table_args__ = (UniqueConstraint("cdn", "fy"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    cdn: Mapped[str] = mapped_column(ForeignKey("lea.cdn"))
    fy: Mapped[int] = mapped_column(ForeignKey("fiscal_year.fy"))
    status: Mapped[str] = mapped_column(String(12), default="draft")
    certified_by: Mapped[int | None] = mapped_column(ForeignKey("user_account.id"), nullable=True)
    certified_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    lea: Mapped[Lea] = relationship(back_populates="submissions")
    elections: Mapped[list["BondElection"]] = relationship(back_populates="submission", cascade="all, delete-orphan")
    issues: Mapped[list["BondIssue"]] = relationship(back_populates="submission", cascade="all, delete-orphan")
    mo_actions: Mapped[list["MoTaxAction"]] = relationship(back_populates="submission", cascade="all, delete-orphan")
    findings: Mapped[list["ValidationFinding"]] = relationship(back_populates="submission", cascade="all, delete-orphan")


class BondElection(Base):
    __tablename__ = "bond_election"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    submission_id: Mapped[int] = mapped_column(ForeignKey("submission.id"))
    election_date: Mapped[date] = mapped_column(Date)
    proposition_label: Mapped[str] = mapped_column(String(20))
    ballot_language: Mapped[str] = mapped_column(Text)
    principal_amount: Mapped[Decimal] = mapped_column(Money)
    projected_is_rate: Mapped[Decimal] = mapped_column(Rate)
    votes_for: Mapped[int | None] = mapped_column(Integer, nullable=True)
    votes_against: Mapped[int | None] = mapped_column(Integer, nullable=True)
    result: Mapped[str] = mapped_column(String(10), default="pending")

    submission: Mapped[Submission] = relationship(back_populates="elections")
    projects: Mapped[list["BondProject"]] = relationship(back_populates="election", cascade="all, delete-orphan")


class BondIssue(Base):
    __tablename__ = "bond_issue"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    submission_id: Mapped[int] = mapped_column(ForeignKey("submission.id"))
    election_id: Mapped[int | None] = mapped_column(ForeignKey("bond_election.id"), nullable=True)
    issue_date: Mapped[date] = mapped_column(Date)
    par_amount: Mapped[Decimal] = mapped_column(Money)
    is_rate_increase: Mapped[Decimal] = mapped_column(Rate, default=Decimal("0"))

    submission: Mapped[Submission] = relationship(back_populates="issues")
    proceeds: Mapped[list["ProceedsEntry"]] = relationship(back_populates="issue", cascade="all, delete-orphan")


class BondProject(Base):
    __tablename__ = "bond_project"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    election_id: Mapped[int] = mapped_column(ForeignKey("bond_election.id"))
    name: Mapped[str] = mapped_column(String(160))
    project_type: Mapped[str] = mapped_column(String(20))
    budget: Mapped[Decimal] = mapped_column(Money)
    estimated_cost: Mapped[Decimal | None] = mapped_column(Money, nullable=True)
    funding_sources: Mapped[str] = mapped_column(String(200), default="Bond proceeds")
    size_sq_ft: Mapped[Decimal | None] = mapped_column(Numeric(12, 0), nullable=True)

    election: Mapped[BondElection] = relationship(back_populates="projects")


class ProceedsEntry(Base):
    __tablename__ = "proceeds_entry"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    issue_id: Mapped[int] = mapped_column(ForeignKey("bond_issue.id"))
    project_id: Mapped[int | None] = mapped_column(ForeignKey("bond_project.id"), nullable=True)
    fasrg_fund: Mapped[str] = mapped_column(String(3))
    fasrg_function: Mapped[str] = mapped_column(String(2))
    fasrg_object: Mapped[str] = mapped_column(String(4))
    amount: Mapped[Decimal] = mapped_column(Money)
    description: Mapped[str] = mapped_column(Text, default="")

    issue: Mapped[BondIssue] = relationship(back_populates="proceeds")


class MoTaxAction(Base):
    __tablename__ = "mo_tax_action"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    submission_id: Mapped[int] = mapped_column(ForeignKey("submission.id"))
    proposed_rate: Mapped[Decimal] = mapped_column(Rate)
    adopted_rate: Mapped[Decimal | None] = mapped_column(Rate, nullable=True)
    ballot_language: Mapped[str | None] = mapped_column(Text, nullable=True)
    election_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    votes_for: Mapped[int | None] = mapped_column(Integer, nullable=True)
    votes_against: Mapped[int | None] = mapped_column(Integer, nullable=True)
    result: Mapped[str | None] = mapped_column(String(10), nullable=True)

    submission: Mapped[Submission] = relationship(back_populates="mo_actions")


class ValidationRule(Base):
    __tablename__ = "validation_rule"
    code: Mapped[str] = mapped_column(String(20), primary_key=True)
    severity: Mapped[str] = mapped_column(String(10))  # warning | error
    field: Mapped[str] = mapped_column(String(60))
    message: Mapped[str] = mapped_column(Text)
    threshold: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)


class ValidationFinding(Base):
    __tablename__ = "validation_finding"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    submission_id: Mapped[int] = mapped_column(ForeignKey("submission.id"))
    rule_code: Mapped[str] = mapped_column(ForeignKey("validation_rule.code"))
    record_ref: Mapped[str] = mapped_column(String(60))
    acknowledged: Mapped[bool] = mapped_column(Boolean, default=False)

    submission: Mapped[Submission] = relationship(back_populates="findings")


class CorrectionRequest(Base):
    __tablename__ = "correction_request"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    cdn: Mapped[str] = mapped_column(ForeignKey("lea.cdn"))
    fy: Mapped[int] = mapped_column(Integer)
    field_path: Mapped[str] = mapped_column(String(120))
    proposed_value: Mapped[str] = mapped_column(Text)
    justification: Mapped[str] = mapped_column(Text)
    requester_email: Mapped[str] = mapped_column(String(160))
    status: Mapped[str] = mapped_column(String(10), default="open")
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("user_account.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class AuditEvent(Base):
    __tablename__ = "audit_event"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("user_account.id"), nullable=True)
    action: Mapped[str] = mapped_column(String(40))
    entity: Mapped[str] = mapped_column(String(40))
    entity_id: Mapped[str] = mapped_column(String(40))
    detail: Mapped[str] = mapped_column(Text, default="")
    at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
