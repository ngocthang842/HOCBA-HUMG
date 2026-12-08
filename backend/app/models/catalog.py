from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


JSONType = JSON().with_variant(JSONB, "postgresql")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AdmissionRound(Base):
    __tablename__ = "admission_rounds"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    year: Mapped[int] = mapped_column(Integer, default=2026, nullable=False)
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    is_locked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_published: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="OPEN", nullable=False)  # OPEN | CLOSED | PUBLISHED
    method: Mapped[str] = mapped_column(String(200), default="Xét tuyển kết quả học tập THPT (học bạ)")
    max_wishes: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Faculty(Base):
    __tablename__ = "faculties"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)


class Province(Base):
    __tablename__ = "provinces"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)


class Commune(Base):
    __tablename__ = "communes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    province_code: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)


class HighSchool(Base):
    __tablename__ = "high_schools"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    name_unaccent: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    province_code: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    province_name: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    priority_area: Mapped[str] = mapped_column(String(20), nullable=False)  # KV1 | KV2-NT | KV2 | KV3


class Subject(Base):
    __tablename__ = "subjects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    aliases: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)


class SubjectCombination(Base):
    __tablename__ = "subject_combinations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(10), unique=True, nullable=False)
    subject_codes: Mapped[list] = mapped_column(JSONType, nullable=False)  # ["TOAN", "LY", "HOA"]
    description: Mapped[str] = mapped_column(String(255), default="", nullable=False)


class PriorityArea(Base):
    __tablename__ = "priority_areas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    points: Mapped[float] = mapped_column(Float, nullable=False)


class PriorityGroup(Base):
    __tablename__ = "priority_groups"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    points: Mapped[float] = mapped_column(Float, nullable=False)


class Major(Base):
    __tablename__ = "majors"
    __table_args__ = (UniqueConstraint("code", "year", name="uq_major_code_year"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    stt: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    code: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    name_unaccent: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    quota: Mapped[int] = mapped_column(Integer, default=80, nullable=False)
    faculty_id: Mapped[Optional[int]] = mapped_column(ForeignKey("faculties.id"), nullable=True)
    round_id: Mapped[Optional[int]] = mapped_column(ForeignKey("admission_rounds.id"), nullable=True)
    accepted_combinations: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    benchmark_ref: Mapped[float] = mapped_column(Float, default=18.0, nullable=False)
    projected_benchmark: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    year: Mapped[int] = mapped_column(Integer, default=2026, nullable=False)
    note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    faculty: Mapped[Optional["Faculty"]] = relationship()
