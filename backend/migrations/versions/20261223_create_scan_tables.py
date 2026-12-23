"""スキャンのデータを入れる 18 テーブルを作る。

Revision ID: f14fb4a4423a
Revises:
Create Date: 2026-12-23 23:29:39.222586

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "f14fb4a4423a"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 事実と関係の種類
    op.create_table(
        "fact_keys",
        sa.Column("key", sa.String(), nullable=False),
        sa.Column("applies_to", JSONB(), nullable=False),
        sa.Column("value_type", sa.String(), nullable=False),
        sa.Column("unit", sa.String(), nullable=True),
        sa.Column("ja", sa.Text(), nullable=False),
        sa.Column("values", JSONB(), nullable=True),
        sa.PrimaryKeyConstraint("key"),
    )
    op.create_table(
        "relation_kinds",
        sa.Column("kind", sa.String(), nullable=False),
        sa.Column("ja", sa.Text(), nullable=False),
        sa.Column("symmetric", sa.Boolean(), nullable=False),
        sa.Column("about", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("kind"),
    )

    # スキャンと、そのファイル
    op.create_table(
        "entities",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("scan_id", sa.BigInteger(), nullable=True),
        sa.Column("type", sa.String(), nullable=False),
        sa.Column("ref", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "scans",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("entity_id", sa.BigInteger(), nullable=False),
        sa.Column("key", sa.String(), nullable=False),
        sa.Column("room_key", sa.String(), nullable=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("frame", sa.Text(), nullable=False),
        sa.Column("units", sa.String(), nullable=False),
        sa.Column("colmap_to_viewer", JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("key"),
        sa.ForeignKeyConstraint(["entity_id"], ["entities.id"]),
    )
    # entities と scans は互いを指すので、両方ができてから付ける
    op.create_foreign_key("entities_scan_id_fkey", "entities", "scans", ["scan_id"], ["id"])
    op.create_table(
        "storage_roots",
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("storage", sa.String(), nullable=False),
        sa.Column("location", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("name"),
    )
    op.create_table(
        "file_refs",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("scan_id", sa.BigInteger(), nullable=False),
        sa.Column("role", sa.String(), nullable=False),
        sa.Column("root", sa.String(), nullable=False),
        sa.Column("path", sa.Text(), nullable=False),
        sa.Column("bytes", sa.BigInteger(), nullable=True),
        sa.Column("sha256", sa.String(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["scan_id"], ["scans.id"]),
        sa.ForeignKeyConstraint(["root"], ["storage_roots.name"]),
    )

    # 写真と、撮ったカメラ
    op.create_table(
        "cameras",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("scan_id", sa.BigInteger(), nullable=False),
        sa.Column("colmap_id", sa.Integer(), nullable=False),
        sa.Column("model", sa.String(), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
        sa.Column("fx", sa.Double(), nullable=False),
        sa.Column("fy", sa.Double(), nullable=False),
        sa.Column("cx", sa.Double(), nullable=False),
        sa.Column("cy", sa.Double(), nullable=False),
        sa.Column("params", JSONB(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["scan_id"], ["scans.id"]),
    )
    op.create_table(
        "photos",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("scan_id", sa.BigInteger(), nullable=False),
        sa.Column("entity_id", sa.BigInteger(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("camera_id", sa.BigInteger(), nullable=False),
        sa.Column("qw", sa.Double(), nullable=False),
        sa.Column("qx", sa.Double(), nullable=False),
        sa.Column("qy", sa.Double(), nullable=False),
        sa.Column("qz", sa.Double(), nullable=False),
        sa.Column("tx", sa.Double(), nullable=False),
        sa.Column("ty", sa.Double(), nullable=False),
        sa.Column("tz", sa.Double(), nullable=False),
        sa.Column("kind", sa.String(), nullable=False),
        sa.Column("used_for_training", sa.Boolean(), nullable=False),
        sa.Column("frame_index", sa.Integer(), nullable=True),
        sa.Column("time_s", sa.Double(), nullable=True),
        sa.Column("blur", sa.Double(), nullable=True),
        sa.Column("image_file_id", sa.BigInteger(), nullable=False),
        sa.Column("mask_file_id", sa.BigInteger(), nullable=True),
        sa.Column("scores_file_id", sa.BigInteger(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["scan_id"], ["scans.id"]),
        sa.ForeignKeyConstraint(["entity_id"], ["entities.id"]),
        sa.ForeignKeyConstraint(["camera_id"], ["cameras.id"]),
        sa.ForeignKeyConstraint(["image_file_id"], ["file_refs.id"]),
        sa.ForeignKeyConstraint(["mask_file_id"], ["file_refs.id"]),
        sa.ForeignKeyConstraint(["scores_file_id"], ["file_refs.id"]),
    )

    # 物と、その名前、写っている写真、窓とドア
    op.create_table(
        "label_sets",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("scan_id", sa.BigInteger(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("method", JSONB(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["scan_id"], ["scans.id"]),
    )
    op.create_table(
        "labels",
        sa.Column("label_set_id", sa.BigInteger(), nullable=False),
        sa.Column("label_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("ja", sa.Text(), nullable=False),
        sa.Column("kind", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("label_set_id", "label_id"),
        sa.ForeignKeyConstraint(["label_set_id"], ["label_sets.id"]),
    )
    op.create_table(
        "splat_flag_sets",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("scan_id", sa.BigInteger(), nullable=False),
        sa.Column("label_set_id", sa.BigInteger(), nullable=False),
        sa.Column("splat_file_id", sa.BigInteger(), nullable=False),
        sa.Column("labels_file_id", sa.BigInteger(), nullable=False),
        sa.Column("objects_file_id", sa.BigInteger(), nullable=False),
        sa.Column("meta_file_id", sa.BigInteger(), nullable=False),
        sa.Column("splat_count", sa.Integer(), nullable=False),
        sa.Column("splat_sha256", sa.String(), nullable=True),
        sa.Column("method", JSONB(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["scan_id"], ["scans.id"]),
        sa.ForeignKeyConstraint(["label_set_id"], ["label_sets.id"]),
        sa.ForeignKeyConstraint(["splat_file_id"], ["file_refs.id"]),
        sa.ForeignKeyConstraint(["labels_file_id"], ["file_refs.id"]),
        sa.ForeignKeyConstraint(["objects_file_id"], ["file_refs.id"]),
        sa.ForeignKeyConstraint(["meta_file_id"], ["file_refs.id"]),
    )
    op.create_table(
        "objects",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("scan_id", sa.BigInteger(), nullable=False),
        sa.Column("entity_id", sa.BigInteger(), nullable=False),
        sa.Column("flag_set_id", sa.BigInteger(), nullable=False),
        sa.Column("local_id", sa.Integer(), nullable=False),
        sa.Column("label_set_id", sa.BigInteger(), nullable=False),
        sa.Column("label_id", sa.Integer(), nullable=False),
        sa.Column("splat_count", sa.Integer(), nullable=False),
        sa.Column("box_min", JSONB(), nullable=False),
        sa.Column("box_max", JSONB(), nullable=False),
        sa.Column("thumbnail_photo_id", sa.BigInteger(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["scan_id"], ["scans.id"]),
        sa.ForeignKeyConstraint(["entity_id"], ["entities.id"]),
        sa.ForeignKeyConstraint(["flag_set_id"], ["splat_flag_sets.id"]),
        sa.ForeignKeyConstraint(
            ["label_set_id", "label_id"], ["labels.label_set_id", "labels.label_id"]
        ),
        sa.ForeignKeyConstraint(["thumbnail_photo_id"], ["photos.id"]),
    )
    op.create_table(
        "object_photos",
        sa.Column("object_id", sa.BigInteger(), nullable=False),
        sa.Column("photo_id", sa.BigInteger(), nullable=False),
        sa.Column("rank", sa.Integer(), nullable=False),
        sa.Column("visible_splats", sa.Integer(), nullable=False),
        sa.Column("agreeing_splats", sa.Integer(), nullable=False),
        sa.Column("box_px", JSONB(), nullable=False),
        sa.Column("in_frame", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("object_id", "photo_id"),
        sa.ForeignKeyConstraint(["object_id"], ["objects.id"]),
        sa.ForeignKeyConstraint(["photo_id"], ["photos.id"]),
    )
    op.create_table(
        "openings",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("scan_id", sa.BigInteger(), nullable=False),
        sa.Column("entity_id", sa.BigInteger(), nullable=False),
        sa.Column("object_id", sa.BigInteger(), nullable=False),
        sa.Column("kind", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["scan_id"], ["scans.id"]),
        sa.ForeignKeyConstraint(["entity_id"], ["entities.id"]),
        sa.ForeignKeyConstraint(["object_id"], ["objects.id"]),
    )

    # 床の段、部屋、関係
    op.create_table(
        "levels",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("scan_id", sa.BigInteger(), nullable=False),
        sa.Column("entity_id", sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["scan_id"], ["scans.id"]),
        sa.ForeignKeyConstraint(["entity_id"], ["entities.id"]),
    )
    op.create_table(
        "spaces",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("scan_id", sa.BigInteger(), nullable=False),
        sa.Column("entity_id", sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["scan_id"], ["scans.id"]),
        sa.ForeignKeyConstraint(["entity_id"], ["entities.id"]),
    )
    op.create_table(
        "relations",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("scan_id", sa.BigInteger(), nullable=False),
        sa.Column("entity_id", sa.BigInteger(), nullable=False),
        sa.Column("kind", sa.String(), nullable=False),
        sa.Column("subject_entity_id", sa.BigInteger(), nullable=False),
        sa.Column("target_entity_id", sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["scan_id"], ["scans.id"]),
        sa.ForeignKeyConstraint(["entity_id"], ["entities.id"]),
        sa.ForeignKeyConstraint(["kind"], ["relation_kinds.kind"]),
        sa.ForeignKeyConstraint(["subject_entity_id"], ["entities.id"]),
        sa.ForeignKeyConstraint(["target_entity_id"], ["entities.id"]),
    )

    # 事実
    op.create_table(
        "facts",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("subject_entity_id", sa.BigInteger(), nullable=False),
        sa.Column("key", sa.String(), nullable=False),
        sa.Column("value", JSONB(), nullable=False),
        sa.Column("unit", sa.String(), nullable=True),
        sa.Column("frame", sa.Text(), nullable=True),
        sa.Column("source", sa.String(), nullable=False),
        sa.Column("method", JSONB(), nullable=False),
        sa.Column("uncertainty", JSONB(), nullable=True),
        sa.Column("evidence", JSONB(), nullable=True),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Text(), nullable=False),
        sa.Column("supersedes_id", sa.BigInteger(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["subject_entity_id"], ["entities.id"]),
        sa.ForeignKeyConstraint(["key"], ["fact_keys.key"]),
        sa.ForeignKeyConstraint(["supersedes_id"], ["facts.id"]),
    )


def downgrade() -> None:
    op.drop_table("facts")
    op.drop_table("relations")
    op.drop_table("spaces")
    op.drop_table("levels")
    op.drop_table("openings")
    op.drop_table("object_photos")
    op.drop_table("objects")
    op.drop_table("splat_flag_sets")
    op.drop_table("labels")
    op.drop_table("label_sets")
    op.drop_table("photos")
    op.drop_table("cameras")
    op.drop_table("file_refs")
    op.drop_table("storage_roots")
    op.drop_constraint("entities_scan_id_fkey", "entities", type_="foreignkey")
    op.drop_table("scans")
    op.drop_table("entities")
    op.drop_table("relation_kinds")
    op.drop_table("fact_keys")
