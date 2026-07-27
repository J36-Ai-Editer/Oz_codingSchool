"""add xray image cache key to AI analysis results

Revision ID: c3e4f5a6b7d8
Revises: b2f1a7c4d9e0
Create Date: 2026-07-27 17:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "c3e4f5a6b7d8"
down_revision: Union[str, Sequence[str], None] = "b2f1a7c4d9e0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Associate legacy analysis rows with each record's latest X-ray image."""

    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {column["name"] for column in inspector.get_columns("ai_analysis_results")}

    # MySQL DDL은 트랜잭션 밖에서 즉시 반영된다. 이전 실행이 중간에 끊긴 경우에도
    # 이 마이그레이션을 다시 적용할 수 있도록 스키마 존재 여부를 확인한다.
    if "xray_image_id" not in columns:
        op.add_column(
            "ai_analysis_results",
            sa.Column("xray_image_id", sa.BigInteger(), nullable=True),
        )
    op.execute(
        """
        UPDATE ai_analysis_results AS analysis
        SET xray_image_id = (
            SELECT MAX(xray.id)
            FROM xray_images AS xray
            WHERE xray.record_id = analysis.record_id
        )
        WHERE xray_image_id IS NULL
        """
    )
    op.alter_column(
        "ai_analysis_results",
        "xray_image_id",
        existing_type=sa.BigInteger(),
        nullable=False,
    )

    foreign_keys = inspector.get_foreign_keys("ai_analysis_results")
    if not any(foreign_key["constrained_columns"] == ["xray_image_id"] for foreign_key in foreign_keys):
        op.create_foreign_key(
            "fk_ai_analysis_results_xray_image_id",
            "ai_analysis_results",
            "xray_images",
            ["xray_image_id"],
            ["id"],
            ondelete="CASCADE",
        )

    unique_constraints = inspector.get_unique_constraints("ai_analysis_results")
    if not any(
        constraint["column_names"] == ["xray_image_id", "ai_model"]
        for constraint in unique_constraints
    ):
        op.create_unique_constraint(
            "uq_ai_analysis_image_model",
            "ai_analysis_results",
            ["xray_image_id", "ai_model"],
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    for constraint in inspector.get_unique_constraints("ai_analysis_results"):
        if constraint["column_names"] == ["xray_image_id", "ai_model"]:
            op.drop_constraint(constraint["name"], "ai_analysis_results", type_="unique")
            break
    for foreign_key in inspector.get_foreign_keys("ai_analysis_results"):
        if foreign_key["constrained_columns"] == ["xray_image_id"]:
            op.drop_constraint(foreign_key["name"], "ai_analysis_results", type_="foreignkey")
            break
    if any(column["name"] == "xray_image_id" for column in inspector.get_columns("ai_analysis_results")):
        op.drop_column("ai_analysis_results", "xray_image_id")
