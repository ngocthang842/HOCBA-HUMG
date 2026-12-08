from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


JSONType = JSON().with_variant(JSONB, "postgresql")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AdmissionProfile(Base):
    __tablename__ = "admission_profiles"
    __table_args__ = (
        UniqueConstraint("cccd_hash", "round_id", name="uq_cccd_round"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    round_id: Mapped[int] = mapped_column(ForeignKey("admission_rounds.id"), nullable=False, index=True)
    profile_code: Mapped[Optional[str]] = mapped_column(String(30), unique=True, nullable=True, index=True)

    # Personal info (PII encrypted + unaccent search field for name)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    full_name_unaccent: Mapped[str] = mapped_column(String(255), nullable=False, default="", index=True)
    dob: Mapped[str] = mapped_column(String(20), nullable=False, default="")
    gender: Mapped[str] = mapped_column(String(20), nullable=False, default="Nam")
    cccd_encrypted: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    cccd_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    ethnicity: Mapped[str] = mapped_column(String(50), nullable=False, default="Kinh")
    phone_encrypted: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    parent_phone_encrypted: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False, default="")

    province_code: Mapped[str] = mapped_column(String(20), nullable=False, default="")
    province_name: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    commune_code: Mapped[str] = mapped_column(String(20), nullable=False, default="")
    commune_name: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    address_detail: Mapped[str] = mapped_column(String(255), nullable=False, default="")

    high_school_10_code: Mapped[str] = mapped_column(String(30), nullable=False, default="")
    high_school_10_name: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    high_school_11_code: Mapped[str] = mapped_column(String(30), nullable=False, default="")
    high_school_11_name: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    high_school_12_code: Mapped[str] = mapped_column(String(30), nullable=False, default="")
    high_school_12_name: Mapped[str] = mapped_column(String(255), nullable=False, default="")

    priority_area: Mapped[str] = mapped_column(String(20), nullable=False, default="KV3")
    priority_group: Mapped[str] = mapped_column(String(20), nullable=False, default="NONE")
    graduation_year: Mapped[int] = mapped_column(Integer, nullable=False, default=2026)

    conduct_10: Mapped[str] = mapped_column(String(30), nullable=False, default="Tốt")
    conduct_11: Mapped[str] = mapped_column(String(30), nullable=False, default="Tốt")
    conduct_12: Mapped[str] = mapped_column(String(30), nullable=False, default="Tốt")

    # Workflow status: DRAFT | SUBMITTED | REVIEWING | NEED_UPDATE | APPROVED | PROPOSE_REJECT | REJECTED | ADMITTED | CONFIRMED
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="DRAFT", index=True)
    current_step: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    declaration_accepted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    admission_confirmed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    admitted_major_code: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    admitted_combo_code: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    admitted_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    reviewer_note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    assigned_reviewer_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    sla_due_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    submitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    documents: Mapped[list["TranscriptDocument"]] = relationship(back_populates="profile", cascade="all, delete-orphan")
    scores: Mapped[list["TranscriptScore"]] = relationship(back_populates="profile", cascade="all, delete-orphan")
    wishes: Mapped[list["ApplicationWish"]] = relationship(back_populates="profile", cascade="all, delete-orphan", order_by="ApplicationWish.priority_order")
    alerts: Mapped[list["VerificationAlert"]] = relationship(back_populates="profile", cascade="all, delete-orphan")
    proofs: Mapped[list["PriorityProof"]] = relationship(back_populates="profile", cascade="all, delete-orphan")


class TranscriptDocument(Base):
    __tablename__ = "transcript_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    profile_id: Mapped[int] = mapped_column(ForeignKey("admission_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    grade_level: Mapped[int] = mapped_column(Integer, nullable=False)  # 10 | 11 | 12
    object_key: Mapped[str] = mapped_column(String(500), nullable=False)
    phash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    ocr_student_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    ocr_class_name: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    ocr_grade_level: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    boxes_json: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    name_bbox: Mapped[Optional[list]] = mapped_column(JSONType, nullable=True)
    class_bbox: Mapped[Optional[list]] = mapped_column(JSONType, nullable=True)
    model_version: Mapped[str] = mapped_column(String(50), default="", nullable=False)
    manual_entry: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    profile: Mapped["AdmissionProfile"] = relationship(back_populates="documents")
    ocr_jobs: Mapped[list["OcrJob"]] = relationship(back_populates="document", cascade="all, delete-orphan")


