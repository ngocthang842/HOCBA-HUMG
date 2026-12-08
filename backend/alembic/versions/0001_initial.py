"""initial PostgreSQL schema, sequences, GIN indexes, views & materialized views

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-08
"""
from alembic import op
from app.db.session import Base
import app.models  # noqa: F401

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"
    if is_pg:
        op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")
        op.execute("CREATE EXTENSION IF NOT EXISTS unaccent")
        op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
        op.execute("CREATE SEQUENCE IF NOT EXISTS mda_profile_seq_2026 START WITH 100 INCREMENT BY 1")

    Base.metadata.create_all(bind=bind)

    if is_pg:
        op.execute(
            "CREATE INDEX IF NOT EXISTS idx_profiles_fullname_trgm "
            "ON admission_profiles USING gin (full_name_unaccent gin_trgm_ops)"
        )
        op.execute(
            "CREATE INDEX IF NOT EXISTS idx_majors_name_trgm "
            "ON majors USING gin (name_unaccent gin_trgm_ops)"
        )
        op.execute(
            """
            CREATE OR REPLACE VIEW ocr_corrections AS
            SELECT
                id AS score_id,
                document_id,
                profile_id,
                grade_level,
                subject_code,
                ocr_cn,
                confirmed_cn,
                cell_bbox
            FROM transcript_scores
            WHERE is_edited = true
            """
        )
        op.execute(
            """
            CREATE MATERIALIZED VIEW IF NOT EXISTS mv_round_dashboard_stats AS
            SELECT
                p.round_id,
                COUNT(DISTINCT p.id) AS total_profiles,
                COUNT(DISTINCT p.id) FILTER (WHERE p.status = 'APPROVED') AS approved_count,
                COUNT(DISTINCT p.id) FILTER (WHERE p.status IN ('SUBMITTED', 'REVIEWING')) AS pending_count,
                COUNT(DISTINCT p.id) FILTER (WHERE p.status = 'NEED_UPDATE') AS need_update_count,
                COUNT(DISTINCT p.id) FILTER (WHERE p.status IN ('REJECTED', 'PROPOSE_REJECT')) AS rejected_count,
                COALESCE(
                    ROUND(
                        100.0 * COUNT(ts.id) FILTER (WHERE ts.is_edited = true)
                        / NULLIF(COUNT(ts.id), 0),
                        2
                    ),
                    0.0
                ) AS human_correction_rate
            FROM admission_profiles p
            LEFT JOIN transcript_scores ts ON ts.profile_id = p.id
            GROUP BY p.round_id
            """
        )
        op.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_mv_round_dashboard_stats_round "
            "ON mv_round_dashboard_stats (round_id)"
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("DROP MATERIALIZED VIEW IF EXISTS mv_round_dashboard_stats")
        op.execute("DROP VIEW IF EXISTS ocr_corrections")
        op.execute("DROP SEQUENCE IF EXISTS mda_profile_seq_2026")
    Base.metadata.drop_all(bind=bind)
