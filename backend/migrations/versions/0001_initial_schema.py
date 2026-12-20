"""Initial schema

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-09-11
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # users
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_users_email", "users", ["email"])

    # projects
    op.create_table(
        "projects",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("source_filename", sa.String(512), nullable=False),
        sa.Column("stored_filename", sa.String(512), nullable=False),
        sa.Column("file_type", sa.String(16), nullable=False),
        sa.Column("file_size_bytes", sa.BigInteger(), nullable=True),
        sa.Column("known_center_freq", sa.Float(), nullable=True),
        sa.Column("known_sample_rate", sa.Float(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_projects_user_id", "projects", ["user_id"])

    # jobs
    op.create_table(
        "jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("stage", sa.String(32), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="queued"),
        sa.Column("progress", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("celery_task_id", sa.String(255), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("params_snapshot", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_jobs_project_id", "jobs", ["project_id"])

    # detected_parameters
    op.create_table(
        "detected_parameters",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("sample_rate_estimate", sa.Float(), nullable=True),
        sa.Column("modulation_type", sa.String(64), nullable=True),
        sa.Column("modulation_confidence", sa.Float(), nullable=True),
        sa.Column("modulation_candidates", sa.String(512), nullable=True),
        sa.Column("fec_type", sa.String(64), nullable=True),
        sa.Column("fec_confidence", sa.Float(), nullable=True),
        sa.Column("interleaving_type", sa.String(64), nullable=True),
        sa.Column("interleaving_confidence", sa.Float(), nullable=True),
        sa.Column("snr_db", sa.Float(), nullable=True),
        sa.Column("center_freq_estimate", sa.Float(), nullable=True),
        sa.Column("signal_bandwidth", sa.Float(), nullable=True),
        sa.Column("symbol_rate", sa.Float(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_detected_parameters_project_id", "detected_parameters", ["project_id"])

    # analysis_results
    op.create_table(
        "analysis_results",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("stage", sa.String(64), nullable=False),
        sa.Column("result_data", postgresql.JSONB(), nullable=True),
        sa.Column("artifact_path", sa.String(512), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_analysis_results_project_id", "analysis_results", ["project_id"])

    # sync_words
    op.create_table(
        "sync_words",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=True),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("bit_pattern", sa.String(1024), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_sync_words_user_id", "sync_words", ["user_id"])

    # Seed global sync words
    op.execute("""
        INSERT INTO sync_words (id, user_id, name, bit_pattern, description)
        VALUES
            (gen_random_uuid(), NULL, 'AX.25 Flag', '01111110', 'AX.25 / HDLC frame delimiter'),
            (gen_random_uuid(), NULL, 'CCSDS ASM', '1ACFFC1D', 'CCSDS Attached Sync Marker (hex encoded)'),
            (gen_random_uuid(), NULL, 'PN9 Sync', '111111111', 'PN9 PRBS initial state pattern'),
            (gen_random_uuid(), NULL, 'Iridium Frame Sync', '000110001100110011001100110011', 'Iridium satellite frame sync'),
            (gen_random_uuid(), NULL, 'DVB-S2 SOF', '010001100111011011001011100011', 'DVB-S2 Start of Frame marker')
    """)


def downgrade() -> None:
    op.drop_table("sync_words")
    op.drop_table("analysis_results")
    op.drop_table("detected_parameters")
    op.drop_table("jobs")
    op.drop_table("projects")
    op.drop_table("users")