class TranscriptScore(Base):
    __tablename__ = "transcript_scores"
    __table_args__ = (UniqueConstraint("profile_id", "grade_level", "subject_code", name="uq_profile_grade_subject"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    profile_id: Mapped[int] = mapped_column(ForeignKey("admission_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    document_id: Mapped[Optional[int]] = mapped_column(ForeignKey("transcript_documents.id", ondelete="SET NULL"), nullable=True)
    grade_level: Mapped[int] = mapped_column(Integer, nullable=False)  # 10 | 11 | 12
    subject_code: Mapped[str] = mapped_column(String(20), nullable=False)
    raw_name: Mapped[str] = mapped_column(String(100), default="", nullable=False)
    ocr_hk1: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ocr_hk2: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ocr_cn: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    confirmed_hk1: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    confirmed_hk2: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    confirmed_cn: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    conf: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    cell_bbox: Mapped[Optional[list]] = mapped_column(JSONType, nullable=True)
    hk1_bbox: Mapped[Optional[list]] = mapped_column(JSONType, nullable=True)
    hk2_bbox: Mapped[Optional[list]] = mapped_column(JSONType, nullable=True)
    is_edited: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    profile: Mapped["AdmissionProfile"] = relationship(back_populates="scores")


class ApplicationWish(Base):
    __tablename__ = "application_wishes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    profile_id: Mapped[int] = mapped_column(ForeignKey("admission_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    priority_order: Mapped[int] = mapped_column(Integer, nullable=False)
    major_code: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    combo_code: Mapped[str] = mapped_column(String(10), nullable=False)
    three_subject_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    priority_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    total_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    math_avg: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    is_eligible: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    probability_label: Mapped[str] = mapped_column(String(40), default="Chưa đủ điều kiện", nullable=False)
    admission_status: Mapped[str] = mapped_column(String(30), default="PENDING", nullable=False)  # PENDING | ADMITTED | NOT_ADMITTED

    profile: Mapped["AdmissionProfile"] = relationship(back_populates="wishes")


class VerificationAlert(Base):
    __tablename__ = "verification_alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    profile_id: Mapped[int] = mapped_column(ForeignKey("admission_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(10), nullable=False)  # RED | YELLOW
    grade_level: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    subject_code: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    staff_message: Mapped[str] = mapped_column(Text, nullable=False)
    candidate_message: Mapped[str] = mapped_column(Text, nullable=False, default="")
    is_resolved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    profile: Mapped["AdmissionProfile"] = relationship(back_populates="alerts")


class PriorityProof(Base):
    __tablename__ = "priority_proofs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    profile_id: Mapped[int] = mapped_column(ForeignKey("admission_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    proof_type: Mapped[str] = mapped_column(String(50), nullable=False)  # AREA | GROUP | OTHER
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    object_key: Mapped[str] = mapped_column(String(500), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    profile: Mapped["AdmissionProfile"] = relationship(back_populates="proofs")


class OcrJob(Base):
    __tablename__ = "ocr_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("transcript_documents.id", ondelete="CASCADE"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(20), default="queued", nullable=False, index=True)  # queued | running | done | failed
    model_version: Mapped[str] = mapped_column(String(50), default="", nullable=False)
    elapsed_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_msg: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    document: Mapped["TranscriptDocument"] = relationship(back_populates="ocr_jobs")


class ReviewAssignment(Base):
    __tablename__ = "review_assignments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    profile_id: Mapped[int] = mapped_column(ForeignKey("admission_profiles.id", ondelete="CASCADE"), unique=True, nullable=False)
    reviewer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    claimed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    sla_due_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class ReviewAction(Base):
    __tablename__ = "review_actions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    profile_id: Mapped[int] = mapped_column(ForeignKey("admission_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    actor_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    action: Mapped[str] = mapped_column(String(30), nullable=False)  # APPROVE | NEED_UPDATE | PROPOSE_REJECT | REJECT | CLAIM | RELEASE
    reason: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
